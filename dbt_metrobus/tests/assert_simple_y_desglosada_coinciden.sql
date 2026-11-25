-- El corte entre fuentes solo es válido si ambas miden lo mismo: de lo contrario, la serie tendría
-- un salto artificial. Compara los totales por día y línea en el traslape, con tolerancia de 1
-- pasajero por el redondeo. Una corrección retroactiva en una sola base advierte; una divergencia
-- general (más de 10 días completos) es un error.
{{ config(warn_if='>0', error_if='>70') }}

with simple as (

    select fecha, linea_id, afluencia
    from {{ ref('stg_afluencia_simple') }}
    where es_valida

),

desglosada as (

    select fecha, linea_id, sum(afluencia) as afluencia
    from {{ ref('stg_afluencia_desglosada') }}
    where es_valida
    group by fecha, linea_id

),

-- Se limita al periodo que cubren ambas, por si Simple dejara de publicarse como anuncia el portal.
traslape as (

    select
        greatest((select min(fecha) from simple), (select min(fecha) from desglosada)) as desde,
        least((select max(fecha) from simple), (select max(fecha) from desglosada)) as hasta

)

select
    fecha,
    linea_id,
    simple.afluencia as afluencia_simple,
    desglosada.afluencia as afluencia_desglosada
from simple
full join desglosada using (fecha, linea_id)
where
    fecha between (select traslape.desde from traslape)
    and (select traslape.hasta from traslape)
    and coalesce(abs(simple.afluencia - desglosada.afluencia) > 1, true)
