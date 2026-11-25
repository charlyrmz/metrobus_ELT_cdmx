"""Pruebas de Load sobre la muestra versionada en data/fixtures/."""

import json
import shutil
from datetime import UTC, datetime, timedelta, timezone

import duckdb
import pytest

from metrobus_elt import cli, config
from metrobus_elt.extract import sha256_of
from metrobus_elt.load import LoadError, load_all

FIXTURES_DIR = config.PROJECT_ROOT / "data" / "fixtures"
FILAS = {"afluencia_simple": 17 * 7, "afluencia_desglosada": 9 * 14}


@pytest.fixture
def raw_dir(tmp_path):
    """Copia de la muestra que cada prueba puede modificar."""
    return shutil.copytree(FIXTURES_DIR, tmp_path / "raw")


@pytest.fixture
def database(tmp_path):
    return tmp_path / "warehouse" / "prueba.duckdb"


def query(database, sql):
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(sql).fetchall()


def replace_csv(raw_dir, table, content):
    """Simula una nueva descarga: cambia el archivo y su registro en el manifiesto."""
    path = raw_dir / f"{table}.csv"
    path.write_bytes(content)
    manifest_path = raw_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text("utf-8"))
    manifest[table]["sha256"] = sha256_of(path)
    manifest_path.write_text(json.dumps(manifest), "utf-8")


def test_carga_todas_las_filas_y_crea_la_carpeta(raw_dir, database):
    assert load_all(raw_dir, database) == FILAS


@pytest.mark.parametrize("table", FILAS)
def test_columnas_de_la_fuente_como_texto_mas_auditoria(raw_dir, database, table):
    load_all(raw_dir, database)
    columns = query(
        database,
        f"""select column_name, data_type from information_schema.columns
            where table_schema = 'raw' and table_name = '{table}' order by ordinal_position""",
    )
    header = (FIXTURES_DIR / f"{table}.csv").read_text("utf-8").splitlines()[0].split(",")
    assert columns == [(name, "VARCHAR") for name in header] + [
        ("_loaded_at", "TIMESTAMP"),
        ("_source_file", "VARCHAR"),
    ]


@pytest.mark.parametrize("table", FILAS)
def test_los_valores_llegan_sin_transformar(raw_dir, database, table):
    """Cada fila del warehouse, unida con comas, es idéntica a la línea del CSV."""
    load_all(raw_dir, database)
    rows = query(database, f"select * exclude (_loaded_at, _source_file) from raw.{table}")
    lines = (FIXTURES_DIR / f"{table}.csv").read_text("utf-8").splitlines()[1:]
    assert sorted(",".join(row) for row in rows) == sorted(lines)


def test_la_muestra_contiene_los_casos_raros():
    """Si alguien recorta la muestra, los demás tests dejarían de probar lo importante."""
    simple = (FIXTURES_DIR / "afluencia_simple.csv").read_text("utf-8")
    for caso in (",NaN\n", "32045.00407", "Línea 1", "linea 1", "Linea 1", ",3032667\n"):
        assert caso in simple


def test_auditoria_en_utc_y_con_nombre_de_archivo(raw_dir, database):
    mexico = timezone(timedelta(hours=-6))
    load_all(raw_dir, database, datetime(2026, 11, 24, 20, tzinfo=mexico))
    assert query(
        database, "select distinct _loaded_at, _source_file from raw.afluencia_simple"
    ) == [(datetime(2026, 11, 25, 2), "afluencia_simple.csv")]


def test_es_idempotente(raw_dir, database):
    load_all(raw_dir, database)
    assert load_all(raw_dir, database) == FILAS


def test_una_correccion_retroactiva_reemplaza_el_valor_viejo(raw_dir, database):
    load_all(raw_dir, database)
    original = (raw_dir / "afluencia_simple.csv").read_bytes()
    replace_csv(raw_dir, "afluencia_simple", original.replace(b",3032667\n", b",232667\n"))
    load_all(raw_dir, database)
    assert query(
        database,
        """select afluencia from raw.afluencia_simple
           where fecha = '2005-07-26' and afluencia <> 'NaN'""",
    ) == [("232667",)]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"fecha,anio,mes,linea,afluencia\n", "no tiene filas"),
        (b"", "está vacío"),
        (b"fecha,linea\n2026-01-01,a\n2026-01-02,b,c,d\n", "DuckDB rechazó"),
        (b"fecha,linea\n2026-01-01,a\n2026-01-02\n", "DuckDB rechazó"),
        (b"aviso del portal\nfecha,linea\n2026-01-01,a\n", "DuckDB rechazó"),
        ("fecha,linea\n2026-01-01,Línea 1\n".encode("latin-1"), "no está en UTF-8"),
        (b"fecha,linea\n" + b"2026-01-01,a\n" * 9000 + b"2026-01-01,L\xednea\n", "DuckDB rechazó"),
    ],
    ids=[
        "sin_filas",
        "vacio",
        "columnas_de_mas",
        "columnas_de_menos",
        "linea_extra",
        "encoding",
        "encoding_al_final",
    ],
)
def test_si_una_tabla_falla_ninguna_cambia(raw_dir, database, content, message):
    load_all(raw_dir, database, datetime(2026, 1, 1, tzinfo=UTC))
    # Se rompe la última tabla para que la primera ya esté reemplazada cuando ocurra el error.
    replace_csv(raw_dir, config.RAW_TABLES[-1], content)

    with pytest.raises(LoadError, match=message):
        load_all(raw_dir, database, datetime(2026, 2, 1, tzinfo=UTC))

    for table, rows in FILAS.items():
        assert query(database, f"select count(*), max(_loaded_at) from raw.{table}") == [
            (rows, datetime(2026, 1, 1))
        ]


def test_tolera_bom_crlf_y_columnas_nuevas(raw_dir, database):
    """Cambios de formato inofensivos no deben detener la carga."""
    content = '﻿fecha,linea,nueva columna\r\n2026-01-01,"a, b",\r\n'.encode()
    replace_csv(raw_dir, "afluencia_simple", content)
    load_all(raw_dir, database)
    sql = 'select fecha, linea, "nueva columna" from raw.afluencia_simple'
    assert query(database, sql) == [("2026-01-01", "a, b", None)]


def test_rechaza_un_archivo_alterado(raw_dir, database):
    with (raw_dir / "afluencia_simple.csv").open("ab") as file:
        file.write(b"2026-11-01,2026,Noviembre,Linea 1,1\n")
    with pytest.raises(LoadError, match="cambió después de descargarse"):
        load_all(raw_dir, database)


def test_error_claro_si_falta_el_archivo(raw_dir, database):
    (raw_dir / "afluencia_simple.csv").unlink()
    with pytest.raises(LoadError, match="falta el archivo"):
        load_all(raw_dir, database)


def test_error_claro_si_no_se_ha_extraido(tmp_path, database):
    with pytest.raises(LoadError, match="make extract"):
        load_all(tmp_path, database)
    assert not database.exists()


@pytest.mark.parametrize(
    ("command", "expected"),
    [("extract", ["extract"]), ("load", ["load"]), ("all", ["extract", "load"])],
)
def test_cli_ejecuta_los_pasos_en_orden(monkeypatch, command, expected):
    calls = []
    monkeypatch.setattr(cli, "extract_all", lambda: calls.append("extract"))
    monkeypatch.setattr(cli, "load_all", lambda: calls.append("load"))
    assert cli.main([command]) == 0
    assert calls == expected


def test_cli_devuelve_1_si_la_carga_falla(monkeypatch):
    def fail():
        raise LoadError("algo salió mal")

    monkeypatch.setattr(cli, "load_all", fail)
    assert cli.main(["load"]) == 1
