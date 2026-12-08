"""Lectura del resultado de `dbt source freshness` (target/sources.json).

dbt marca `warn` cuando la fuente supera warn_after y `error` cuando supera error_after. El
error ya hace fallar la tarea de dbt, así que aquí solo interesan las fuentes en `warn`: el DAG
las usa para avisar sin detener la corrida.
"""

import json
from pathlib import Path


def fuentes_en_warn(ruta_sources: Path) -> list[str]:
    """Nombres "<fuente>.<tabla>" con status "warn", ordenados alfabéticamente.

    El unique_id de dbt es "source.<proyecto>.<fuente>.<tabla>": se toman sus dos últimas partes.
    """
    resultados = json.loads(ruta_sources.read_text(encoding="utf-8"))["results"]
    return sorted(
        ".".join(r["unique_id"].split(".")[-2:]) for r in resultados if r["status"] == "warn"
    )
