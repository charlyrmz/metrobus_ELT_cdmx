# Imagen de Airflow con un entorno aparte para el pipeline.
#
# Airflow vive en el entorno de la imagen oficial; el pipeline (requests, DuckDB, dbt) en
# /opt/metrobus-venv. Así sus dependencias no chocan: dbt y Airflow fijan versiones
# distintas de las mismas bibliotecas. El venv queda fuera de /opt/proyecto (donde se monta
# el repo) para que el montaje no lo tape.
FROM apache/airflow:3.4.0-python3.13

ENV METROBUS_VENV=/opt/metrobus-venv

USER root
RUN mkdir -p "$METROBUS_VENV" && chown airflow:0 "$METROBUS_VENV"
USER airflow

# Primero solo requirements.txt: si cambia el código pero no las dependencias, Docker
# reutiliza esta capa (la más lenta) desde la caché.
COPY --chown=airflow:0 requirements.txt /tmp/metrobus/requirements.txt
RUN python -m venv "$METROBUS_VENV" \
    && PIP_USER=false "$METROBUS_VENV/bin/pip" install --no-cache-dir \
        -r /tmp/metrobus/requirements.txt

# El paquete se instala copiado (no editable) y sin dependencias, que ya están arriba.
# Por eso las rutas de datos llegan por variables de entorno (ver docker-compose.yaml).
COPY --chown=airflow:0 pyproject.toml /tmp/metrobus/pyproject.toml
COPY --chown=airflow:0 src /tmp/metrobus/src
RUN PIP_USER=false "$METROBUS_VENV/bin/pip" install --no-cache-dir --no-deps /tmp/metrobus \
    && rm -rf /tmp/metrobus
