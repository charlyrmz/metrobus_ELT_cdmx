"""Avisos a Discord por fallo de tarea y por frescura de las fuentes.

Solo usa la biblioteca estándar y `requests`; no importa Airflow, para poder probarse
en el entorno del host. La URL del webhook es un secreto: nunca se escribe en el log.
"""

import logging
import os

import requests

ROJO = 0xE74C3C
AMARILLO = 0xF1C40F
VARIABLE_WEBHOOK = "METROBUS_DISCORD_WEBHOOK_URL"

logger = logging.getLogger(__name__)

# urllib3 en nivel DEBUG registra la ruta de la petición, y en Discord esa ruta contiene el
# token del webhook. Se fija WARNING para que el secreto no llegue nunca a los logs.
logging.getLogger("urllib3").setLevel(logging.WARNING)


def mensaje_fallo(dag_id: str, task_id: str, fecha_logica: str, url_log: str) -> dict:
    """Arma el payload de Discord para el fallo de una tarea."""
    descripcion = f"DAG: {dag_id}\nTarea: {task_id}\nFecha lógica: {fecha_logica}\nLog: {url_log}"
    return {"embeds": [{"title": "Falló una tarea", "description": descripcion, "color": ROJO}]}


def mensaje_frescura(fuentes: list[str]) -> dict:
    """Arma el payload de Discord para fuentes con dos o más corridas sin datos nuevos."""
    lista = "\n".join(f"- {fuente}" for fuente in fuentes)
    descripcion = f"Estas fuentes llevan dos o más corridas sin datos nuevos:\n{lista}"
    return {
        "embeds": [
            {"title": "Fuentes sin datos nuevos", "description": descripcion, "color": AMARILLO}
        ]
    }


def enviar(payload: dict) -> bool:
    """Envía el payload al webhook de Discord. Nunca lanza ni registra la URL."""
    url = os.environ.get(VARIABLE_WEBHOOK)
    if not url:
        logger.info("Sin %s configurada: no se envía el aviso a Discord.", VARIABLE_WEBHOOK)
        return False
    try:
        respuesta = requests.post(url, json=payload, timeout=10)
    except requests.RequestException as error:
        # No se registra str(error): puede incluir la URL del webhook.
        logger.warning("No se pudo enviar el aviso a Discord (%s).", type(error).__name__)
        return False
    if respuesta.status_code >= 400:
        logger.warning("Discord rechazó el aviso con estado HTTP %s.", respuesta.status_code)
        return False
    return True


def avisar_fallo(context) -> None:
    """Callback de Airflow `on_failure_callback`: avisa a Discord del fallo de la tarea."""
    ti = context["ti"]
    # Airflow 3 omite `logical_date` del contexto en las corridas sin fecha lógica (trigger
    # manual); en ese caso se usa `run_after` y se aclara en el texto.
    fecha = context.get("logical_date")
    if fecha is not None:
        fecha_logica = fecha.isoformat()
    else:
        run_after = getattr(context.get("dag_run"), "run_after", None)
        if run_after is not None:
            fecha_logica = f"{run_after.isoformat()} (run_after; corrida sin fecha lógica)"
        else:
            fecha_logica = "sin fecha lógica"
    enviar(mensaje_fallo(ti.dag_id, ti.task_id, fecha_logica, ti.log_url))
