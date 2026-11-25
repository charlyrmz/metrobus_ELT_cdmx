"""Load: copia los CSV al esquema `raw` de DuckDB sin transformarlos.

Todas las columnas de la fuente entran como texto. Convertir tipos aquí sería transformar antes
de cargar (ETL); en ELT los casts viven en dbt, donde quedan versionados, probados y se pueden
corregir sin volver a descargar.

Estrategia: recarga completa (CREATE OR REPLACE). La fuente publica el histórico entero en cada
archivo y puede corregir fechas pasadas, así que reemplazar todo es la única forma simple de no
conservar valores viejos. Son unas 84 mil filas y tarda menos de un segundo. Una carga
incremental convendría si el volumen hiciera lenta la recarga, si la fuente entregara solo los
cambios o si hubiera que conservar el historial de versiones dentro del warehouse.
"""

import csv
import logging
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from metrobus_elt import config
from metrobus_elt.extract import load_manifest, sha256_of

logger = logging.getLogger(__name__)


class LoadError(RuntimeError):
    """La carga no se pudo completar."""


def _source_path(raw_dir: Path, manifest: dict, table: str) -> Path:
    """Ubica el archivo vigente según el manifiesto y comprueba que no se haya alterado."""
    if table not in manifest:
        raise LoadError(
            f"{table}: no aparece en {raw_dir / 'manifest.json'}. Corre antes: make extract"
        )
    path = raw_dir / manifest[table]["file"]
    if not path.exists():
        raise LoadError(f"{table}: falta el archivo {path}. Corre de nuevo: make extract")
    if sha256_of(path) != manifest[table]["sha256"]:
        raise LoadError(
            f"{table}: {path.name} cambió después de descargarse. Corre de nuevo: make extract"
        )
    return path


def _header(path: Path) -> list[str]:
    """Nombres de columna, tal como vienen en la primera línea del archivo."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            return next(csv.reader(file), [])
    except UnicodeDecodeError as error:
        raise LoadError(f"{path.name} no está en UTF-8: {error}") from error


def _literal(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def _load_table(
    connection: duckdb.DuckDBPyConnection, table: str, path: Path, loaded_at: datetime
) -> int:
    # `table` sale de config.RAW_TABLES (constantes del código), nunca de datos externos.
    # Con la autodetección activa, DuckDB puede saltarse filas en silencio si el archivo viene mal
    # formado. Por eso se apaga y se declaran las columnas (todas VARCHAR): un CSV roto falla.
    # Al declararlas, all_varchar ya no hace falta.
    columns = ", ".join(f"{_literal(name)}: 'VARCHAR'" for name in _header(path))
    if not columns:
        raise LoadError(f"{table}: {path.name} está vacío")
    connection.execute(
        f"""
        create or replace table raw.{table} as
        select
            *,
            cast($loaded_at as timestamp) as _loaded_at,
            cast($source_file as varchar) as _source_file
        from read_csv(
            $path,
            auto_detect = false,
            columns = {{{columns}}},
            header = true,
            delim = ',',
            quote = '"',
            escape = '"',
            encoding = 'utf-8'
        )
        """,
        {"loaded_at": loaded_at, "source_file": path.name, "path": str(path)},
    )
    rows = connection.execute(f"select count(*) from raw.{table}").fetchall()[0][0]
    if rows == 0:
        raise LoadError(f"{table}: {path.name} no tiene filas")
    return rows


def load_all(
    raw_dir: Path = config.RAW_DIR,
    database: Path = config.DUCKDB_PATH,
    now: datetime | None = None,
) -> dict[str, int]:
    """Recarga todas las tablas crudas y devuelve las filas de cada una.

    Va en una sola transacción: si una tabla falla, ninguna cambia. Así nunca conviven una Simple
    nueva y una Desglosada vieja.
    """
    manifest = load_manifest(raw_dir)
    paths = {table: _source_path(raw_dir, manifest, table) for table in config.RAW_TABLES}
    # UTC sin zona: es lo que dbt supone al calcular `source freshness`.
    loaded_at = (now or datetime.now(UTC)).astimezone(UTC).replace(tzinfo=None, microsecond=0)

    database.parent.mkdir(parents=True, exist_ok=True)
    try:
        connection = duckdb.connect(str(database))
    except duckdb.IOException as error:
        raise LoadError(
            f"No pude abrir {database}. ¿Está abierta en otro programa? Detalle: {error}"
        ) from error

    with connection:
        connection.execute("begin")
        try:
            connection.execute("create schema if not exists raw")
            rows = {
                table: _load_table(connection, table, path, loaded_at)
                for table, path in paths.items()
            }
        except duckdb.Error as error:
            connection.execute("rollback")
            raise LoadError(f"DuckDB rechazó la carga: {error}") from error
        except LoadError:
            connection.execute("rollback")
            raise
        connection.execute("commit")

    for table, count in rows.items():
        logger.info("raw.%s: %s filas desde %s", table, f"{count:,}", paths[table].name)
    return rows
