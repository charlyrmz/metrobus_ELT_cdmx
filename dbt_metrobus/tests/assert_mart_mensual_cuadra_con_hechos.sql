-- El mart mensual debe sumar lo mismo que los hechos menos los días excluidos. Detecta pasajeros
-- perdidos o duplicados en los joins.
with hechos as (

    select hechos.linea_id, sum(hechos.afluencia) as afluencia
    from {{ ref('fct_afluencia_diaria') }} as hechos
    left join {{ ref('exclusiones_agregados') }} as exclusiones
        on hechos.fecha = exclusiones.fecha and hechos.linea_id = exclusiones.linea_id
    where exclusiones.fecha is null
    group by hechos.linea_id

),

mensual as (

    select linea_id, sum(afluencia_total) as afluencia
    from {{ ref('mart_afluencia_mensual_linea') }}
    group by linea_id

)

select linea_id, hechos.afluencia as en_hechos, mensual.afluencia as en_mart
from hechos
full join mensual using (linea_id)
where hechos.afluencia is distinct from mensual.afluencia
