-- Grano: una fila por fecha, línea y medio de acceso.
-- La única medida es afluencia y es aditiva: se puede sumar por cualquier dimensión sin contar dos
-- veces a nadie, porque cada día y línea viene del total (NO DESGLOSADO) o de sus partes, nunca de
-- ambos.

with afluencia as (

    select * from {{ ref('int_afluencia_unificada') }}

),

comparada as (

    select * from {{ ref('int_afluencia_comparada') }}

)

select
    afluencia.afluencia_unificada_id as afluencia_diaria_id,
    afluencia.fecha,
    afluencia.linea_id,
    medios.medio_acceso_id,
    afluencia.afluencia,
    afluencia.es_estimado,
    -- Se evalúa sobre el total del día y la línea. Un festivo bajo es esperado, no atípico.
    coalesce(
        (
            comparada.cociente_contra_mediana < {{ var('atipico_cociente_minimo') }}
            or comparada.cociente_contra_mediana > {{ var('atipico_cociente_maximo') }}
        )
        and not fechas.es_festivo,
        false
    ) as es_atipico,
    afluencia.fuente
from afluencia
-- left join: si faltara una dimensión, la fila sobrevive con NULL y una prueba lo detecta. Con
-- inner join los pasajeros desaparecerían en silencio.
left join {{ ref('dim_medio_acceso') }} as medios on afluencia.medio_acceso = medios.medio_acceso
left join {{ ref('dim_fecha') }} as fechas on afluencia.fecha = fechas.fecha
left join comparada
    on afluencia.fecha = comparada.fecha and afluencia.linea_id = comparada.linea_id
