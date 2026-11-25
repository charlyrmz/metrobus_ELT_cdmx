-- Grano: una fila por fecha y línea.
-- Compara cada día con la mediana de su línea en el mismo día de la semana, de 4 semanas antes a
-- 4 después. Se usa la mediana, y no el promedio, porque un valor extremo casi no la mueve.

with totales as (

    select fecha, linea_id, sum(afluencia) as afluencia
    from {{ ref('int_afluencia_unificada') }}
    group by fecha, linea_id

),

ventana as (

    select
        *,
        median(afluencia) over semanas as mediana_9_semanas,
        count(*) over semanas as dias_en_ventana
    from totales
    window semanas as (
        partition by linea_id, isodow(fecha)
        order by fecha
        -- Por fechas y no por filas: si faltan días, no compara contra otra época.
        range between interval 28 days preceding and interval 28 days following
    )

)

select
    fecha,
    linea_id,
    afluencia,
    mediana_9_semanas,
    -- Con menos de 5 días no hay con qué comparar.
    case when dias_en_ventana >= 5 then afluencia / nullif(mediana_9_semanas, 0) end
        as cociente_contra_mediana
from ventana
