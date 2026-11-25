# Diccionario de datos

Generado con `make docs` a partir de los `.yml` de dbt. No se edita a mano.

## marts

Tablas para consultar.

### dim_fecha

Calendario. **Grano:** un día. Cubre años completos, así que incluye días futuros del último año con datos. Los festivos son los descansos obligatorios de la Ley Federal del Trabajo; no incluye Semana Santa ni jornadas electorales.

| Columna | Tipo | Descripción |
|---|---|---|
| `fecha` | DATE | Llave. |
| `anio` | BIGINT | Año. |
| `trimestre` | BIGINT | Trimestre, de 1 a 4. |
| `mes` | BIGINT | Mes, de 1 a 12. |
| `nombre_mes` | VARCHAR | Nombre del mes en español. |
| `inicio_mes` | DATE | Primer día del mes. |
| `dia` | BIGINT | Día del mes. |
| `dia_semana` | BIGINT | Día de la semana ISO, 1 = lunes y 7 = domingo. |
| `nombre_dia` | VARCHAR | Nombre del día en español. |
| `es_fin_de_semana` | BOOLEAN | Sábado o domingo. |
| `es_festivo` | BOOLEAN | Descanso obligatorio oficial. |
| `nombre_festivo` | VARCHAR | Nombre del festivo, o NULL. |
| `es_dia_habil` | BOOLEAN | De lunes a viernes y no festivo. |

### dim_linea

Líneas del Metrobús presentes en los datos. **Grano:** una línea.

| Columna | Tipo | Descripción |
|---|---|---|
| `linea_id` | INTEGER | Llave. Número de la línea. |
| `linea` | VARCHAR | Nombre canónico. |
| `primera_fecha_con_datos` | DATE | Primer día con afluencia. No es necesariamente la fecha de inauguración. |
| `ultima_fecha_con_datos` | DATE | Último día con afluencia. |

### dim_medio_acceso

Medios de acceso. **Grano:** un medio.

| Columna | Tipo | Descripción |
|---|---|---|
| `medio_acceso_id` | INTEGER | Llave. |
| `medio_acceso` | VARCHAR | PREPAGO, GRATUIDAD o NO DESGLOSADO. |
| `descripcion` | VARCHAR | Significado, según las notas del portal. |
| `es_desglosado` | BOOLEAN | Falso para NO DESGLOSADO. |

### fct_afluencia_diaria

Tabla de hechos. **Grano:** fecha × línea × medio de acceso.

Antes del 2021-01-01 hay una sola fila por fecha y línea, con medio NO DESGLOSADO.
`afluencia` es aditiva en todas las dimensiones.

| Columna | Tipo | Descripción |
|---|---|---|
| `afluencia_diaria_id` | VARCHAR | Llave sustituta. |
| `fecha` | DATE | Llave foránea a dim_fecha. |
| `linea_id` | INTEGER | Llave foránea a dim_linea. |
| `medio_acceso_id` | INTEGER | Llave foránea a dim_medio_acceso. |
| `afluencia` | BIGINT | Personas que ingresaron. |
| `es_estimado` | BOOLEAN | La fuente traía decimales y se redondeó. |
| `es_atipico` | BOOLEAN | El total del día y la línea se aleja mucho de la mediana de 9 semanas del mismo día de la semana, y no es festivo. Señala un día inusual, no necesariamente un error. |
| `fuente` | VARCHAR | SIMPLE o DESGLOSADA. |

### mart_afluencia_mensual_linea

Agregado mensual para análisis y gráficas. **Grano:** mes × línea. Excluye los días del seed exclusiones_agregados.

| Columna | Tipo | Descripción |
|---|---|---|
| `inicio_mes` | DATE | Primer día del mes. |
| `anio` | BIGINT | Año. |
| `mes` | BIGINT | Mes, de 1 a 12. |
| `linea_id` | INTEGER | Llave foránea a dim_linea. |
| `linea` | VARCHAR | Nombre canónico. |
| `afluencia_total` | BIGINT | Personas en el mes. |
| `afluencia_prepago` | BIGINT | Personas con prepago. NULL antes de 2021. |
| `afluencia_gratuidad` | BIGINT | Personas con gratuidad. NULL antes de 2021. |
| `pct_gratuidad` | DOUBLE | Porcentaje de gratuidad. NULL antes de 2021. Ver irregularidades en docs/data_profile.md. |
| `promedio_diario` | DOUBLE | Afluencia total entre días con datos. |
| `promedio_dia_habil` | DOUBLE | Promedio de lunes a viernes no festivos. |
| `variacion_anual_pct` | DOUBLE | Cambio del promedio diario contra el mismo mes del año anterior. NULL si alguno está incompleto. |
| `dias_con_datos` | BIGINT | Días que entran en el cálculo. |
| `dias_del_mes` | BIGINT | Días naturales del mes. |
| `dias_excluidos` | BIGINT | Días descartados por el seed exclusiones_agregados. |
| `es_mes_completo` | BOOLEAN | Todos los días del mes entran en el cálculo. |

## intermediate

Vistas con las reglas de negocio.

### int_afluencia_comparada

Total por fecha y línea contra la mediana de 9 semanas del mismo día de la semana. Sirve para marcar atípicos en los hechos. **Grano:** fecha × línea.

| Columna | Tipo | Descripción |
|---|---|---|
| `fecha` | DATE | Día de la medición. |
| `linea_id` | INTEGER | Número de la línea. |
| `afluencia` | HUGEINT | Total del día, sumando los medios de acceso. |
| `mediana_9_semanas` | DOUBLE | De 4 semanas antes a 4 después. Las últimas 4 semanas usan menos días. |
| `cociente_contra_mediana` | DOUBLE | Afluencia entre mediana. NULL si hay menos de 5 días para comparar. |

### int_afluencia_unificada

Serie diaria por línea, continua desde 2005, que une las dos bases de la fuente.

**Grano:** fecha × línea × medio de acceso.

**Regla de precedencia:** Simple antes del 2021-01-01; Desglosada desde esa fecha.

**Por qué ese corte.** El portal anuncia que desde enero de 2022 lo nuevo solo aparece en
Desglosada. Los archivos dicen otra cosa: Desglosada empieza en 2021-01-01 y Simple se sigue
actualizando, con totales idénticos en todo el traslape. Cortar en 2021 da los mismos totales
que cortar en 2022 y conserva un año más de detalle por medio de acceso.

**Por qué no se usa Simple como relleno.** Si Desglosada perdiera un día, rellenarlo con
Simple ocultaría el problema. Se prefiere que una prueba avise.

**Qué filas entran.** Solo las válidas en staging. Los `NaN` previos a la operación de cada
línea no pasan, porque convertirlos en 0 bajaría los promedios.

| Columna | Tipo | Descripción |
|---|---|---|
| `afluencia_unificada_id` | VARCHAR | Llave sustituta de fecha, línea y medio de acceso. |
| `fecha` | DATE | Día de la medición. |
| `linea_id` | INTEGER | Número de la línea. |
| `linea` | VARCHAR | Nombre canónico de la línea. |
| `medio_acceso` | VARCHAR | PREPAGO o GRATUIDAD; NO DESGLOSADO antes del 2021-01-01. |
| `afluencia` | BIGINT | Personas. El total diario de una línea es la suma de sus medios de acceso. |
| `es_estimado` | BOOLEAN | La fuente traía decimales y se redondeó. |
| `fuente` | VARCHAR | Base de origen de la fila. |
| `_loaded_at` | TIMESTAMP | Momento de la carga, en UTC. |
| `_source_file` | VARCHAR | Archivo CSV de origen. |

## staging

Vistas con limpieza y tipos, una por fuente.

### stg_afluencia_desglosada

Afluencia por fecha, línea y medio de acceso, con tipos y texto normalizado. Conserva todas las filas de raw. La clasificación por medio de acceso tiene irregularidades conocidas (ver docs/data_profile.md).

| Columna | Tipo | Descripción |
|---|---|---|
| `afluencia_desglosada_id` | VARCHAR | Llave sustituta de fecha, línea y medio de acceso. |
| `fecha` | DATE | Día de la medición. |
| `linea_id` | INTEGER | Número de la línea, extraído de las tres grafías de la fuente. |
| `linea` | VARCHAR | Nombre canónico, por ejemplo LÍNEA 1. |
| `medio_acceso` | VARCHAR | PREPAGO o GRATUIDAD. En la fuente se llama tipo_pago. |
| `afluencia` | BIGINT | Personas. NULL si la fuente trae un texto no numérico. |
| `es_estimado` | BOOLEAN | La fuente traía decimales y se redondeó. |
| `es_valida` | BOOLEAN | Tiene fecha, línea, medio de acceso y afluencia mayor o igual a 0. |
| `_loaded_at` | TIMESTAMP | Momento de la carga, en UTC. |
| `_source_file` | VARCHAR | Archivo CSV de origen. |

### stg_afluencia_simple

Afluencia total por fecha y línea, con tipos y texto normalizado. Conserva todas las filas de raw. Omite `mes` y `anio` porque se deducen de `fecha` (lo comprueba una prueba singular).

| Columna | Tipo | Descripción |
|---|---|---|
| `afluencia_simple_id` | VARCHAR | Llave sustituta de fecha y línea. |
| `fecha` | DATE | Día de la medición. |
| `linea_id` | INTEGER | Número de la línea, extraído de las tres grafías de la fuente. |
| `linea` | VARCHAR | Nombre canónico, por ejemplo LÍNEA 1. |
| `afluencia` | BIGINT | Personas. NULL si la fuente trae NaN o un texto no numérico. |
| `es_estimado` | BOOLEAN | La fuente traía decimales y se redondeó. |
| `es_previa_operacion` | BOOLEAN | NaN anterior al primer dato de la línea. No significa 0 pasajeros. |
| `es_valida` | BOOLEAN | Tiene fecha, línea y afluencia mayor o igual a 0. |
| `_loaded_at` | TIMESTAMP | Momento de la carga, en UTC. |
| `_source_file` | VARCHAR | Archivo CSV de origen. |

## seeds

Catálogos en CSV versionados en el repositorio.

### exclusiones_agregados

Días que se conservan en los hechos pero no entran en los agregados. Es una lista explícita para que cada exclusión tenga un motivo y quede en el historial de git.

| Columna | Tipo | Descripción |
|---|---|---|
| `fecha` | DATE | Día excluido. |
| `linea_id` | INTEGER | Línea excluida ese día. |
| `motivo` | VARCHAR | Por qué se excluye. |

### medios_acceso

Catálogo de medios de acceso. Descripciones tomadas de las notas del portal.

| Columna | Tipo | Descripción |
|---|---|---|
| `medio_acceso_id` | INTEGER | Llave. |
| `medio_acceso` | VARCHAR | Nombre del medio de acceso. |
| `descripcion` | VARCHAR | Quién entra en esta categoría. |
| `es_desglosado` | BOOLEAN | La fuente distingue el medio de acceso. |

## raw

Datos tal como llegan del portal.

### afluencia_desglosada

Afluencia por fecha, línea y medio de acceso desde 2021-01-01.

| Columna | Tipo | Descripción |
|---|---|---|
| `fecha` | VARCHAR | Día de la medición, como AAAA-MM-DD. |
| `mes` | VARCHAR | Nombre del mes en español. Redundante con fecha. |
| `anio` | VARCHAR | Año. Redundante con fecha. |
| `linea` | VARCHAR | Nombre de la línea, escrito de tres formas (`Línea 1`, `Linea 1`, `linea 1`). |
| `tipo_pago` | VARCHAR | Medio de acceso, `Prepago` o `Gratuidad`. |
| `afluencia` | VARCHAR | Personas. Algunos valores traen decimales. |
| `_loaded_at` | TIMESTAMP | Momento de la carga, en UTC. |
| `_source_file` | VARCHAR | Archivo CSV de origen, con su fecha de descarga. |

### afluencia_simple

Afluencia total por fecha y línea desde 2005-07-26.

| Columna | Tipo | Descripción |
|---|---|---|
| `fecha` | VARCHAR | Día de la medición, como AAAA-MM-DD. |
| `anio` | VARCHAR | Año. Redundante con fecha. |
| `mes` | VARCHAR | Nombre del mes en español. Redundante con fecha. |
| `linea` | VARCHAR | Nombre de la línea, escrito de tres formas (`Línea 1`, `Linea 1`, `linea 1`). |
| `afluencia` | VARCHAR | Personas. `NaN` si la línea aún no operaba; algunos valores traen decimales. |
| `_loaded_at` | TIMESTAMP | Momento de la carga, en UTC. |
| `_source_file` | VARCHAR | Archivo CSV de origen, con su fecha de descarga. |
