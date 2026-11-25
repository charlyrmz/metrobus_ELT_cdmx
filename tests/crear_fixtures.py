"""Regenera data/fixtures/ a partir de data/raw/ (requiere `make extract`).

Copia líneas completas, byte a byte, de las fechas que contienen los casos raros descritos en
docs/data_profile.md. Así las pruebas y la CI usan datos reales sin descargar nada.

Uso: python tests/crear_fixtures.py
"""

import json
import sys

from metrobus_elt import config
from metrobus_elt.extract import load_manifest, sha256_of

FIXTURES_DIR = config.PROJECT_ROOT / "data" / "fixtures"

FECHAS = {
    "2005-07-26": "primer día, con valor atípico y NaN en las líneas que aún no operaban",
    "2005-07-27": "día normal de 2005",
    "2008-12-16": "último día sin datos de la Línea 2",
    "2008-12-17": "primer día de la Línea 2",
    "2017-09-20": "atípico bajo de la Línea 2 (9 pasajeros)",
    "2018-05-01": "último NaN de la serie",
    "2018-05-02": "primer día de la Línea 7",
    "2020-12-31": "último día que solo existe en Simple",
    "2021-01-01": "primer día de Desglosada",
    "2022-01-01": "corte que anuncia el portal",
    "2023-01-01": "grafía 'linea N'",
    "2025-01-01": "decimales en la Línea 4",
    "2025-01-02": "decimales en la Línea 4",
    "2026-06-30": "último día con la grafía 'Línea N'",
    "2026-07-01": "primer día con la grafía 'Linea N'",
    "2026-10-30": "penúltimo día publicado",
    "2026-10-31": "último día publicado",
}


def main() -> None:
    raw = load_manifest(config.RAW_DIR)
    if not raw:
        sys.exit("No hay datos en data/raw/. Corre primero: make extract")

    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    prefijos = tuple(f"{fecha},".encode() for fecha in FECHAS)
    manifest = {}
    for tabla in config.RAW_TABLES:
        origen = config.RAW_DIR / raw[tabla]["file"]
        encabezado, *filas = origen.read_bytes().splitlines(keepends=True)
        destino = FIXTURES_DIR / f"{tabla}.csv"
        destino.write_bytes(encabezado + b"".join(f for f in filas if f.startswith(prefijos)))
        manifest[tabla] = {
            "file": destino.name,
            "size_bytes": destino.stat().st_size,
            "sha256": sha256_of(destino),
        }
    texto = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    (FIXTURES_DIR / "manifest.json").write_text(texto, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
