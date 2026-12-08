"""DAG mensual del ELT Metrobús: extract → ¿cambió? → load → dbt build → marcar ok, y frescura.

Las tareas son Bash y llaman a la CLI del proyecto con el venv propio del pipeline
(METROBUS_VENV), aparte del entorno de Airflow. Las rutas de datos llegan por las variables de
entorno que define docker-compose.yaml.
"""

import json
from datetime import timedelta

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import TriggerRule, dag, task

from avisos import avisar_fallo, enviar, mensaje_frescura

CLI = "$METROBUS_VENV/bin/python -m metrobus_elt"
DBT = "$METROBUS_VENV/bin/dbt"
DIR_DBT = "/opt/proyecto/dbt_metrobus"


@dag(
    dag_id="metrobus_mensual",
    schedule="0 6 5 * *",
    start_date=pendulum.datetime(2026, 12, 1, tz="America/Mexico_City"),
    catchup=False,
    max_active_runs=1,
    default_args={
        "on_failure_callback": avisar_fallo,
        "retries": 0,
        # Sin tope, una tarea colgada bloquearía el DAG (max_active_runs=1) sin avisar: al
        # vencer, la tarea falla y sale el aviso rojo.
        "execution_timeout": timedelta(minutes=30),
    },
    tags=["metrobus", "elt"],
    doc_md="""
### ELT mensual de la afluencia del Metrobús CDMX

Corre el día 5 de cada mes a las 06:00 (hora de la Ciudad de México).

1. **extraer** descarga los CSV del portal de datos abiertos.
2. **verificar_cambio** compara su SHA256 con el de la última corrida completa. Si no
   cambió, sale con 99 y Airflow salta `cargar`, `transformar` y `marcar_corrida_ok`.
3. **cargar** → **transformar** (`dbt build`) → **marcar_corrida_ok**: el registro solo se
   escribe si todo terminó bien, así que una corrida fallida se reintenta el mes siguiente.
4. **frescura** (`dbt source freshness`) corre siempre, también si se saltó la rama de carga.
   Con fuentes en *warn*, **avisar_frescura** manda un aviso amarillo a Discord.

Cualquier tarea fallida manda un aviso rojo a Discord (si hay webhook configurado).
""",
)
def metrobus_mensual():
    extraer = BashOperator(
        task_id="extraer",
        bash_command=f"{CLI} extract",
        # El portal puede estar caído; la CLI ya reintenta 4 veces en el momento.
        retries=1,
        retry_delay=timedelta(minutes=30),
    )
    # Código 99 = la fuente no cambió: BashOperator marca la tarea como skipped
    # (skip_on_exit_code vale 99 por defecto) y el salto se propaga a las siguientes.
    verificar_cambio = BashOperator(task_id="verificar_cambio", bash_command=f"{CLI} cambio")
    cargar = BashOperator(task_id="cargar", bash_command=f"{CLI} load")
    # `dbt deps` aquí, y no en el host: desde un clon limpio basta con Docker.
    transformar = BashOperator(
        task_id="transformar",
        bash_command=f"{DBT} deps --quiet && {DBT} build",
        cwd=DIR_DBT,
    )
    marcar_corrida_ok = BashOperator(task_id="marcar_corrida_ok", bash_command=f"{CLI} marcar-ok")
    # none_failed: corre si la rama de carga terminó bien o se saltó, no si falló.
    # BashOperator solo pasa a XCom la ÚLTIMA línea de salida (stdout y stderr mezclados).
    # Para que sea siempre la lista JSON de fuentes en warn, se escribe a un archivo y se
    # termina con `cat`, aunque dbt o la CLI impriman algo después.
    frescura = BashOperator(
        task_id="frescura",
        bash_command=(
            f"{DBT} deps --quiet && {DBT} source freshness"
            f" && {CLI} frescura target/sources.json > target/fuentes_en_warn.json"
            " && cat target/fuentes_en_warn.json"
        ),
        cwd=DIR_DBT,
        trigger_rule=TriggerRule.NONE_FAILED,
    )

    @task
    def avisar_frescura(salida_frescura: str) -> None:
        """Manda un aviso amarillo a Discord si alguna fuente quedó en warn."""
        fuentes = json.loads(salida_frescura)
        if fuentes:
            enviar(mensaje_frescura(fuentes))

    (
        extraer
        >> verificar_cambio
        >> cargar
        >> transformar
        >> marcar_corrida_ok
        >> frescura
        >> avisar_frescura(frescura.output)
    )


metrobus_mensual()
