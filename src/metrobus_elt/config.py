"""Rutas, URLs y parámetros del pipeline en un solo lugar."""

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Las variables de entorno permiten que la CI apunte a data/fixtures y a otra base.
RAW_DIR = Path(os.environ.get("METROBUS_RAW_DIR", PROJECT_ROOT / "data" / "raw"))
DUCKDB_PATH = Path(
    os.environ.get("METROBUS_DUCKDB_PATH", PROJECT_ROOT / "warehouse" / "metrobus.duckdb")
)

CKAN_API_URL = "https://datos.cdmx.gob.mx/api/3/action/package_show"
CKAN_PACKAGE_ID = "afluencia-diaria-de-metrobus-cdmx"

TIMEOUT_SECONDS = (10, 120)  # (conexión, lectura)
MAX_ATTEMPTS = 4
BACKOFF_SECONDS = 2.0


@dataclass(frozen=True)
class Resource:
    """Un recurso del dataset.

    Se identifica por su id de CKAN y no por su URL: el nombre del archivo cambia cada mes
    (afluenciamb_simple_10_2026.csv) y una URL fija dejaría de apuntar a lo más reciente.
    Si el portal recreara el recurso con otro id, se usa el nombre como respaldo.
    """

    key: str
    ckan_id: str
    ckan_name: str


RESOURCES = (
    Resource(
        "diccionario_simple",
        "8079033e-5e1f-4d09-8571-fc6cdd216a32",
        "Diccionario de Datos",
    ),
    Resource(
        "diccionario_desglosada",
        "de16751e-18d1-4cf9-abd0-4fbf36fcbe39",
        "Diccionario Afluencia Desglosada - MB",
    ),
    Resource(
        "afluencia_desglosada",
        "d122639e-a56a-4f26-a8b7-983464d11aaa",
        "Afluencia Diaria del Metrobús (Desglosada)",
    ),
    Resource(
        "afluencia_simple",
        "f7943c47-835d-4078-93ea-906f64b72f3b",
        "Afluencia Diaria del Metrobús (Simple)",
    ),
)

# Recursos que Load lleva al warehouse (los diccionarios son documentación, no datos).
RAW_TABLES = ("afluencia_simple", "afluencia_desglosada")
