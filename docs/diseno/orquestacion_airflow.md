# Diseño: orquestación del ELT Metrobús con Airflow

Fecha: 2026-12-07 · Estado: aprobado (revisado por un agente revisor independiente)

## Intención y porqué

El pipeline ya funciona a mano (`make extract load transform`). Se orquesta con Airflow para
**aprender Airflow y Docker y mostrarlo en el portafolio**. Que los datos se actualicen solos cada
mes es un beneficio, no el requisito principal. El README debe reconocer el trade-off: para tres
pasos al mes, un cron de GitHub Actions bastaría; Airflow se elige por aprendizaje y empleabilidad.

## Metas

- Un DAG mensual que corra `extract → load → dbt build` y termine con `dbt source freshness`.
- Levantarlo en local con un solo comando (Docker Compose), en Windows, macOS o Linux.
- Saltar `load` y `dbt build` cuando la fuente no cambió (rama condicional).
- Aviso a Discord cuando falle una tarea (incluidas pruebas de dbt y frescura en error), y aviso
  amarillo cuando la frescura quede en warn.
- Pruebas y CI para lo nuevo, igual que el resto del repo.

## No metas

- Nube (VM, Composer, MWAA) y la versión BigQuery: quedan como mejora futura.
- Carga incremental, snapshots, Cosmos (un modelo de dbt por tarea).
- Alta disponibilidad, Celery, varios workers.

## Anti-metas (fracaso aunque "funcione")

- Que clonar el repo y correr `make test` / la CI actual pase a requerir Docker o Airflow.
- Que un secreto (URL del webhook, contraseñas de Postgres o de la UI) quede en git.
- Que la rama "sin cambios" oculte un fallo: un warehouse viejo por una corrida anterior fallida, o
  una fuente que dejó de publicarse sin que nadie se entere.
- Montar `docker.sock` en un contenedor.

## Restricciones

- DuckDB es un archivo con un solo escritor: nunca dos corridas a la vez.
- Airflow no corre nativo en Windows: todo va en contenedores. Docker necesita ≥ 4 GB de RAM
  (documentación oficial de Airflow).
- Dependencias fijadas a versión exacta, verificadas en PyPI al implementar (regla del repo).
- Todo en español (código, comentarios, commits, README).
- Sin coautoría de Claude en commits.

## Enfoques considerados

| Enfoque | A favor | En contra | Decisión |
|---|---|---|---|
| **A. venv aparte dentro de la imagen de Airflow + tareas Bash que llaman a la CLI** | Reusa la CLI y sus códigos de salida; aísla dependencias de dbt y Airflow; DAG corto | `dbt build` es una sola caja en el grafo | **Elegido** |
| B. Cosmos (cada modelo/prueba de dbt como tarea) | Linaje visible en Airflow, reintento por modelo | Dependencia extra; ~119 tareas para un proceso de segundos; mezcla dos aprendizajes | Mejora futura |
| C. DockerOperator (contenedor aparte por tarea) | Aislamiento total | Requiere `docker.sock` (≈ root sobre Docker del host); delicado en Windows | Descartado |

Despliegue: local con Docker Compose (elegido) frente a VM en la nube (costo mensual; la VM
gratuita de GCP tiene 1 GB, insuficiente). Aviso: webhook de Discord (elegido) frente a solo la
UI o correo SMTP.

## Lo decidido

### Calendario
- Corrida mensual el **día 5, 06:00, zona `America/Mexico_City`**. *(Propuesta de Claude:
  la fuente publica cada mes; el día 5 da margen. Ajustable.)*
- `catchup=False`: si la laptop estaba apagada, al levantar Airflow corre solo el intervalo más
  reciente. Es correcto porque `extract` baja el histórico completo y no depende de la fecha.
- `max_active_runs=1` por DuckDB.
- Verificado en la documentación de Airflow 3: un cron simple usa por defecto `CronTriggerTimetable`.
  Con `catchup=False`, el siguiente run es el máximo entre el último horario cron ya pasado y el
  siguiente al último run; si el scheduler estuvo apagado el día 5, al arrancar crea ese run
  pendiente y lo ejecuta de inmediato. No hace falta un timetable especial.
- Airflow **no** se configura para arrancar solo (`restart: unless-stopped` no): ocupa ~4 GB de
  RAM. Se levanta cuando se quiera y corre lo pendiente; además habrá un objetivo `make` para
  dispararlo a mano. *(Propuesta de Claude.)*

### Ejecución (enfoque A)
- Imagen propia que extiende la oficial `apache/airflow` (versión 3.x exacta) con un venv del
  proyecto (p. ej. `/opt/metrobus/.venv`) instalado desde `requirements.txt` y el paquete en modo
  `--no-deps`. Airflow y dbt **no** comparten entorno.
- Las tareas llaman a la CLI existente (`python -m metrobus_elt extract|load`) y a `dbt` del venv.
- **Requisito para la ruta de Airflow: solo Docker.** Desde un clon limpio, sin `make setup` en el
  host, el DAG debe funcionar: los paquetes de dbt (`dbt deps`, hoy en `dbt_packages/`, ignorado)
  se resuelven dentro del contenedor, horneados en la imagen o como paso previo a `dbt build`
  (al constructor). El `.venv` del host sigue siendo necesario solo para `make analysis`,
  `make docs` y las pruebas, como hoy. *(Propuesta de Claude.)*
- Dentro del contenedor, `METROBUS_RAW_DIR` y `METROBUS_DUCKDB_PATH` apuntan explícitamente a las
  rutas montadas: con el paquete instalado sin `-e`, `PROJECT_ROOT` apuntaría al venv.
- El repo se monta en el contenedor (DAGs, `data/`, `warehouse/`, `dbt_metrobus/`), de modo que el
  warehouse que produce Airflow es el mismo que leen `make analysis` y `make docs` en el host.

### Compose
- Mínimo: Postgres (metadatos) + servicios de Airflow 3 necesarios para LocalExecutor (api-server,
  scheduler, dag-processor y el arranque/inicialización). Sin Celery ni Redis.
  *(Propuesta de Claude.)*
- Secretos y contraseñas desde `.env` (ya ignorado por git) con un `.env.example` versionado.

### DAG
```
extract ──► ¿cambió la fuente? ──sí──► load ──► dbt build ──► marcar corrida ok ──┐
                     └──no───────────────────────────────────────────────────────┤
                                                                                 ▼
                                                                    dbt source freshness
```
- **Regla de la rama (clave):** "sin cambios" significa que el SHA256 de los CSV en el manifiesto
  es igual al de la **última corrida que terminó bien completa** (load + dbt build), no al de la
  última descarga. Así, si el mes pasado se descargó bien pero falló `load` o `dbt build`, este
  mes se vuelve a intentar en lugar de saltarse. El registro de "última corrida ok" lo escribe
  la tarea final de la rama "sí" (dónde guardarlo queda al constructor: tabla de metadatos en
  DuckDB o archivo junto al manifiesto).
- La lógica de la decisión vive en `src/metrobus_elt/` como función pura (con su prueba en pytest
  sin Airflow); el DAG solo la llama.
- **`dbt source freshness` corre siempre**, también en la rama "no" (regla de disparo que tolere
  la rama saltada). Si la fuente deja de publicarse, no se recarga, `_loaded_at` envejece y la
  frescura avisa a los 35 días y marca error a los 70: ese es el aviso de "fuente abandonada".
- Reintentos *(propuesta de Claude)*: `extract` 1 reintento a los 30 min (el portal puede
  estar caído; ya reintenta 4 veces dentro de la CLI). `load` y `dbt build` sin reintentos:
  sus fallos son deterministas.

### Avisos
- `on_failure_callback` que publica en un webhook de Discord: DAG, tarea, fecha lógica y enlace
  al log.
- **Warn de frescura también a Discord** (decisión del usuario), como aviso amarillo distinto del
  de fallo y sin marcar la tarea como fallida. Motivo: `dbt source freshness` sale con código 0
  en warn, así que sin esto el primer aviso llegaría con el error, ~3 meses después de que la
  fuente deje de publicar (cargas el día 5: ~30 días bien, ~61 warn, ~92 error). Con esto llega a
  las ~2 corridas sin datos nuevos. Se detecta leyendo el resultado de la frescura
  (`target/sources.json`); la lógica de lectura va en `src/metrobus_elt/` con prueba en pytest.
  Umbrales 35/70 sin cambios.
- Idea descartada por ahora: medir frescura por `max(fecha)` avisaría al primer mes, pero el
  retraso de publicación del portal supera 5 días (el 2026-12-06 había datos solo hasta el
  2026-10-31) y daría falsas alarmas. Medir el retraso real antes de considerarla.
- La URL llega por variable de entorno desde `.env`. Si no está, el callback solo registra en el
  log y no falla. Así quien clone el repo corre sin configurar nada.
- La URL es un secreto (cualquiera con ella publica en el canal): nunca en git ni en logs.

### Integración con el repo
- `make` gana objetivos para levantar, detener y ver Airflow (nombres al constructor).
- README: sección de "Decisiones de diseño" sobre la orquestación (por qué Airflow, por qué A,
  la regla de la rama con su caso de fallo), "Cómo correrlo" con Docker y "Próximos pasos"
  actualizado (Cosmos, nube). Actualizar `docs/architecture.md`.

## Lo que queda al constructor

- Versión exacta de Airflow y de la imagen base (3.x, Python 3.12 o 3.13 según lo que publique la
  imagen oficial), verificada en el momento.
- Operador concreto para las tareas Bash y para la rama (`@task.branch` / `@task.short_circuit`).
- Dónde se guarda el registro de "última corrida ok". La comparación de SHA cubre los archivos de
  `config.RAW_TABLES` (los que se cargan), no los diccionarios.
- Regla de disparo de `dbt source freshness` cuando falla una tarea anterior.
- Login de la UI (gestor simple de Airflow 3), con el puerto publicado solo en `127.0.0.1`.
- Cómo validar el DAG en la CI sin volver pesada la CI actual (p. ej. un job aparte que construya
  la imagen y revise errores de importación del DAG, o un job con Airflow instalado).
- Permisos de archivos en Linux (`AIRFLOW_UID`) y finales de línea LF para scripts del contenedor
  (`.gitattributes`).

## Riesgos a comprobar primero

- **Bloqueo de DuckDB a través del montaje de Windows (Docker Desktop):** no está garantizado que
  el contenedor vea el bloqueo si el archivo está abierto en el host (DBeaver, Python). Probar al
  inicio. Si falla, documentarlo ("cierra el warehouse antes de correr el DAG") o mover el
  warehouse a un volumen y ajustar `make analysis`.
- Memoria: Postgres + Airflow + dbt dentro de los 4 GB de Docker Desktop.
