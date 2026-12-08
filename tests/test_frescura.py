"""Pruebas de la lectura del resultado de `dbt source freshness`."""

import json
from pathlib import Path

from metrobus_elt.cli import main
from metrobus_elt.frescura import fuentes_en_warn


def _escribir_sources(ruta: Path, estados: dict[str, str]) -> Path:
    """Escribe un sources.json mínimo con {tabla: status}."""
    resultados = [
        {"unique_id": f"source.metrobus.raw.{tabla}", "status": status}
        for tabla, status in estados.items()
    ]
    ruta.write_text(json.dumps({"results": resultados}), encoding="utf-8")
    return ruta


def test_lista_vacia_si_todo_pass(tmp_path):
    ruta = _escribir_sources(
        tmp_path / "sources.json", {"afluencia_simple": "pass", "afluencia_desglosada": "pass"}
    )
    assert fuentes_en_warn(ruta) == []


def test_devuelve_las_fuentes_en_warn(tmp_path):
    ruta = _escribir_sources(
        tmp_path / "sources.json", {"afluencia_simple": "warn", "afluencia_desglosada": "warn"}
    )
    assert fuentes_en_warn(ruta) == ["raw.afluencia_desglosada", "raw.afluencia_simple"]


def test_ignora_error_y_pass(tmp_path):
    ruta = _escribir_sources(
        tmp_path / "sources.json", {"afluencia_simple": "error", "afluencia_desglosada": "pass"}
    )
    assert fuentes_en_warn(ruta) == []


def test_cli_imprime_una_linea_json(tmp_path, capsys):
    ruta = _escribir_sources(
        tmp_path / "sources.json", {"afluencia_simple": "warn", "afluencia_desglosada": "pass"}
    )
    assert main(["frescura", str(ruta)]) == 0
    assert capsys.readouterr().out == '["raw.afluencia_simple"]\n'


def test_cli_sin_archivo_sale_1(tmp_path, capsys):
    assert main(["frescura", str(tmp_path / "no_existe.json")]) == 1
    assert capsys.readouterr().out == ""


def test_cli_json_invalido_sale_1(tmp_path):
    ruta = tmp_path / "sources.json"
    ruta.write_text("{no es json", encoding="utf-8")
    assert main(["frescura", str(ruta)]) == 1
