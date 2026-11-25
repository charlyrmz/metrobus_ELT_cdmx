-- Grano: una fila por fecha, línea y medio de acceso.
-- Regla de precedencia: Simple antes de fecha_inicio_desglosada; Desglosada desde esa fecha.
-- El corte es por fecha, así que un mismo día nunca se toma de las dos fuentes.

{% set corte = "cast('" ~ var('fecha_inicio_desglosada') ~ "' as date)" %}

with historico as (

    select
        fecha,
        linea_id,
        linea,
        -- Simple solo trae el total: no se puede repartir entre medios sin inventar datos.
        'NO DESGLOSADO' as medio_acceso,
        afluencia,
        es_estimado,
        'SIMPLE' as fuente,
        _loaded_at,
        _source_file
    from {{ ref('stg_afluencia_simple') }}
    where es_valida and fecha < {{ corte }}

),

reciente as (

    select
        fecha,
        linea_id,
        linea,
        medio_acceso,
        afluencia,
        es_estimado,
        'DESGLOSADA' as fuente,
        _loaded_at,
        _source_file
    from {{ ref('stg_afluencia_desglosada') }}
    where es_valida and fecha >= {{ corte }}

),

unificada as (

    select * from historico
    union all
    select * from reciente

)

select
    {{ dbt_utils.generate_surrogate_key(['fecha', 'linea_id', 'medio_acceso']) }}
        as afluencia_unificada_id,
    *
from unificada
