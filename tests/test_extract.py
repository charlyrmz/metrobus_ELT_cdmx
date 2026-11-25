"""Pruebas de Extract con respuestas simuladas: ninguna toca la red."""

import hashlib
import json
from datetime import UTC, datetime

import pytest
import requests

from metrobus_elt import config
from metrobus_elt.config import Resource
from metrobus_elt.extract import ExtractError, extract_all, find_resource

RESOURCE = Resource("afluencia_simple", "id-1", "Afluencia (Simple)")
URL = "https://portal.test/simple_10_2026.csv"
CSV = "fecha,linea,afluencia\n2021-01-01,Línea 1,100\n".encode()
DAY_1 = datetime(2026, 11, 24, 12, tzinfo=UTC)
DAY_2 = datetime(2026, 12, 24, 12, tzinfo=UTC)


class FakeResponse:
    def __init__(self, status=200, body=b"", payload=None, breaks=False, declared=None):
        self.status_code, self.body, self.payload, self.breaks = status, body, payload, breaks
        self.headers = {"Content-Length": str(declared or len(body))}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def iter_content(self, chunk_size):
        if self.breaks:
            yield self.body[:10]
            raise requests.exceptions.ChunkedEncodingError("conexión cortada")
        yield self.body


class FakeSession:
    """Devuelve metadatos para la API y respuestas en orden para la descarga."""

    def __init__(self, downloads, **metadata):
        remote = {"id": "id-1", "name": "Afluencia (Simple)", "url": URL, "last_modified": "v1"}
        remote |= metadata
        self.package = {"success": True, "result": {"resources": [remote]}}
        self.downloads = list(downloads)
        self.download_calls = 0

    def get(self, url, **kwargs):
        assert kwargs["timeout"] == config.TIMEOUT_SECONDS
        if url == config.CKAN_API_URL:
            return FakeResponse(payload=self.package)
        self.download_calls += 1
        response = self.downloads.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def run(session, raw_dir, now=DAY_1, waits=None):
    sleep = (waits if waits is not None else []).append
    return extract_all(raw_dir, session, now, sleep, (RESOURCE,))


def csv_files(raw_dir):
    return sorted(p.name for p in raw_dir.glob("*.csv"))


def test_guarda_bytes_identicos_y_registra_manifiesto(tmp_path):
    manifest = run(FakeSession([FakeResponse(body=CSV)]), tmp_path)

    assert (tmp_path / "afluencia_simple_2026-11-24.csv").read_bytes() == CSV
    entry = manifest["afluencia_simple"]
    assert entry["size_bytes"] == len(CSV)
    assert entry["sha256"] == hashlib.sha256(CSV).hexdigest()
    assert json.loads((tmp_path / "manifest.json").read_text("utf-8")) == manifest


def test_es_idempotente_si_el_portal_no_cambio(tmp_path):
    first = run(FakeSession([FakeResponse(body=CSV)]), tmp_path)
    session = FakeSession([])
    assert run(session, tmp_path, DAY_2) == first
    assert session.download_calls == 0
    assert csv_files(tmp_path) == ["afluencia_simple_2026-11-24.csv"]


def test_actualizacion_retroactiva_conserva_la_version_anterior(tmp_path):
    run(FakeSession([FakeResponse(body=CSV)]), tmp_path)
    new = CSV + "2021-01-02,Línea 1,200\n".encode()
    manifest = run(FakeSession([FakeResponse(body=new)], last_modified="v2"), tmp_path, DAY_2)

    assert manifest["afluencia_simple"]["file"] == "afluencia_simple_2026-12-24.csv"
    assert len(csv_files(tmp_path)) == 2


def test_vuelve_a_descargar_si_el_archivo_local_se_altero(tmp_path):
    run(FakeSession([FakeResponse(body=CSV)]), tmp_path)
    (tmp_path / "afluencia_simple_2026-11-24.csv").write_bytes(b"corrupto")
    run(FakeSession([FakeResponse(body=CSV)]), tmp_path)
    assert (tmp_path / "afluencia_simple_2026-11-24.csv").read_bytes() == CSV


@pytest.mark.parametrize(
    "failure",
    [
        FakeResponse(status=503),
        FakeResponse(body=CSV, breaks=True),
        FakeResponse(body=b""),
        FakeResponse(body=CSV, declared=len(CSV) + 5),
        FakeResponse(body=b"<html>error</html>"),
        requests.ConnectionError("sin red"),
        requests.Timeout("lento"),
    ],
    ids=["503", "corte", "vacio", "truncado", "html", "conexion", "timeout"],
)
def test_reintenta_fallas_pasajeras(tmp_path, failure):
    waits = []
    run(FakeSession([failure, FakeResponse(body=CSV)]), tmp_path, waits=waits)
    assert (tmp_path / "afluencia_simple_2026-11-24.csv").read_bytes() == CSV
    assert waits == [config.BACKOFF_SECONDS]


def test_falla_al_agotar_intentos_sin_dejar_archivos(tmp_path):
    waits = []
    with pytest.raises(ExtractError, match="4 intentos"):
        run(FakeSession([FakeResponse(status=503)] * 4), tmp_path, waits=waits)
    assert waits == [2, 4, 8]
    assert list(tmp_path.iterdir()) == []


def test_no_reintenta_un_404(tmp_path):
    session = FakeSession([FakeResponse(status=404)])
    with pytest.raises(ExtractError, match="404"):
        run(session, tmp_path)
    assert session.download_calls == 1


@pytest.mark.parametrize(
    ("published", "expected"),
    [(hashlib.md5(CSV).hexdigest(), True), ("0" * 32, False), ("", None)],
)
def test_md5_publicado_se_registra_sin_bloquear(tmp_path, caplog, published, expected):
    manifest = run(FakeSession([FakeResponse(body=CSV)], hash=published), tmp_path)
    assert manifest["afluencia_simple"]["md5_matches_portal"] is expected
    assert ("distinto al publicado" in caplog.text) is (expected is False)


def test_un_fallo_conserva_la_version_anterior(tmp_path):
    run(FakeSession([FakeResponse(body=CSV)]), tmp_path)
    with pytest.raises(ExtractError):
        run(FakeSession([FakeResponse(status=404)], last_modified="v2"), tmp_path)
    assert (tmp_path / "afluencia_simple_2026-11-24.csv").read_bytes() == CSV


def test_busca_por_nombre_si_el_id_cambio():
    package = {"resources": [{"id": "otro", "name": "Afluencia (Simple)", "url": URL}]}
    assert find_resource(package, RESOURCE)["id"] == "otro"


def test_error_claro_si_el_recurso_desaparecio():
    with pytest.raises(ExtractError, match="Recursos publicados"):
        find_resource({"resources": [{"id": "x", "name": "Otro"}]}, RESOURCE)


def test_error_de_la_api(tmp_path):
    session = FakeSession([])
    session.package = {"success": False, "error": "Not found"}
    with pytest.raises(ExtractError, match="API CKAN"):
        run(session, tmp_path)
