"""Pruebas de los avisos a Discord (dags/avisos.py)."""

import logging
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
import requests

import avisos

URL = "https://discord.example/api/webhooks/123/token-secreto"


class _Respuesta:
    def __init__(self, status_code: int = 204):
        self.status_code = status_code


@pytest.fixture
def con_url(monkeypatch):
    monkeypatch.setenv(avisos.VARIABLE_WEBHOOK, URL)


@pytest.fixture
def sin_url(monkeypatch):
    monkeypatch.delenv(avisos.VARIABLE_WEBHOOK, raising=False)


def _espiar_post(monkeypatch, respuesta=None, error=None):
    llamadas = []

    def falso_post(url, **kwargs):
        llamadas.append((url, kwargs))
        if error is not None:
            raise error
        return respuesta or _Respuesta()

    monkeypatch.setattr(avisos.requests, "post", falso_post)
    return llamadas


def test_mensaje_fallo_contiene_datos():
    payload = avisos.mensaje_fallo("mi_dag", "mi_tarea", "2026-01-01T00:00:00", "http://log")
    embed = payload["embeds"][0]
    texto = embed["title"] + embed["description"]
    for valor in ("mi_dag", "mi_tarea", "2026-01-01T00:00:00", "http://log"):
        assert valor in texto
    assert embed["color"] == avisos.ROJO


def test_mensaje_frescura_lista_fuentes():
    embed = avisos.mensaje_frescura(["afluencia", "festivos"])["embeds"][0]
    assert "afluencia" in embed["description"]
    assert "festivos" in embed["description"]
    assert "dos o más corridas sin datos nuevos" in embed["description"]
    assert embed["color"] == avisos.AMARILLO


def test_sin_url_no_envia_ni_falla(sin_url, monkeypatch):
    llamadas = _espiar_post(monkeypatch)
    assert avisos.enviar({"embeds": []}) is False
    assert llamadas == []


def test_envia_con_timeout(con_url, monkeypatch):
    llamadas = _espiar_post(monkeypatch)
    payload = {"embeds": [{"title": "x"}]}
    assert avisos.enviar(payload) is True
    assert llamadas == [(URL, {"json": payload, "timeout": 10})]


def test_error_de_red_no_se_propaga(con_url, monkeypatch):
    _espiar_post(monkeypatch, error=requests.ConnectionError(f"fallo en {URL}"))
    assert avisos.enviar({"embeds": []}) is False


def test_http_400_devuelve_false(con_url, monkeypatch):
    _espiar_post(monkeypatch, respuesta=_Respuesta(400))
    assert avisos.enviar({"embeds": []}) is False


@pytest.mark.parametrize("caso", ["red", "http"])
def test_url_no_aparece_en_logs(con_url, monkeypatch, caplog, caso):
    if caso == "red":
        _espiar_post(monkeypatch, error=requests.ConnectionError(f"fallo en {URL}"))
    else:
        _espiar_post(monkeypatch, respuesta=_Respuesta(500))
    with caplog.at_level(logging.DEBUG):
        assert avisos.enviar({"embeds": []}) is False
    assert caplog.records
    assert "token-secreto" not in caplog.text
    assert "discord.example" not in caplog.text


def _contexto(**extra):
    """Contexto de Airflow sin la clave `logical_date`, salvo que se pase en `extra`."""
    ti = SimpleNamespace(dag_id="d", task_id="t", log_url="http://log/1")
    return {"ti": ti, **extra}


def _capturar_avisos(monkeypatch):
    enviados = []
    monkeypatch.setattr(avisos, "enviar", lambda payload: enviados.append(payload) or True)
    return enviados


def test_avisar_fallo_usa_contexto(monkeypatch):
    enviados = _capturar_avisos(monkeypatch)
    avisos.avisar_fallo(_contexto(logical_date=datetime(2026, 3, 1, 6, 0)))
    assert enviados == [avisos.mensaje_fallo("d", "t", "2026-03-01T06:00:00", "http://log/1")]


def test_avisar_fallo_sin_clave_usa_run_after(monkeypatch):
    enviados = _capturar_avisos(monkeypatch)
    dag_run = SimpleNamespace(run_after=datetime(2026, 12, 8, 10, 0, tzinfo=UTC))
    avisos.avisar_fallo(_contexto(dag_run=dag_run))
    esperado = "2026-12-08T10:00:00+00:00 (run_after; corrida sin fecha lógica)"
    assert enviados == [avisos.mensaje_fallo("d", "t", esperado, "http://log/1")]


def test_avisar_fallo_sin_clave_ni_dag_run(monkeypatch):
    enviados = _capturar_avisos(monkeypatch)
    avisos.avisar_fallo(_contexto())
    assert enviados == [avisos.mensaje_fallo("d", "t", "sin fecha lógica", "http://log/1")]


def test_urllib3_no_registra_en_debug():
    # En DEBUG urllib3 registraría la ruta con el token del webhook.
    assert logging.getLogger("urllib3").level == logging.WARNING
