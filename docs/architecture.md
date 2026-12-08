# Arquitectura

```mermaid
flowchart LR
    ckan["Portal de Datos Abiertos<br/>API CKAN, CSV"]

    subgraph E["Extract · Python"]
        archivos["data/raw<br/>CSV con fecha + manifest.json"]
    end

    subgraph W["DuckDB"]
        subgraph L["Load · Python"]
            raw["raw<br/>todo como texto"]
        end
        subgraph T["Transform · dbt"]
            staging["staging<br/>tipos y limpieza"]
            intermediate["intermediate<br/>serie unificada"]
            marts["marts<br/>modelo estrella"]
            seeds["seeds<br/>catálogos"]
        end
    end

    analisis["análisis<br/>SQL + gráficas"]

    ckan -->|requests| archivos
    archivos -->|"copia sin transformar"| raw
    raw --> staging --> intermediate --> marts
    seeds --> marts
    marts --> analisis
```

Los datos se cargan **antes** de transformarse y la transformación ocurre dentro del warehouse: eso
es lo que lo hace ELT. En un ETL, la limpieza habría ocurrido en Python y a la base solo llegaría el
resultado.

## Qué hace cada capa

| Capa | Responsabilidad | Materialización |
|---|---|---|
| `data/raw` | Copia exacta de cada CSV. El manifiesto registra URL, fecha, tamaño y SHA-256 | archivos |
| `raw` | Las mismas filas y columnas, como texto, más `_loaded_at` y `_source_file` | tablas |
| `staging` | Un modelo por fuente: tipos, nombres canónicos y banderas de calidad | vistas |
| `intermediate` | Reglas de negocio: qué fuente manda en cada periodo y comparación con la mediana | vistas |
| `marts` | Modelo estrella (hechos y dimensiones) y agregado mensual | tablas |
| `seeds` | Catálogos en CSV versionados: medios de acceso y exclusiones | tablas |

Cada columna está descrita en el [diccionario de datos](data_dictionary.md). El linaje entre modelos,
generado por dbt:

![Linaje de los modelos dbt](img/linaje_dbt.png)

## Orquestación

Airflow es una capa opcional encima de la CLI: no cambia cómo se transforma nada, solo cuándo corre.
Todo vive en contenedores (`docker-compose.yaml`) y el repo se monta en `/opt/proyecto`, así que el
warehouse que produce Airflow es el mismo que leen `make analysis` y `make docs` en el host.

```mermaid
flowchart LR
    subgraph C["Docker Compose · solo 127.0.0.1"]
        pg[("Postgres<br/>metadatos")]
        api["api-server<br/>UI :8080"]
        sch["scheduler<br/>LocalExecutor"]
        dp["dag-processor"]
        venv["venv del pipeline<br/>CLI + dbt"]
        sch -->|ejecuta tareas Bash| venv
        api --- pg
        sch --- pg
        dp --- pg
    end
    repo["repo montado<br/>dags · data · warehouse · dbt_metrobus"]
    venv --> repo
    dp -->|lee| repo
    sch -->|avisos| discord["Discord<br/>webhook opcional"]
```

| Pieza | Responsabilidad |
|---|---|
| `airflow/Dockerfile` | Airflow 3.4 en su entorno; el pipeline en un venv aparte, para que no choquen las dependencias |
| `docker-compose.yaml` | Postgres, `airflow-init` (migración y usuario), api-server, scheduler y dag-processor. Sin Celery ni Redis: las tareas corren dentro del scheduler |
| `dags/metrobus_mensual.py` | `extraer → verificar_cambio → cargar → transformar → marcar_corrida_ok`, y siempre `frescura → avisar_frescura`. Día 5 a las 06:00, hora de la Ciudad de México; una corrida a la vez |
| `src/metrobus_elt/estado.py` | Decide la rama: ¿cambió el SHA-256 desde la última corrida completa? |
| `src/metrobus_elt/frescura.py` | Extrae las fuentes en warn de `target/sources.json` |
| `dags/avisos.py` | Mensajes a Discord; nunca hace fallar una tarea ni escribe la URL en el log |

`max_active_runs=1` no es opcional: DuckDB admite un solo escritor. Por la misma razón, el warehouse
debe estar cerrado en el host mientras corre el DAG; si no, la tarea falla con un error claro (probado
en Windows, detallado en el README).

## Decisiones

**DuckDB en lugar de un servidor.** Son unas 84 mil filas y un archivo local basta: quien clone el
repositorio no instala nada más. El costo es que solo un proceso puede escribir a la vez.

**Cargar todo como texto.** La fuente mezcla enteros, decimales y la palabra `NaN`. Si la carga
impusiera tipos, fallaría o perdería filas sin avisar. Con texto, la conversión queda en SQL
versionado y se puede corregir sin volver a descargar.

**Recarga completa en lugar de incremental.** El portal publica el histórico entero en cada archivo y
puede corregir fechas pasadas. Reemplazar todo garantiza que no queden valores viejos y deja el mismo
resultado aunque se ejecute varias veces; además tarda menos de un segundo. Lo incremental convendría
con más volumen, si la fuente entregara solo los cambios o si hubiera que guardar las versiones
anteriores. Para ese último caso, `data/raw` conserva las descargas con fecha.

**Corte entre fuentes el 2021-01-01.** Antes manda Simple y desde esa fecha, Desglosada. El portal
habla de 2022, pero los archivos se traslapan desde 2021 con totales idénticos
([perfil de datos](data_profile.md)). Una prueba avisa si dejan de coincidir.

**No rellenar una fuente con la otra.** Si a Desglosada le faltara un día, usar Simple ocultaría el
problema. Es preferible una prueba que avise.

**Grano: fecha × línea × medio de acceso.** Es el detalle más fino disponible. Antes de 2021 no hay
desglose y se usa `NO DESGLOSADO`, así la suma nunca cuenta dos veces a nadie.

**`NaN` no es cero.** Significa que la línea aún no operaba. Convertirlo en cero bajaría los promedios,
así que esas filas se marcan en staging y no llegan a los hechos.

**Los atípicos se marcan, no se borran.** La tabla de hechos conserva lo que publicó la fuente. El
agregado mensual excluye un solo día, listado con su motivo en un seed.

**Vistas en staging e intermediate, tablas en marts.** Las vistas no ocupan espacio y siempre están al
día. Las tablas responden rápido a quien consulta.

## Calidad

| Qué vigila | Cómo |
|---|---|
| Descarga incompleta o archivo alterado | Content-Length al descargar y SHA-256 antes de cargar |
| La fuente quita o renombra columnas | Staging las nombra una por una, así que `dbt build` falla |
| Llaves, nulos, rangos e integridad referencial | Pruebas genéricas de dbt y dbt_utils |
| Reglas de negocio | Pruebas unitarias de dbt con datos de ejemplo |
| Huecos, divergencia entre fuentes, totales que no cuadran | Pruebas singulares en `dbt_metrobus/tests` |
| Carga vieja | `dbt source freshness`: avisa a los 35 días y falla a los 70; con Airflow, el warn llega a Discord |
| Una tarea del DAG falla | `on_failure_callback`: aviso rojo a Discord con DAG, tarea, fecha y enlace al log |
| El DAG no importa | Job `airflow` de la CI: construye la imagen y carga el DAG |
| Código Python | pytest (sin red) y ruff |
| Estilo de SQL | sqlfluff |

Algunas pruebas **advierten** en lugar de fallar cuando el problema es pequeño y puede venir de la
fuente, como un día faltante en una línea. Si crece, se convierten en error.

La frescura mide hace cuánto se ejecutó la carga, no qué tan recientes son los datos del portal.
