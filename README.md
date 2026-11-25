# ELT de afluencia diaria del Metrobús CDMX

[![CI](https://github.com/charlyrmz/metrobus_ELT_cdmx/actions/workflows/ci.yml/badge.svg)](https://github.com/charlyrmz/metrobus_ELT_cdmx/actions/workflows/ci.yml)

Pipeline **ELT** con **DuckDB** y **dbt**: descarga 21 años de datos abiertos del Metrobús, los carga
crudos a un warehouse local y los transforma ahí mismo con SQL versionado y probado. Corre con un
comando, sin servidores ni Docker.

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

| | |
|---|---|
| **Datos** | 84 mil filas crudas, 7 líneas, de julio de 2005 a octubre de 2026 |
| **Modelo** | 1 tabla de hechos, 3 dimensiones y 1 agregado mensual |
| **Calidad** | 103 pruebas de datos y 6 unitarias en dbt, 44 de Python |
| **Herramientas** | Python, DuckDB, dbt, pytest, ruff, sqlfluff, GitHub Actions |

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

## Cómo ejecutarlo

Requisitos: Git, Python 3.12 o 3.13 y `make` (en Windows: `winget install ezwinports.make`).

```bash
git clone https://github.com/charlyrmz/metrobus_ELT_cdmx.git
cd metrobus_ELT_cdmx
make all
```

`make all` crea el entorno virtual, instala, descarga, carga, transforma y prueba. El resultado queda en
`warehouse/metrobus.duckdb`. En Linux y macOS usa `python3`; para otro intérprete:
`make all PYTHON=python3.12`.

| Comando | Qué hace |
|---|---|
| `make setup` | Entorno virtual y dependencias |
| `make extract` / `load` / `transform` | Cada etapa por separado |
| `make test` | Pruebas de Python, sin red |
| `make lint` | Estilo de Python y SQL |
| `make docs` | Sitio de dbt y [diccionario de datos](docs/data_dictionary.md) |
| `make analysis` | Regenera las gráficas |

## ELT y ETL: en qué se diferencia de mi proyecto anterior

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

## Decisiones de diseño

- **Todo entra como texto.** La fuente mezcla enteros, decimales y la palabra `NaN`. Los tipos se
  asignan en staging, donde se pueden corregir sin volver a descargar.
- **Dos fuentes, una serie.** La base Simple cubre hasta 2020 y la Desglosada desde 2021. El portal
  anuncia el cambio en 2022, pero los archivos muestran totales idénticos desde 2021; una prueba avisa
  si dejan de coincidir.
- **Grano fecha × línea × medio de acceso.** Antes de 2021 se usa `NO DESGLOSADO`, así nadie se cuenta
  dos veces.
- **`NaN` no es cero.** Significa que la línea aún no operaba. Contarlo como cero bajaría los promedios.
- **Los atípicos se marcan, no se borran.** El agregado mensual excluye un solo día, con su motivo
  escrito en un seed.
- **Recarga completa.** La fuente publica todo el histórico y puede corregir el pasado; además, la carga
  tarda menos de un segundo.

Las razones completas están en [docs/architecture.md](docs/architecture.md) y los hallazgos que las
motivaron, en [docs/data_profile.md](docs/data_profile.md). Linaje generado por dbt:

![Linaje de los modelos dbt](docs/img/linaje_dbt.png)

## Limitaciones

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

## Mejoras futuras

- **Orquestación** con Dagster o Airflow: una corrida mensual, con aviso si falla la frescura o una prueba.
- **Carga incremental** con ventana de reproceso, por las correcciones retroactivas, o *snapshots* para
  conservar qué decía cada versión de la fuente.

## Fuente de datos y licencias

[Afluencia diaria de Metrobús CDMX](https://datos.cdmx.gob.mx/dataset/afluencia-diaria-de-metrobus-cdmx),
Secretaría de Movilidad (SEMOVI), Portal de Datos Abiertos de la Ciudad de México.
Licencia de los datos: **CC-BY-4.0-ESP**. Este proyecto los limpia y agrega; los resultados no son
oficiales. `data/fixtures` contiene una muestra de esos datos. El código es [MIT](LICENSE).

## Cómo se construyó

Desarrollé este proyecto en *pair programming* con [Claude Code](https://claude.com/claude-code)
(Anthropic). Yo definí el alcance, la fuente de datos, la arquitectura ELT, las fases y los criterios de
aceptación; aprobé las reglas de negocio y validé cada fase antes de pasar a la siguiente. Claude Code
escribió código, pruebas y documentación a partir de esa especificación, y explicó el porqué de cada
decisión.

La regla principal fue inspeccionar los datos antes de modelar y no confiar en lo que dice la
documentación. Varias de las decisiones más importantes salieron de ahí:

- **El corte entre fuentes:** el portal anuncia el cambio a la base Desglosada en 2022, pero los archivos
  se traslapan desde 2021 con totales idénticos. Cortar en 2021 conserva un año más de detalle.
- **Una columna que no existe:** las notas del portal dicen que el total está en `afluencia_total`. El
  archivo no la trae: hay una fila por medio de acceso y el total se obtiene sumando.
- **El `NaN` que contamina sumas:** en DuckDB, `cast('NaN' as double)` no da NULL. Una sola fila así
  convierte en `NaN` la suma de toda la columna, sin ningún error.
- **Filas que desaparecen:** con la autodetección activa, DuckDB puede saltarse filas de un CSV mal
  formado sin avisar. La carga declara las columnas para que ese archivo falle.
- **Siete líneas, 21 nombres:** la fuente escribe la misma línea como `Línea 1`, `Linea 1` y `linea 1`.
  Pasar todo a mayúsculas no basta, porque el acento las sigue separando.
- **Un día que vale por doce:** el primer registro de la serie es unas 12.5 veces lo normal. Se conserva
  en los hechos, pero se excluye del agregado mensual con su motivo escrito.

Cada una de estas decisiones está documentada en el repositorio y cubierta por pruebas.
