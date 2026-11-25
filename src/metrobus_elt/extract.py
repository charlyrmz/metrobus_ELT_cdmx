"""Extract: descarga los CSV del portal a data/raw/ sin modificarlos.

Cada archivo se guarda como {recurso}_{fecha de descarga}.csv y se registra en
data/raw/manifest.json (URL, tamaño, SHA256, fecha). El manifiesto da idempotencia: si el
portal sigue publicando el mismo contenido, no se vuelve a descargar.
"""

import hashlib
import json
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import requests

from metrobus_elt import config
from metrobus_elt.config import Resource

logger = logging.getLogger(__name__)

MANIFEST_NAME = "manifest.json"
RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


class ExtractError(RuntimeError):
    """La extracción no se pudo completar."""


class _RetryableError(Exception):
    """Falla pasajera (red, 5xx, descarga corrupta): vale la pena reintentar."""


def _with_retries[T](action: Callable[[], T], description: str, sleep=time.sleep) -> T:
    """Reintenta con espera exponencial: 2 s, 4 s, 8 s...

    Solo reintenta fallas pasajeras. Un 404 no se arregla esperando, así que falla de inmediato.
    """
    for attempt in range(1, config.MAX_ATTEMPTS + 1):
        try:
            return action()
        except (
            _RetryableError,
            requests.ConnectionError,
            requests.Timeout,
            requests.exceptions.ChunkedEncodingError,
        ) as error:
            if attempt == config.MAX_ATTEMPTS:
                raise ExtractError(
                    f"{description}: falló tras {attempt} intentos. Último error: {error}"
                ) from error
            wait = config.BACKOFF_SECONDS * 2 ** (attempt - 1)
            logger.warning(
                "%s: intento %d falló (%s); espero %.0f s", description, attempt, error, wait
            )
            sleep(wait)
        except requests.RequestException as error:
            raise ExtractError(f"{description}: {error}") from error
    raise AssertionError("inalcanzable")


def _check_status(response: requests.Response) -> None:
    if response.status_code in RETRYABLE_STATUS:
        raise _RetryableError(f"HTTP {response.status_code}")
    response.raise_for_status()


def fetch_package(session: requests.Session, sleep=time.sleep) -> dict:
    """Consulta los metadatos del dataset en la API CKAN."""

    def action() -> dict:
        response = session.get(
            config.CKAN_API_URL,
            params={"id": config.CKAN_PACKAGE_ID},
            timeout=config.TIMEOUT_SECONDS,
        )
        _check_status(response)
        return response.json()

    payload = _with_retries(action, "API CKAN", sleep)
    if not payload.get("success"):
        raise ExtractError(f"La API CKAN respondió con error: {payload.get('error')}")
    return payload["result"]


def find_resource(package: dict, resource: Resource) -> dict:
    """Busca el recurso por id y, si no está, por nombre."""
    candidates = package.get("resources", [])
    for field, expected in (("id", resource.ckan_id), ("name", resource.ckan_name)):
        for candidate in candidates:
            if (candidate.get(field) or "").strip() == expected:
                return candidate
    raise ExtractError(
        f"No encontré '{resource.ckan_name}' en el dataset. "
        f"Recursos publicados: {[c.get('name') for c in candidates]}"
    )


def sha256_of(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def load_manifest(raw_dir: Path) -> dict:
    path = raw_dir / MANIFEST_NAME
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _save_manifest(raw_dir: Path, manifest: dict) -> None:
    temporary = raw_dir / f"{MANIFEST_NAME}.part"
    temporary.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(raw_dir / MANIFEST_NAME)


def _is_current(entry: dict | None, remote: dict, raw_dir: Path) -> bool:
    """¿Ya tenemos, íntegro, lo mismo que publica el portal?"""
    if entry is None:
        return False
    path = raw_dir / entry["file"]
    return (
        path.exists()
        and entry["url"] == remote["url"]
        and entry["source_last_modified"] == remote.get("last_modified")
        and entry["sha256"] == sha256_of(path)
    )


def _download(session: requests.Session, remote: dict, target: Path, sleep) -> bool | None:
    """Descarga a un archivo .part y lo renombra solo si está completo.

    Así, una descarga interrumpida nunca deja un CSV truncado que Load pudiera leer.

    Devuelve si el MD5 coincide con el publicado por CKAN (None si no publica). Una diferencia
    solo genera una advertencia: el portal tiene MD5 desactualizados en archivos íntegros
    (ver docs/data_profile.md). Lo que sí se exige es recibir los bytes de Content-Length.
    """
    temporary = target.with_suffix(".part")
    expected_md5 = (remote.get("hash") or "").lower()

    def action() -> str:
        md5 = hashlib.md5(usedforsecurity=False)
        first_bytes = b""
        received = 0
        with session.get(remote["url"], stream=True, timeout=config.TIMEOUT_SECONDS) as response:
            _check_status(response)
            declared = response.headers.get("Content-Length")
            encoded = response.headers.get("Content-Encoding")
            with temporary.open("wb") as file:
                for chunk in response.iter_content(chunk_size=64 * 1024):
                    first_bytes = first_bytes or chunk[:64]
                    md5.update(chunk)
                    received += len(chunk)
                    file.write(chunk)
        if not first_bytes:
            raise _RetryableError("el archivo llegó vacío")
        if first_bytes.lstrip().startswith(b"<"):
            raise _RetryableError("llegó HTML en lugar de CSV (¿página de error del portal?)")
        # Si la respuesta viene comprimida, Content-Length no es el tamaño final del archivo.
        if declared and not encoded and received != int(declared):
            raise _RetryableError(f"llegaron {received} de {declared} bytes")
        return md5.hexdigest()

    try:
        actual_md5 = _with_retries(action, target.name, sleep)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)

    if len(expected_md5) != 32:
        return None
    if actual_md5 != expected_md5:
        logger.warning("%s: MD5 %s distinto al publicado %s", target.name, actual_md5, expected_md5)
    return actual_md5 == expected_md5


def extract_all(
    raw_dir: Path = config.RAW_DIR,
    session: requests.Session | None = None,
    now: datetime | None = None,
    sleep=time.sleep,
    resources: tuple[Resource, ...] = config.RESOURCES,
) -> dict:
    """Descarga los recursos que falten o hayan cambiado y devuelve el manifiesto."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    session = session or requests.Session()
    now = now or datetime.now(UTC)
    manifest = load_manifest(raw_dir)

    package = fetch_package(session, sleep)
    for resource in resources:
        remote = find_resource(package, resource)
        previous = manifest.get(resource.key)
        if _is_current(previous, remote, raw_dir):
            logger.info("%s: sin cambios, se omite", resource.key)
            continue

        target = raw_dir / f"{resource.key}_{now.astimezone():%Y-%m-%d}.csv"
        md5_matches = _download(session, remote, target, sleep)
        manifest[resource.key] = {
            "file": target.name,
            "url": remote["url"],
            "source_last_modified": remote.get("last_modified"),
            "downloaded_at": now.isoformat(timespec="seconds"),
            "size_bytes": target.stat().st_size,
            "sha256": sha256_of(target),
            "md5_matches_portal": md5_matches,
        }
        # Se guarda tras cada archivo: si el siguiente falla, no se repite este.
        _save_manifest(raw_dir, manifest)
        logger.info(
            "%s: %s bytes, sha256 %s",
            target.name,
            f"{manifest[resource.key]['size_bytes']:,}",
            manifest[resource.key]["sha256"],
        )
    return manifest
