-- Grano: una fila por fecha y línea.
-- No se eliminan filas: las que no sirven para analizar se marcan y las descartan las capas
-- siguientes. Así staging conserva el mismo número de filas que raw y es fácil de auditar.

with fuente as (

    select * from {{ source('raw', 'afluencia_simple') }}

),

tipado as (

    select
        try_cast(trim(fecha) as date) as fecha,
        {{ numero_de_linea('linea') }} as linea_id,
        {{ a_decimal('afluencia') }} as afluencia_decimal,
        upper(trim(afluencia)) = 'NAN' as es_nan,
        _loaded_at,
        _source_file
    from fuente

),

con_inicio as (

    select
        *,
        min(fecha) filter (where afluencia_decimal is not null)
            over (partition by linea_id) as primer_dato
    from tipado

)

select
    {{ dbt_utils.generate_surrogate_key(['fecha', 'linea_id']) }} as afluencia_simple_id,
    fecha,
    linea_id,
    'LÍNEA ' || linea_id as linea,
    -- Redondeo explícito: el cast a entero también redondea, pero sin avisar.
    cast(round(afluencia_decimal) as bigint) as afluencia,
    coalesce(afluencia_decimal <> round(afluencia_decimal), false) as es_estimado,
    -- NaN antes del primer dato de la línea: todavía no operaba, no es un dato faltante.
    coalesce(es_nan and fecha < primer_dato, false) as es_previa_operacion,
    coalesce(fecha is not null and linea_id is not null and afluencia_decimal >= 0, false)
        as es_valida,
    _loaded_at,
    _source_file
from con_inicio
