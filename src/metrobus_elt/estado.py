"""Estado de la fuente: ¿cambió desde la última corrida completa?

El registro ultima_corrida_ok.json guarda las huellas (sha256) de las tablas crudas tal como
estaban cuando load y dbt terminaron bien. Si la fuente no cambió respecto a ese registro, se
pueden saltar load y dbt. Solo se actualiza al final de una corrida exitosa: si algo falla, el
registro queda viejo y la siguiente corrida vuelve a intentarlo.
"""

import json
from pathlib import Path

from metrobus_elt import config
from metrobus_elt.extract import load_manifest

REGISTRO_CORRIDA_OK = "ultima_corrida_ok.json"


def huellas_actuales(raw_dir: Path) -> dict[str, str]:
    """{tabla: sha256} del manifiesto, solo de las tablas que load lleva al warehouse."""
    manifiesto = load_manifest(raw_dir)
    return {
        tabla: manifiesto[tabla]["sha256"] for tabla in config.RAW_TABLES if tabla in manifiesto
    }


def fuente_cambio(raw_dir: Path = config.RAW_DIR) -> bool:
    """True si las huellas actuales difieren de las de la última corrida completa.

    Si falta el registro o alguna tabla no aparece en el manifiesto, devuelve True: que load
    dé el error claro que ya tiene.
    """
    registro = raw_dir / REGISTRO_CORRIDA_OK
    if not registro.exists():
        return True
    actuales = huellas_actuales(raw_dir)
    if set(actuales) != set(config.RAW_TABLES):
        return True
    return actuales != json.loads(registro.read_text(encoding="utf-8"))


def marcar_corrida_ok(raw_dir: Path = config.RAW_DIR) -> None:
    """Guarda las huellas actuales como las de la última corrida completa (escritura atómica)."""
    temporal = raw_dir / f"{REGISTRO_CORRIDA_OK}.part"
    temporal.write_text(
        json.dumps(huellas_actuales(raw_dir), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    temporal.replace(raw_dir / REGISTRO_CORRIDA_OK)
