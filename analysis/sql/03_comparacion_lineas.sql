-- ¿Qué líneas mueven más gente y cómo cambiaron frente a 2019? Último año completo.
with anual as (

    select linea, anio, sum(afluencia_total) as afluencia
    from marts.mart_afluencia_mensual_linea
    group by linea, anio
    having count(*) filter (where es_mes_completo) = 12

),

ultimo as (

    select * from anual
    where anio = (select max(todos.anio) from anual as todos)

)

select
    ultimo.linea,
    ultimo.anio,
    cast(ultimo.afluencia as bigint) as afluencia,
    round(100.0 * ultimo.afluencia / sum(ultimo.afluencia) over (), 1) as pct_del_sistema,
    round(100.0 * (ultimo.afluencia / base.afluencia - 1), 1) as cambio_vs_2019_pct
from ultimo
left join anual as base on ultimo.linea = base.linea and base.anio = 2019
order by ultimo.afluencia desc
