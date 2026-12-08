"""Línea de comandos: python -m metrobus_elt extract|load|all|cambio|marcar-ok|frescura"""

import argparse
import json
import logging
from pathlib import Path

from metrobus_elt import config
from metrobus_elt.estado import fuente_cambio, marcar_corrida_ok
from metrobus_elt.extract import ExtractError, extract_all
from metrobus_elt.frescura import fuentes_en_warn
from metrobus_elt.load import LoadError, load_all

# Código de salida de `cambio` cuando la fuente no cambió (el DAG lo toma como "saltar").
SALIDA_SIN_CAMBIOS = 99


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="metrobus_elt", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("extract", help="descarga los CSV del portal a data/raw/")
    commands.add_parser("load", help="carga los CSV sin transformar al esquema raw de DuckDB")
    commands.add_parser("all", help="extract y después load")
    commands.add_parser(
        "cambio",
        help=f"sale 0 si la fuente cambió desde la última corrida ok; {SALIDA_SIN_CAMBIOS} si no",
    )
    commands.add_parser("marcar-ok", help="registra la fuente actual como corrida completa ok")
    frescura = commands.add_parser(
        "frescura", help="imprime en JSON las fuentes en warn de `dbt source freshness`"
    )
    frescura.add_argument("ruta", metavar="RUTA", type=Path, help="target/sources.json de dbt")
    args = parser.parse_args(argv)
    command = args.command

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # config.RAW_DIR se lee aquí, al llamar, para que las pruebas puedan sustituirlo.
    if command == "cambio":
        return 0 if fuente_cambio(config.RAW_DIR) else SALIDA_SIN_CAMBIOS
    if command == "marcar-ok":
        marcar_corrida_ok(config.RAW_DIR)
        return 0
    if command == "frescura":
        try:
            fuentes = fuentes_en_warn(args.ruta)
        except (OSError, ValueError, KeyError) as error:
            logging.error("No se pudo leer %s: %s", args.ruta, error)
            return 1
        print(json.dumps(fuentes))  # única línea de stdout: Airflow la toma como XCom
        return 0
    try:
        if command in ("extract", "all"):
            extract_all()
        if command in ("load", "all"):
            load_all()
    except (ExtractError, LoadError) as error:
        logging.error("%s", error)
        return 1
    return 0
