"""Línea de comandos: python -m metrobus_elt extract|load|all"""

import argparse
import logging

from metrobus_elt.extract import ExtractError, extract_all
from metrobus_elt.load import LoadError, load_all


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="metrobus_elt", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("extract", help="descarga los CSV del portal a data/raw/")
    commands.add_parser("load", help="carga los CSV sin transformar al esquema raw de DuckDB")
    commands.add_parser("all", help="extract y después load")
    command = parser.parse_args(argv).command

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        if command in ("extract", "all"):
            extract_all()
        if command in ("load", "all"):
            load_all()
    except (ExtractError, LoadError) as error:
        logging.error("%s", error)
        return 1
    return 0
