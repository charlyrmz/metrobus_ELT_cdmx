# Perfil de los datos crudos

Descarga perfilada: **2026-11-24** (archivos publicados el 2026-11-19, con datos hasta el
2026-10-31). Las cifras principales se reproducen con `python analysis/perfilar_raw.py`.

En este documento se separan los **hechos** (medidos en los archivos) de las **hipótesis**
(explicaciones plausibles que la fuente no confirma).

## Resumen

| | Simple | Desglosada |
|---|---|---|
| Filas | 54,376 | 29,820 |
| Columnas reales | `fecha, anio, mes, linea, afluencia` | `fecha, mes, anio, linea, tipo_pago, afluencia` |
| Rango | 2005-07-26 a 2026-10-31 | 2021-01-01 a 2026-10-31 |
| Días distintos / esperados | 7,768 / 7,768 | 2,130 / 2,130 |
| Grano | fecha × línea (siempre 7 filas por día) | fecha × línea × tipo_pago (siempre 14 por día) |
| Llaves duplicadas | 0 | 0 |
| Huecos de fechas | 0 | 0 |
| Afluencia `NaN` | 17,227 filas (31.7 %) | 0 |
| Afluencia con decimales | 57 | 57 |
| Afluencia 0 o negativa | 0 | 0 |
| `mes` o `anio` que contradicen a `fecha` | 0 | 0 |

## Formato de los archivos

| Archivo | Encoding | Separador | Fin de línea | Bytes |
|---|---|---|---|---|
| afluencia_simple | UTF-8 sin BOM | coma | LF | 2,076,503 |
| afluencia_desglosada | UTF-8 sin BOM | coma | LF | 1,409,133 |
| diccionario_simple | UTF-8 sin BOM | coma | CRLF | 948 |
| diccionario_desglosada | **mezcla de UTF-8 (encabezado) y Latin-1 (cuerpo)** | coma | LF y CRLF mezclados | 1,703 |

- Las fechas vienen siempre como `AAAA-MM-DD`. No hay espacios sobrantes.
- Las filas de Desglosada no están ordenadas por fecha. No afecta: una tabla no tiene orden.
- El MD5 que publica el portal para `diccionario_desglosada` no coincide con el archivo, aunque
  el tamaño sí y dos descargas dieron los mismos bytes. El metadato está desactualizado, así que
  Extract advierte y lo registra en el manifiesto en lugar de rechazar el archivo.

### Tipos que inferiría DuckDB

| Columna | Simple | Desglosada |
|---|---|---|
| fecha | DATE | DATE |
| anio | BIGINT | BIGINT |
| mes, linea, tipo_pago | VARCHAR | VARCHAR |
| afluencia | DOUBLE | **BIGINT** |

La inferencia se basa en una muestra. En Desglosada propone BIGINT aunque hay 57 valores con
decimales más abajo. Por eso la carga declara todas las columnas como VARCHAR y los casts ocurren en staging.

## Los diccionarios no describen los archivos

| Diccionario | Dice | Realidad |
|---|---|---|
| Simple | columna `ano` | la columna es `anio` |
| Simple | antes de inaugurarse una línea "se marca 0" | se marca `NaN` |
| Simple | "Línea del STC - Metro" | son líneas de Metrobús |
| Desglosada | `dia`, `ano`, `estacion` | no existen `dia` ni `estacion`; el año es `anio` |
| Desglosada | `afluencia_prepago`, `afluencia_gratuidad`, `afluencia_total` (formato ancho) | una fila por `tipo_pago` con una sola columna `afluencia` (formato largo) |

**La columna `afluencia_total` que mencionan las notas del portal no existe.** El total se obtiene
sumando `afluencia` de los dos valores de `tipo_pago`.

## Hallazgos que afectan al modelo

### 1. Simple sí se sigue actualizando

El portal dice que desde enero de 2022 lo nuevo solo aparece en Desglosada. En los archivos,
**ambas llegan al 2026-10-31**. El traslape real es 2021-01-01 a 2026-10-31:

| Año | Pares fecha × línea | Sin pareja | Distintos |
|---|---|---|---|
| 2021 | 2,555 | 0 | 0 |
| 2022 | 2,555 | 0 | 0 |
| 2023 | 2,555 | 0 | 0 |
| 2024 | 2,562 | 0 | 0 |
| 2025 | 2,555 | 0 | 0 |
| 2026 | 2,128 | 0 | 0 |
| **Total** | **14,910** | **0** | **0** |

Simple coincide con `Prepago + Gratuidad` en los 14,910 pares (diferencia máxima 1.5e-11, ruido de
punto flotante). Hipótesis: Simple se genera a partir de Desglosada en ese periodo. Entonces la
coincidencia demuestra consistencia entre archivos, no que los datos sean correctos.

### 2. `NaN` es texto y significa "la línea no operaba"

Los 17,227 `NaN` son un bloque continuo previo al primer dato de cada línea. Después no hay ninguno.

| Línea | Filas `NaN` | Primer dato |
|---|---|---|
| 1 | 0 | 2005-07-26 |
| 2 | 1,240 | 2008-12-17 |
| 3 | 2,024 | 2011-02-09 |
| 4 | 2,442 | 2012-04-02 |
| 5 | 3,025 | 2013-11-06 |
| 6 | 3,833 | 2016-01-23 |
| 7 | 4,663 | 2018-05-02 |

El primer dato no equivale necesariamente a la fecha de inauguración.

**Trampa:** `cast('NaN' as double)` en DuckDB no da NULL, da el número especial NaN. Comprobado:
`sum` y `max` de una columna con un solo NaN devuelven NaN. Hay que usar `nullif(afluencia, 'NaN')`
antes del cast.

### 3. La línea se escribe de tres formas

| Forma | Periodo |
|---|---|
| `Línea N` | 2005-07-26 a 2026-06-30, salvo 2023 |
| `linea N` | todo 2023 |
| `Linea N` | desde 2026-07-01 |

Son 21 textos para 7 líneas, en ambos archivos. Solo con mayúsculas seguirían siendo dos grupos
(`LÍNEA` y `LINEA`): también hay que normalizar el acento o extraer el número.

### 4. Afluencia con decimales

57 días de la **Línea 4**, siempre en `Prepago`: 2025-01-01 a 2025-02-25 (56 días) y 2026-01-01.
Ejemplo: `32045.00407`. Un conteo de personas no puede ser fraccionario; hipótesis: son estimaciones.
Un cast a entero en DuckDB **redondea sin avisar**, así que conviene hacerlo explícito.

### 5. Valores atípicos

Cociente contra la mediana móvil de 9 semanas de la misma línea y día de la semana.

| Caso | Hecho | Hipótesis |
|---|---|---|
| Línea 1, 2005-07-26 | 3,032,667; unas 12.5 veces lo normal. Es la primera fila de la serie | acumulado desde la apertura |
| Línea 2, 2017-09-20 | 9 pasajeros | registro parcial tras el sismo del 19-S |
| Línea 6, 2017-09-20 | 22,550 (10 % de lo normal) | operación parcial tras el sismo |
| Línea 4, domingos de 2013 | van de 2,748 a 34,993 sin patrón claro | cierres o registro irregular |
| Línea 4, 2026-06-01 a 2026-06-30 | promedio diario de 36.7 mil contra 82.9 mil en mayo; se recupera en la segunda quincena | servicio afectado |
| Todas, abril de 2020 | caen entre 54 % y 69 % respecto a marzo | pandemia (real, no es error) |
| Línea 5, septiembre de 2020 | sube 85 % en un mes y se mantiene | ampliación de la línea |
| Líneas 1, 3, 4 y 7, 2021-01-11 a 2021-01-31 | suben 28 %, 20 %, 10 % y 40 % sobre el 1 al 14 de diciembre de 2020 (Línea 1: de 205 a 263 mil diarios); en febrero bajan, aunque la Línea 7 queda por encima | demanda desviada por el incendio en el centro de control del Metro (enero de 2021) |
| 25-dic, 1-ene, 16-sep | suelen quedar cerca de un tercio de lo normal | festivos (real, no es error) |

### 6. Desglose por medio de acceso irregular

`tipo_pago` tiene exactamente dos valores: `Prepago` y `Gratuidad`.

- **Línea 7:** la gratuidad se multiplica por 3 a 5 en octubre y noviembre de 2023, marzo de 2024 y
  junio de 2024 (de unos 2 a 4 mil diarios a entre 9 y 12 mil), mientras el prepago baja esos meses.
  Hipótesis: cambio de clasificación.
- **Línea 2:** la gratuidad cae de unos 7 mil a 268 el 2021-05-27 y se recupera poco a poco en las
  semanas siguientes. El prepago sigue en su nivel habitual.
- Días aislados con gratuidad casi nula, como Línea 6 el 2023-11-27 (42).

El análisis por medio de acceso debe presentarse con esta advertencia.

### 7. El empalme de 2021 no crea el salto de enero

La Línea 1 sube 26 % entre diciembre de 2020 y enero de 2021, justo en el cambio de fuente. No lo
causa el empalme: Simple trae los mismos valores en ambos lados, y el aumento fuerte llega el 11 de
enero, no el día 1. Del 4 al 8 de enero la Línea 1 no pasó de 189 mil
diarios; el lunes 11 registró 315 mil.

## Consecuencias propuestas para las siguientes fases

| Fase | Propuesta | Motivo |
|---|---|---|
| Load | Todo como texto | Los decimales y `NaN` romperían una carga con tipos |
| Staging | `nullif(afluencia, 'NaN')`, redondeo explícito a entero y bandera `es_estimado` | Hallazgos 2 y 4 |
| Staging | Llave `linea_id` extraída del número; nombre canónico `LÍNEA N` | Hallazgo 3 |
| Staging | Marcar las filas previas a operación en vez de convertirlas a 0 | Un 0 falso bajaría los promedios |
| Intermediate | Simple antes de 2021-01-01, Desglosada desde esa fecha | Los totales son iguales y se gana un año de desglose frente al corte de 2022 |
| Marts | Grano fecha × línea × medio de acceso; `NO DESGLOSADO` antes de 2021 | Ningún pasajero se cuenta dos veces |
| Marts | Conservar los atípicos en la tabla de hechos con bandera `es_atipico` | No se borra información de la fuente |
| Pruebas | Igualdad entre Simple y Desglosada con tolerancia de 1 pasajero por día y línea | Hoy la diferencia es 0; detecta divergencias futuras |
