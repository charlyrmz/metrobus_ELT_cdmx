-- Grano: una fila por mes y línea.
-- Excluye los días listados en el seed exclusiones_agregados; se cuentan en dias_excluidos.

with diaria as (

    select
        fechas.inicio_mes,
        fechas.es_dia_habil,
        hechos.fecha,
        hechos.linea_id,
        medios.medio_acceso,
        hechos.afluencia,
        exclusiones.fecha is not null as es_excluido
    from {{ ref('fct_afluencia_diaria') }} as hechos
    inner join {{ ref('dim_fecha') }} as fechas on hechos.fecha = fechas.fecha
    inner join {{ ref('dim_medio_acceso') }} as medios
        on hechos.medio_acceso_id = medios.medio_acceso_id
    left join {{ ref('exclusiones_agregados') }} as exclusiones
        on hechos.fecha = exclusiones.fecha and hechos.linea_id = exclusiones.linea_id

),

mensual as (

    select
        inicio_mes,
        linea_id,
        sum(afluencia) filter (where not es_excluido) as afluencia_total,
        -- Quedan en NULL antes de 2021: "sin desglose" no es lo mismo que cero.
        sum(afluencia) filter (where not es_excluido and medio_acceso = 'PREPAGO')
            as afluencia_prepago,
        sum(afluencia) filter (where not es_excluido and medio_acceso = 'GRATUIDAD')
            as afluencia_gratuidad,
        sum(afluencia) filter (where not es_excluido and es_dia_habil) as afluencia_dias_habiles,
        count(distinct fecha) filter (where not es_excluido) as dias_con_datos,
        count(distinct fecha) filter (where not es_excluido and es_dia_habil)
            as dias_habiles_con_datos,
        count(distinct fecha) filter (where es_excluido) as dias_excluidos,
        day(last_day(inicio_mes)) as dias_del_mes
    from diaria
    group by inicio_mes, linea_id

),

con_promedios as (

    select
        *,
        afluencia_total / nullif(dias_con_datos, 0) as promedio_diario,
        afluencia_dias_habiles / nullif(dias_habiles_con_datos, 0) as promedio_dia_habil,
        dias_con_datos = dias_del_mes as es_mes_completo
    from mensual

)

select
    actual.inicio_mes,
    year(actual.inicio_mes) as anio,
    month(actual.inicio_mes) as mes,
    actual.linea_id,
    lineas.linea,
    -- sum() de enteros devuelve HUGEINT en DuckDB, que pandas lee como flotante.
    cast(actual.afluencia_total as bigint) as afluencia_total,
    cast(actual.afluencia_prepago as bigint) as afluencia_prepago,
    cast(actual.afluencia_gratuidad as bigint) as afluencia_gratuidad,
    round(
        100.0 * actual.afluencia_gratuidad
        / nullif(actual.afluencia_prepago + actual.afluencia_gratuidad, 0),
        2
    ) as pct_gratuidad,
    round(actual.promedio_diario, 2) as promedio_diario,
    round(actual.promedio_dia_habil, 2) as promedio_dia_habil,
    -- Compara promedios diarios, porque un mes de 31 días siempre suma más que uno de 28. Se une
    -- por fecha en lugar de usar lag(12), que fallaría si faltara un mes. Solo meses completos.
    case
        when actual.es_mes_completo and anterior.es_mes_completo
            then round(
                100.0 * (actual.promedio_diario / nullif(anterior.promedio_diario, 0) - 1), 2
            )
    end as variacion_anual_pct,
    actual.dias_con_datos,
    actual.dias_del_mes,
    actual.dias_excluidos,
    actual.es_mes_completo
from con_promedios as actual
inner join {{ ref('dim_linea') }} as lineas on actual.linea_id = lineas.linea_id
left join con_promedios as anterior
    on
        actual.linea_id = anterior.linea_id
        and actual.inicio_mes = anterior.inicio_mes + interval 1 year
