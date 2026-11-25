-- Grano: una fila por fecha, línea y medio de acceso.
-- Igual que en stg_afluencia_simple, las filas se marcan y no se eliminan.

with fuente as (

    select * from {{ source('raw', 'afluencia_desglosada') }}

),

tipado as (

    select
        try_cast(trim(fecha) as date) as fecha,
        {{ numero_de_linea('linea') }} as linea_id,
        upper(strip_accents(trim(tipo_pago))) as medio_acceso,
        {{ a_decimal('afluencia') }} as afluencia_decimal,
        _loaded_at,
        _source_file
    from fuente

)

select
    {{ dbt_utils.generate_surrogate_key(['fecha', 'linea_id', 'medio_acceso']) }}
        as afluencia_desglosada_id,
    fecha,
    linea_id,
    'LÍNEA ' || linea_id as linea,
    medio_acceso,
    cast(round(afluencia_decimal) as bigint) as afluencia,
    coalesce(afluencia_decimal <> round(afluencia_decimal), false) as es_estimado,
    coalesce(
        fecha is not null
        and linea_id is not null
        and medio_acceso is not null
        and afluencia_decimal >= 0,
        false
    ) as es_valida,
    _loaded_at,
    _source_file
from tipado
