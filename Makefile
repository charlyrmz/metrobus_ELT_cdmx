# Funciona en Linux, macOS y Windows. En Windows, make se instala con:
#   winget install ezwinports.make
# Para usar otro intérprete: make setup PYTHON=python3.12

ifeq ($(OS),Windows_NT)
PYTHON ?= py -3.13
BIN := $(CURDIR)/.venv/Scripts
EXE := .exe
else
PYTHON ?= python3
BIN := $(CURDIR)/.venv/bin
EXE :=
endif

PY := "$(BIN)/python$(EXE)"
DBT := "$(BIN)/dbt$(EXE)"
SQLFLUFF := "$(BIN)/sqlfluff$(EXE)"

.PHONY: setup extract load transform test lint docs analysis all \
        airflow-up airflow-down airflow-logs airflow-run

setup:      ## Crea el entorno virtual e instala dependencias
	$(PYTHON) -m venv .venv
	$(PY) -m pip install --quiet --upgrade pip
	$(PY) -m pip install --quiet -r requirements.txt
	$(PY) -m pip install --quiet --no-deps -e .
	cd dbt_metrobus && $(DBT) deps --profiles-dir .

extract:    ## E: descarga los CSV del portal a data/raw/
	$(PY) -m metrobus_elt extract

load:       ## L: carga los CSV sin transformar al esquema raw de DuckDB
	$(PY) -m metrobus_elt load

transform:  ## T: construye y prueba los modelos dbt
	cd dbt_metrobus && $(DBT) build --profiles-dir . $(DBT_ARGS)

test:       ## Pruebas de Python (sin red)
	$(PY) -m pytest

lint:       ## Estilo de Python y SQL
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .
	cd dbt_metrobus && $(SQLFLUFF) lint models tests
	cd dbt_metrobus && $(SQLFLUFF) lint --config .sqlfluff --templater raw ../analysis/sql

docs:       ## Documentación y linaje de dbt, y docs/data_dictionary.md
	cd dbt_metrobus && $(DBT) docs generate --profiles-dir .
	$(PY) scripts/generar_diccionario.py

analysis:   ## Regenera las gráficas de docs/img/ a partir de los marts
	$(PY) analysis/analizar.py

all: setup extract load transform test   ## Todo, desde un clon limpio

# Orquestación con Airflow (solo requiere Docker; ver docker-compose.yaml)
COMPOSE := docker compose

airflow-up:   ## Construye la imagen y levanta Airflow (UI en http://127.0.0.1:8080)
	$(COMPOSE) up --build --detach --wait

airflow-down: ## Detiene Airflow (conserva la base de metadatos en su volumen)
	$(COMPOSE) down

airflow-logs: ## Sigue el log del scheduler, donde corren las tareas
	$(COMPOSE) logs --follow airflow-scheduler

airflow-run:  ## Dispara el DAG metrobus_mensual a mano
	$(COMPOSE) exec airflow-scheduler airflow dags trigger metrobus_mensual
