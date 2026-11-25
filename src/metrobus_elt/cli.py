"""Línea de comandos: python -m metrobus_elt extract"""

import argparse
import logging

from metrobus_elt.extract import ExtractError, extract_all


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="metrobus_elt", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("extract", help="descarga los CSV del portal a data/raw/")
    parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        extract_all()
    except ExtractError as error:
        logging.error("%s", error)
        return 1
    return 0
