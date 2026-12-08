# ELT de afluencia diaria del Metrobús CDMX

[![CI](https://github.com/charlyrmz/metrobus_ELT_cdmx/actions/workflows/ci.yml/badge.svg)](https://github.com/charlyrmz/metrobus_ELT_cdmx/actions/workflows/ci.yml)

Pipeline **ELT** con **DuckDB** y **dbt**: descarga 21 años de datos abiertos del Metrobús, los carga
crudos a un warehouse local y los transforma ahí mismo con SQL versionado y probado. Corre con un
comando, sin servidores ni Docker; de forma opcional, **Airflow** lo orquesta cada mes en Docker, con
avisos a Discord. Existe para comparar en la práctica un ELT con el ETL de mi
[proyecto anterior](https://github.com/charlyrmz/Proyecto-ETL-CSV-a-BigQuery) y para responder con
datos cómo se recuperó el sistema después de la pandemia.

**Stack:** Python · DuckDB · dbt · Airflow · Docker · pytest · ruff · sqlfluff · GitHub Actions

| | |
|---|---|
| **Datos** | 84 mil filas crudas, 7 líneas, de julio de 2005 a octubre de 2026 |
| **Modelo** | 1 tabla de hechos, 3 dimensiones y 1 agregado mensual |
| **Calidad** | 103 pruebas de datos y 6 unitarias en dbt, 69 de Python |

## Qué dicen los datos

Datos hasta octubre de 2026. Las consultas están en [analysis/sql](analysis/sql) y las gráficas se
regeneran con `make analysis`.

**El sistema ya superó su nivel previo a la pandemia.** Cayó 76 % en mayo de 2020 frente a mayo de
2019. El máximo es octubre de 2024, con 1.52 millones de pasajeros por día.

![Tendencia mensual de pasajeros por día, 2005 a 2026](docs/img/tendencia_mensual.png)

**La recuperación es desigual.** En octubre de 2026 las líneas 2, 3, 4 y 5 igualan o superan su nivel de
2019; las líneas 1, 6 y 7 siguen por debajo.

![Índice de pasajeros por línea, 2019 = 100](docs/img/recuperacion_por_linea.png)

**El domingo viaja la mitad que entre semana.** La Línea 4 es la excepción del sábado: mueve lo mismo
que de lunes a viernes.

![Pasajeros por día de la semana y por línea](docs/img/patron_semanal.png)

| Línea | Pasajeros en 2025 | % del sistema | Cambio contra 2019 |
|---|---:|---:|---:|
| 1 | 151,446,701 | 29.7 % | −3.7 % |
| 5 | 86,312,142 | 16.9 % | +177.8 % |
| 2 | 70,024,988 | 13.7 % | +12.8 % |
| 6 | 62,471,033 | 12.3 % | −9.8 % |
| 3 | 61,388,894 | 12.0 % | +5.0 % |
| 7 | 45,434,533 | 8.9 % | +6.1 % |
| 4 | 32,777,644 | 6.4 % | +40.1 % |

El salto de la Línea 5 empieza en septiembre de 2020; es probable que se deba a su ampliación, aunque
la fuente no lo dice.

## Arquitectura

```mermaid
flowchart LR
    ckan["Portal de datos<br/>API CKAN"] -->|Extract| archivos["data/raw<br/>CSV"]
    archivos -->|Load| raw["raw<br/>todo como texto"]
    subgraph D["DuckDB"]
        raw -->|Transform| staging["staging<br/>limpieza"]
        staging --> intermediate["intermediate<br/>reglas"]
        intermediate --> marts["marts<br/>modelo estrella"]
    end
    marts --> analisis["análisis"]
```

Extract y Load están en Python; Transform, en dbt. Qué hace cada capa y cómo se materializa está en
[docs/architecture.md](docs/architecture.md). Linaje generado por dbt:

![Linaje de los modelos dbt](docs/img/linaje_dbt.png)

El DAG `metrobus_mensual` de Airflow encadena las mismas etapas, el día 5 de cada mes:

```mermaid
flowchart LR
    extraer --> verificar["verificar_cambio"]
    verificar -->|sí cambió| cargar --> transformar["transformar<br/>dbt build"] --> marcar["marcar_corrida_ok"]
    verificar -.->|no cambió: skipped| frescura
    marcar --> frescura["frescura<br/>dbt source freshness"]
    frescura --> avisar["avisar_frescura<br/>Discord"]
```

```text
metrobus_ELT_cdmx/
├── src/metrobus_elt/
│   ├── cli.py                  # Línea de comandos: extract, load, all, cambio, marcar-ok, frescura
│   ├── config.py               # Rutas, URLs y parámetros; las rutas se cambian con variables de entorno
│   ├── extract.py              # E: descarga los CSV a data/raw/ y registra URL, tamaño y SHA-256
│   ├── load.py                 # L: copia los CSV al esquema raw de DuckDB, todo como texto
│   ├── estado.py               # ¿Cambió la fuente desde la última corrida completa? (SHA-256)
│   └── frescura.py             # Lee las fuentes en warn del resultado de dbt source freshness
├── dags/
│   ├── metrobus_mensual.py     # DAG mensual de Airflow: tareas Bash que llaman a la CLI y a dbt
│   └── avisos.py               # Avisos a Discord por fallo (rojo) y por frescura (amarillo)
├── airflow/
│   ├── Dockerfile              # Imagen de Airflow 3.4 con un venv aparte para el pipeline
│   └── validar_dags.py         # La CI lo usa para fallar si el DAG no importa
├── docker-compose.yaml         # Postgres y Airflow con LocalExecutor, solo en 127.0.0.1
├── .env.example                # Contraseñas locales y webhook de Discord (se copia a .env)
├── dbt_metrobus/
│   ├── models/staging/         # Un modelo por fuente: tipos, nombre canónico y banderas de calidad
│   ├── models/intermediate/    # Serie unificada (qué fuente manda) y comparación con la mediana
│   ├── models/marts/           # Hechos diarios, dimensiones y agregado mensual
│   ├── macros/limpieza.sql     # numero_de_linea y a_decimal: limpieza reutilizable
│   ├── seeds/                  # Catálogo de medios de acceso y días excluidos con su motivo
│   ├── tests/                  # Pruebas singulares de negocio (cortes, huecos, totales)
│   └── profiles.yml            # Conexión a DuckDB, versionada porque no lleva secretos
├── analysis/
│   ├── sql/                    # Las cuatro consultas del análisis
│   ├── analizar.py             # Ejecuta las consultas y dibuja las gráficas de docs/img/
│   └── perfilar_raw.py         # Reproduce las cifras de docs/data_profile.md
├── scripts/generar_diccionario.py  # Genera docs/data_dictionary.md desde los artefactos de dbt
├── tests/
│   ├── test_extract.py         # Extract con respuestas simuladas, sin red
│   ├── test_load.py            # Load sobre la muestra
│   ├── test_estado.py          # Rama del DAG: cuándo se salta la carga
│   ├── test_frescura.py        # Lectura de sources.json de dbt
│   ├── test_avisos.py          # Avisos a Discord con requests simulado
│   └── crear_fixtures.py       # Regenera la muestra copiando filas reales de data/raw
├── data/fixtures/              # Muestra real de la fuente para pruebas y CI
├── docs/                       # Arquitectura, perfil de datos, diccionario e imágenes
├── .github/workflows/ci.yml    # Integración continua
├── requirements.txt            # Dependencias con versión exacta
└── Makefile                    # setup, extract, load, transform, test, lint, docs, analysis, all, airflow-*
```

## Fuente de datos

[Afluencia diaria de Metrobús CDMX](https://datos.cdmx.gob.mx/dataset/afluencia-diaria-de-metrobus-cdmx),
Secretaría de Movilidad (SEMOVI), Portal de Datos Abiertos de la Ciudad de México. Se descarga con la
API CKAN del portal: dos CSV de datos en UTF-8, separados por comas, con el histórico completo en
cada publicación. Extract también guarda sus dos diccionarios, pero no se cargan al warehouse.

| | Simple | Desglosada |
|---|---|---|
| Filas | 54,376 | 29,820 |
| Rango | 2005-07-26 a 2026-10-31 | 2021-01-01 a 2026-10-31 |
| Grano | fecha × línea (7 filas por día) | fecha × línea × tipo de pago (14 por día) |

| Columna | Archivo | Formato en la fuente | Significado |
|---|---|---|---|
| `fecha` | ambos | `AAAA-MM-DD` | Día de operación |
| `anio` | ambos | entero | Año (el diccionario del portal lo llama `ano`) |
| `mes` | ambos | texto, `Enero`… | Mes en español |
| `linea` | ambos | texto: `Línea 1`, `linea 1` o `Linea 1` | Línea de Metrobús, 1 a 7 |
| `tipo_pago` | Desglosada | `Prepago` o `Gratuidad` | Medio de acceso |
| `afluencia` | ambos | entero o decimal; `NaN` solo en Simple | Pasajeros del día |

El orden de las columnas difiere: Simple trae `fecha, anio, mes, …` y Desglosada, `fecha, mes, anio, …`.
No afecta, porque Load toma los nombres del encabezado de cada archivo.

Los diccionarios del portal no describen bien los archivos: mencionan columnas que no existen
(`afluencia_total`, `estacion`) y un formato ancho que en realidad es largo. El
[perfil de datos](docs/data_profile.md) documenta cada diferencia y el
[diccionario de datos](docs/data_dictionary.md) describe las tablas que produce el pipeline.

**Licencia de los datos:** CC-BY-4.0-ESP. Este proyecto los limpia y agrega; los resultados no son
oficiales. `data/fixtures` contiene una muestra de esos datos. El código es [MIT](LICENSE).

## Decisiones de diseño

Las razones completas están en [docs/architecture.md](docs/architecture.md) y los hallazgos que las
motivaron, en [docs/data_profile.md](docs/data_profile.md).

### ELT en lugar de ETL

En un **ETL** los datos se limpian antes de llegar a la base. En un **ELT** se cargan crudos y se
transforman dentro del warehouse. Hice uno de cada uno para comparar:

| | [Citi Bike a BigQuery](https://github.com/charlyrmz/Proyecto-ETL-CSV-a-BigQuery) (ETL) | Este proyecto (ELT) |
|---|---|---|
| Dónde se transforma | En Python con pandas, antes de cargar | En SQL con dbt, dentro de DuckDB |
| Qué llega al warehouse | Solo los datos limpios | Los datos crudos y cada capa intermedia |
| Cambiar una regla | Volver a procesar los CSV y recargar | `make transform`, sin descargar ni cargar |
| Filas inválidas | Se eliminan antes de cargar | Se marcan y siguen disponibles en `raw` |
| Dónde se prueba | En las funciones de Python | En los datos ya cargados, en cada corrida |
| Documentación y linaje | Escritos a mano | Los genera dbt |
| Para ejecutarlo | Cuenta de Google Cloud | Python y `make` |

**Cuándo conviene cada uno.** ELT, si el warehouse puede con la transformación y las reglas cambian
seguido. ETL, si hay datos que no deben guardarse crudos (por ejemplo, personales) o si la limpieza no
se expresa bien en SQL.

### Todo entra como texto

La fuente mezcla enteros, decimales y la palabra `NaN`. La inferencia de DuckDB, que usa una muestra,
propone `BIGINT` para la afluencia de Desglosada aunque más abajo hay 57 valores con decimales; una
carga con tipos fallaría o perdería filas sin avisar. Por eso la carga declara todas las columnas como
`VARCHAR` y los tipos se asignan en staging, donde se pueden corregir sin volver a descargar.

La carga también apaga la autodetección (`auto_detect = false`): con ella activa, DuckDB puede saltarse
filas de un CSV mal formado sin avisar. Con las columnas declaradas, un archivo roto hace fallar la
carga en lugar de llegar incompleto.

### Dos fuentes, una serie: corte el 2021-01-01

La base Simple cubre desde 2005 y la Desglosada, desde 2021. El portal anuncia el cambio en 2022, pero
los archivos se traslapan desde 2021 con totales idénticos:

| Año | Pares fecha × línea | Sin pareja | Distintos |
|---|---:|---:|---:|
| 2021 | 2,555 | 0 | 0 |
| 2022 | 2,555 | 0 | 0 |
| 2023 | 2,555 | 0 | 0 |
| 2024 | 2,562 | 0 | 0 |
| 2025 | 2,555 | 0 | 0 |
| 2026 | 2,128 | 0 | 0 |

Cortar en 2021 conserva un año más de desglose. No se rellena una fuente con la otra: si a Desglosada
le faltara un día, usar Simple ocultaría el problema. Una prueba (`assert_simple_y_desglosada_coinciden`)
avisa si dejan de coincidir.

### Grano fecha × línea × medio de acceso

Es el detalle más fino disponible. Antes de 2021 no hay desglose y se usa el medio `NO DESGLOSADO`, así
la suma nunca cuenta dos veces a nadie.

| medio_acceso_id | medio_acceso | es_desglosado |
|---:|---|---|
| 1 | PREPAGO | true |
| 2 | GRATUIDAD | true |
| 3 | NO DESGLOSADO | false |

### `NaN` no es cero

Los 17,227 `NaN` de Simple (31.7 % de las filas) son un bloque continuo antes del primer dato de cada
línea: la línea aún no operaba. Contarlos como cero bajaría los promedios, así que se marcan en staging
(`es_previa_operacion`) y no llegan a los hechos.

Hay además una trampa: en DuckDB, `cast('NaN' as double)` no da NULL, sino el número especial NaN, que
convierte en NaN cualquier `sum` o `max` sin dar error. La limpieza convierte a `decimal`, donde `NaN`
no es un número válido:

```sql
{% macro a_decimal(columna) -%}
    try_cast(trim({{ columna }}) as decimal(18, 6))
{%- endmacro %}
```

### Siete líneas, 21 nombres

| Forma | Periodo |
|---|---|
| `Línea N` | 2005-07-26 a 2026-06-30, salvo 2023 |
| `linea N` | todo 2023 |
| `Linea N` | desde 2026-07-01 |

Pasar todo a mayúsculas no basta, porque el acento las sigue separando. La llave `linea_id` se extrae
del número y el nombre canónico es `LÍNEA N` (macro `numero_de_linea`, aplicada a la columna `linea`):

```sql
try_cast(
    regexp_extract(strip_accents(lower(trim(linea))), '^linea +([0-9]+)$', 1) as integer
)
```

### Los atípicos se marcan, no se borran

Un día se compara contra la mediana móvil de 9 semanas de la misma línea y día de la semana. La tabla
de hechos conserva lo que publicó la fuente, con la bandera `es_atipico`. El agregado mensual excluye
un solo día, con su motivo escrito en un seed:

| fecha | linea_id | motivo |
|---|---:|---|
| 2005-07-26 | 1 | Primer dato de la serie: unas 12.5 veces lo normal. Parece un acumulado desde la apertura. |

Los 57 valores con decimales (Línea 4, siempre `Prepago`) se redondean de forma explícita y se marcan
con `es_estimado`, porque un cast a entero redondea sin avisar.

### Recarga completa

La fuente publica todo el histórico en cada archivo y puede corregir fechas pasadas. Reemplazar todo
garantiza que no queden valores viejos y da el mismo resultado aunque se ejecute varias veces; además,
la carga tarda menos de un segundo. `data/raw` conserva las descargas con fecha por si hace falta
consultar una versión anterior.

### Orquestación con Airflow

**Por qué Airflow.** Para tres pasos al mes, un cron de GitHub Actions bastaría. Elegí Airflow para
aprenderlo y mostrarlo, porque es el orquestador que más piden las ofertas de ingeniería de datos. Que
los datos se actualicen solos es un beneficio, no el motivo.

**Un venv aparte dentro de la imagen.** Airflow y dbt fijan versiones distintas de las mismas
bibliotecas, así que no comparten entorno: la imagen extiende `apache/airflow:3.4.0-python3.13` con un
venv en `/opt/metrobus-venv`, y las tareas son Bash que llaman a la CLI de siempre. Así el DAG reusa los
códigos de salida que ya existen y queda corto. Las alternativas:

| Enfoque | A favor | En contra | Decisión |
|---|---|---|---|
| venv aparte + tareas Bash | Reusa la CLI; aísla dependencias | `dbt build` es una sola caja en el grafo | Elegido |
| Cosmos (cada modelo de dbt, una tarea) | Linaje y reintento por modelo en Airflow | ~119 tareas para un proceso de segundos | Mejora futura |
| `DockerOperator` (un contenedor por tarea) | Aislamiento total | Requiere montar `docker.sock`, que equivale a ser root en el Docker del host | Descartado |

**Saltar la carga si la fuente no cambió, sin ocultar fallos.** `verificar_cambio` compara el SHA-256 de
los CSV contra el de la **última corrida que terminó completa** (`data/raw/ultima_corrida_ok.json`), no
contra la última descarga. Ese registro lo escribe `marcar_corrida_ok`, la última tarea de la rama. Si un
mes se descarga un archivo nuevo pero falla `dbt build`, el registro no se actualiza y el mes siguiente
se vuelve a cargar en lugar de saltarse. Lo cubre `test_cambio_si_fallo_la_corrida_anterior`.
Para forzar una recarga completa, borra ese registro.

Para saltar, la CLI sale con el código 99: es el valor por defecto de `skip_on_exit_code` en
`BashOperator`, que marca la tarea como *skipped*, y el salto se propaga a las siguientes.

| Corrida | `verificar_cambio` | `cargar` → `marcar_corrida_ok` | `frescura` |
|---|---|---|---|
| Hay datos nuevos | éxito | se ejecutan | se ejecuta |
| Sin cambios | *skipped* (código 99) | *skipped* | se ejecuta (`none_failed`) |
| Falló algo de la rama | — | la tarea falla, aviso rojo | no corre |

**La frescura corre siempre y su warn llega a Discord.** Si el portal deja de publicar, no hay cambios,
la carga se salta y `_loaded_at` envejece. `dbt source freshness` avisa a los 35 días y falla a los 70,
pero sale con código 0 en warn. Con cargas el día 5, el primer aviso por fallo llegaría tres meses
después:

| Corrida sin datos nuevos | Antigüedad de la carga | Resultado |
|---|---:|---|
| 1.ª | ~30 días | pass |
| 2.ª | ~61 días | warn → aviso amarillo en Discord |
| 3.ª | ~92 días | error → la tarea falla, aviso rojo |

Por eso `frescura` lee `target/sources.json` y `avisar_frescura` manda el warn como aviso amarillo, sin
marcar la tarea como fallida. Sin URL de webhook, los avisos solo quedan en el log: quien clone el repo
no necesita configurar nada.

## Cómo ejecutarlo

### Instalación

Requisitos: Git, Python 3.12 o 3.13 y `make` (en Windows: `winget install ezwinports.make`).

```bash
git clone https://github.com/charlyrmz/metrobus_ELT_cdmx.git
cd metrobus_ELT_cdmx
```

No hace falta configurar credenciales: el portal es público y DuckDB es un archivo local.

### Ejecución

```bash
make all
```

`make all` crea el entorno virtual, instala, descarga, carga, transforma y prueba. El resultado queda en
`warehouse/metrobus.duckdb`. En Linux y macOS el Makefile usa `python3` por defecto, y en Windows,
`py -3.13`; para otro intérprete: `make all PYTHON=python3.12`. Como `all` incluye `setup`, el
intérprete se indica en `make all` y no en un `make setup` previo.

| Comando | Qué hace |
|---|---|
| `make setup` | Entorno virtual y dependencias |
| `make extract` / `load` / `transform` | Cada etapa por separado |
| `make test` | Pruebas de Python, sin red |
| `make lint` | Estilo de Python y SQL |
| `make docs` | Sitio de dbt y [diccionario de datos](docs/data_dictionary.md) |
| `make analysis` | Regenera las gráficas |

### Sin conexión, con la muestra

`data/fixtures` trae unas 250 filas reales, elegidas por contener los casos raros del perfil de datos.
Dos variables de entorno apuntan el pipeline a ella. La muestra tiene días sueltos, así que se
desactiva la prueba que exige una serie sin huecos:

En bash (Linux, macOS o Git Bash):

```bash
export METROBUS_RAW_DIR="$PWD/data/fixtures"
export METROBUS_DUCKDB_PATH="$PWD/warehouse/muestra.duckdb"
make load
make transform DBT_ARGS="--vars '{exigir_serie_continua: false}'"
```

En PowerShell, si no hay un `sh` en el PATH, `make` ejecuta las recetas con `cmd.exe`, que no agrupa
con comillas simples. Por eso ahí `DBT_ARGS` va como variable de entorno y con comillas dobles:

```powershell
$env:METROBUS_RAW_DIR = "$PWD/data/fixtures"
$env:METROBUS_DUCKDB_PATH = "$PWD/warehouse/muestra.duckdb"
$env:DBT_ARGS = '--vars "{exigir_serie_continua: false}"'
make load
make transform
```

### Con Airflow (solo Docker)

Requisitos: Docker con Compose y al menos 4 GB de RAM para Docker. No hace falta `make setup`: el venv
del pipeline y los paquetes de dbt se instalan dentro del contenedor.

```bash
cp .env.example .env        # opcional: cambia contraseñas y agrega el webhook de Discord
sed -i "s/^AIRFLOW_UID=.*/AIRFLOW_UID=$(id -u)/" .env   # solo en Linux
make airflow-up             # construye la imagen y levanta Postgres y Airflow
```

**Linux:** sin `AIRFLOW_UID`, el contenedor corre con el uid 50000 y no puede escribir en `data/raw`,
`warehouse` ni `dbt_metrobus/target`, y `airflow/logs` queda con un dueño ajeno. Solo lo probé en
Windows 11 con Docker Desktop; en Linux no está probado.

La UI queda en <http://127.0.0.1:8080> (usuario y contraseña de `.env`; por defecto `admin` / `admin`).
El DAG nace activo: al levantar Airflow corre la corrida mensual pendiente, si la hay.

| Comando | Equivalente sin `make` | Qué hace |
|---|---|---|
| `make airflow-up` | `docker compose up --build --detach --wait` | Construye la imagen y levanta los servicios (espera a que estén sanos) |
| `make airflow-run` | `docker compose exec airflow-scheduler airflow dags trigger metrobus_mensual` | Dispara `metrobus_mensual` a mano |
| `make airflow-logs` | `docker compose logs --follow airflow-scheduler` | Sigue el log del scheduler, donde corren las tareas |
| `make airflow-down` | `docker compose down` | Detiene todo; la base de metadatos se conserva en un volumen |

Para los avisos, pon la URL de un webhook de Discord en `METROBUS_DISCORD_WEBHOOK_URL` dentro de `.env`.
La URL es un secreto: quien la tenga puede publicar en el canal, por eso no se versiona ni se escribe en
los logs.

Cosas a tener en cuenta:

- **El paquete va copiado en la imagen, no montado.** Si cambias `src/` o `requirements.txt`, también
  después de un `git pull` que los modifique, vuelve a correr `make airflow-up`, que reconstruye la
  imagen. Los DAGs y el proyecto dbt sí se leen del repo montado.
- **Las contraseñas se guardan en volúmenes.** Cambiar `POSTGRES_PASSWORD` o `AIRFLOW_CONTRASENA`
  después del primer `up` no surte efecto, porque ya quedaron en el volumen. Hay que correr
  `docker compose down -v` (borra la base de metadatos y el historial de corridas) y volver a levantar.
- **Los valores de `.env.example` son públicos.** `admin` / `admin` y las claves `cambia_...` sirven
  solo porque los puertos se publican en 127.0.0.1; cámbialos si expones Airflow.
- **Para forzar una recarga completa, borra `data/raw/ultima_corrida_ok.json`.** Ese registro no está
  ligado al warehouse: si borras `warehouse/metrobus.duckdb` y la fuente no cambió, la corrida se
  saltaría la carga.
- **DuckDB admite un solo proceso a la vez.** Cierra DBeaver o cualquier sesión de Python sobre
  `warehouse/metrobus.duckdb` antes de correr el DAG. Lo probé en Windows con Docker Desktop: con el
  archivo abierto en el host, aunque sea en solo lectura, `cargar` falla con
  `No pude abrir … ¿Está abierta en otro programa?` y llega el aviso rojo a Discord; el archivo no se
  daña. Al revés, si el DAG lo tiene abierto, el host recibe un error de E/S. En Linux no lo he probado.

### Pruebas

`make test` corre pytest (Extract con respuestas simuladas, Load sobre la muestra, la rama del DAG,
la lectura de la frescura y los avisos, sin Airflow ni red) y `make transform`
corre las pruebas de dbt junto con los modelos. Qué vigila cada prueba está en la tabla de calidad de
[docs/architecture.md](docs/architecture.md#calidad).

## Integración continua

[GitHub Actions](.github/workflows/ci.yml) corre en cada push a `main`, en cada pull request y a mano
desde la pestaña Actions (`workflow_dispatch`), con
Python 3.12 y 3.13 en Ubuntu:

1. `make setup`
2. `make lint`: ruff y sqlfluff
3. `make test`: pytest
4. `make load` y `make transform` sobre `data/fixtures`
5. `make docs` y `git diff --exit-code docs/data_dictionary.md`: falla si el diccionario no se
   regeneró después de cambiar un modelo

Un segundo job, `airflow`, independiente del anterior, construye la imagen de `airflow/Dockerfile` y
corre `airflow/validar_dags.py` dentro de ella: falla si el DAG tiene errores de importación. No levanta
Airflow ni usa secretos, y el job principal sigue sin necesitar Docker.

La CI usa la muestra y no el portal, para que una caída o un cambio en la fuente no la rompa. El
workflow solo tiene permiso de lectura sobre el repositorio, y las acciones que usa están fijadas
por SHA y no por etiqueta, que se puede mover a otro código. [Dependabot](.github/dependabot.yml) revisa
cada mes si hay versiones nuevas y abre un PR con los SHA actualizados. Ese PR sirve de aviso: el
cambio se reaplica en un commit propio y el PR se cierra, para que el historial quede a mi nombre.

## Próximos pasos

### Limitaciones actuales

- **Las dos fuentes no son independientes.** Es probable que Simple se genere a partir de Desglosada. Que
  coincidan demuestra consistencia, no que los datos sean correctos.
- **El desglose es irregular.** La gratuidad salta o cae sin explicación en algunos meses, sobre todo en
  las líneas 2 y 7.
- **57 valores son estimados.** La fuente los publica con decimales; se redondean y se marcan.
- **Las causas de los atípicos son hipótesis.** La fuente no las explica. La marca depende de un umbral
  y puede señalar días correctos.
- **El calendario solo incluye descansos obligatorios.** Semana Santa y jornadas electorales cuentan como
  días normales.
- **Los textos de este README son fijos.** Describen los datos hasta octubre de 2026 y no cambian con
  `make analysis`.
- **No hay datos por estación ni por hora.** La fuente no los publica en este conjunto.

### Mejoras

- **Cosmos** para ver cada modelo y prueba de dbt como tarea de Airflow, con reintento por modelo.
- **Airflow en la nube** (Cloud Composer, MWAA o una VM) y la versión con BigQuery, para que la corrida no
  dependa de tener la laptop encendida.
- **Frescura por `max(fecha)`** en lugar de por la hora de carga: avisaría al primer mes sin datos, pero
  antes hay que medir el retraso de publicación del portal (el 2026-12-06 solo había datos hasta el
  2026-10-31), o daría falsas alarmas.
- **Carga incremental** con ventana de reproceso, por las correcciones retroactivas, o *snapshots* para
  conservar qué decía cada versión de la fuente.

## Cómo se construyó

Desarrollé este proyecto en *pair programming* con [Claude Code](https://claude.com/claude-code)
(Anthropic). Yo definí el alcance, la fuente de datos, la arquitectura ELT, las fases y los criterios de
aceptación; aprobé las reglas de negocio y validé cada fase antes de pasar a la siguiente. Claude Code
escribió código, pruebas y documentación a partir de esa especificación, y explicó el porqué de cada
decisión.

La regla principal fue inspeccionar los datos antes de modelar y no confiar en lo que dice la
documentación. Varias de las decisiones más importantes salieron de ahí (la evidencia está en
[Fuente de datos](#fuente-de-datos) y [Decisiones de diseño](#decisiones-de-diseño)):

- **El corte entre fuentes:** el portal anuncia el cambio a la base Desglosada en 2022, pero los archivos
  se traslapan desde 2021 con totales idénticos.
- **Una columna que no existe:** las notas del portal dicen que el total está en `afluencia_total`. El
  archivo no la trae: hay una fila por medio de acceso y el total se obtiene sumando.
- **El `NaN` que contamina sumas:** una sola fila con `NaN` convertida a `double` vuelve `NaN` la suma de
  toda la columna, sin ningún error.
- **Filas que desaparecen:** con la autodetección activa, DuckDB puede saltarse filas de un CSV mal
  formado sin avisar. La carga declara las columnas para que ese archivo falle.
- **Siete líneas, 21 nombres:** la misma línea aparece escrita de tres formas.
- **Un día que vale por doce:** el primer registro de la serie es unas 12.5 veces lo normal. Se conserva
  en los hechos, pero se excluye del agregado mensual con su motivo escrito.

Cada una de estas decisiones está documentada en el repositorio y cubierta por pruebas.

### La fase de Airflow

La orquestación se agregó después, como una fase aparte con su propio ciclo: primero un documento de
diseño que aprobé ([docs/diseno/orquestacion_airflow.md](docs/diseno/orquestacion_airflow.md)), luego
un plan por tareas y, al final, una revisión independiente del cambio completo antes de integrarlo por
pull request. Los dos primeros riesgos se resolvieron en el diseño; los demás los encontraron esa
revisión y las corridas reales del DAG, no las pruebas unitarias:

- **Una rama que podía ocultar un fallo:** comparar contra la última descarga habría saltado para
  siempre una carga fallida. La rama compara contra la última corrida completa
  (`test_cambio_si_fallo_la_corrida_anterior`).
- **Un warn que nadie vería:** `dbt source freshness` sale con código 0 en warn, así que el primer aviso
  por fallo habría llegado unos tres meses después de que el portal dejara de publicar. La tarea
  `frescura` lee el warn y lo manda a Discord como aviso amarillo.
- **El aviso que no salía en las corridas manuales:** Airflow 3 omite `logical_date` del contexto cuando
  la corrida se lanza a mano, y el callback de fallo se caía justo cuando debía avisar. Ahora usa
  `run_after` y lo dice en el mensaje (`test_avisar_fallo_sin_clave_usa_run_after`).
- **El token del webhook en los logs:** en nivel DEBUG, `urllib3` registra la ruta de cada petición, y en
  Discord esa ruta contiene el token. El logger de `urllib3` se fija en WARNING
  (`test_urllib3_no_registra_en_debug`).
- **Una salida que se podía contaminar:** `BashOperator` solo pasa a XCom la última línea, con stdout y
  stderr mezclados. La lista de fuentes en warn se escribe a un archivo y la tarea termina con `cat`.
- **Una tarea colgada, en silencio:** con `max_active_runs=1`, una tarea sin tope bloquearía el DAG sin
  avisar. Cada tarea tiene `execution_timeout` de 30 minutos y, al vencer, falla con aviso rojo.
- **DuckDB bloqueado entre el host y el contenedor:** con la base abierta en el host, `cargar` falla con
  un mensaje claro, llega el aviso rojo y el archivo no se daña. Lo comprobé a mano en Windows, con los
  avisos rojo y amarillo recibidos en Discord.

Las cuatro primeras están cubiertas por pruebas de pytest. La salida de `frescura` y el bloqueo de
DuckDB se verificaron corriendo el DAG en Docker; el `execution_timeout` no se ha disparado en una
corrida real. La CI valida que el DAG importe sin errores.
