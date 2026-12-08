"""Pruebas del estado de la fuente (¿cambió desde la última corrida completa?)."""

import json
import shutil

import pytest

from metrobus_elt import cli, config
from metrobus_elt.estado import (
    REGISTRO_CORRIDA_OK,
    fuente_cambio,
    huellas_actuales,
    marcar_corrida_ok,
)

FIXTURES_DIR = config.PROJECT_ROOT / "data" / "fixtures"


@pytest.fixture
def raw_dir(tmp_path):
    """Copia de la muestra que cada prueba puede modificar."""
    return shutil.copytree(FIXTURES_DIR, tmp_path / "raw")


def cambiar_sha(raw_dir, tabla, sha):
    """Simula una descarga nueva: cambia el sha256 de la tabla en el manifiesto."""
    ruta = raw_dir / "manifest.json"
    manifiesto = json.loads(ruta.read_text("utf-8"))
    manifiesto[tabla]["sha256"] = sha
    ruta.write_text(json.dumps(manifiesto), "utf-8")


def test_cambio_sin_registro_previo(raw_dir):
    assert not (raw_dir / REGISTRO_CORRIDA_OK).exists()
    assert fuente_cambio(raw_dir) is True


def test_sin_cambio_tras_marcar(raw_dir):
    marcar_corrida_ok(raw_dir)
    assert fuente_cambio(raw_dir) is False


def test_cambio_si_cambia_un_sha(raw_dir):
    marcar_corrida_ok(raw_dir)
    cambiar_sha(raw_dir, "afluencia_simple", "0" * 64)
    assert fuente_cambio(raw_dir) is True


def test_cambio_si_fallo_la_corrida_anterior(raw_dir):
    marcar_corrida_ok(raw_dir)
    cambiar_sha(raw_dir, "afluencia_desglosada", "f" * 64)
    # No se vuelve a marcar (load falló): sigue habiendo cambio en cada llamada.
    assert fuente_cambio(raw_dir) is True
    assert fuente_cambio(raw_dir) is True


def test_huellas_ignoran_diccionarios(raw_dir):
    assert set(huellas_actuales(raw_dir)) == set(config.RAW_TABLES)


def test_cambio_si_falta_una_tabla_en_el_manifiesto(raw_dir):
    marcar_corrida_ok(raw_dir)
    ruta = raw_dir / "manifest.json"
    manifiesto = json.loads(ruta.read_text("utf-8"))
    del manifiesto["afluencia_simple"]
    ruta.write_text(json.dumps(manifiesto), "utf-8")
    assert fuente_cambio(raw_dir) is True


def test_cli_cambio_codigos(raw_dir, monkeypatch):
    monkeypatch.setattr(config, "RAW_DIR", raw_dir)
    assert cli.main(["cambio"]) == 0
    assert cli.main(["marcar-ok"]) == 0
    assert cli.main(["cambio"]) == cli.SALIDA_SIN_CAMBIOS == 99
