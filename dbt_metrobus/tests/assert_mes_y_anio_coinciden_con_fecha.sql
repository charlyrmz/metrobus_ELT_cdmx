-- Staging descarta `mes` y `anio` por redundantes. Si dejaran de coincidir con `fecha`, habría que
-- decidir cuál está bien, así que esta prueba debe fallar.

with filas as (

    select 'simple' as tabla, fecha, mes, anio from {{ source('raw', 'afluencia_simple') }}
    union all
    select 'desglosada' as tabla, fecha, mes, anio from {{ source('raw', 'afluencia_desglosada') }}

)

select *
from filas
where
    try_cast(anio as integer) is distinct from year(try_cast(fecha as date))
    or lower(trim(mes)) is distinct from [
        'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto',
        'septiembre', 'octubre', 'noviembre', 'diciembre'
    ][month(try_cast(fecha as date))]
