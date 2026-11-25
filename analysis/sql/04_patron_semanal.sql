-- ¿Cómo cambia la demanda según el día de la semana? Último año completo, sin festivos ni días
-- atípicos. La fila de linea NULL es el sistema completo.
with ultimo_anio as (

    select max(anio) as anio
    from (
        select anio
        from marts.mart_afluencia_mensual_linea
        where es_mes_completo
        group by anio
        having count(distinct mes) = 12
    ) as anios_completos

),

diaria as (

    select
        hechos.fecha,
        lineas.linea,
        fechas.dia_semana,
        fechas.nombre_dia,
        sum(hechos.afluencia) as afluencia
    from marts.fct_afluencia_diaria as hechos
    inner join marts.dim_fecha as fechas on hechos.fecha = fechas.fecha
    inner join marts.dim_linea as lineas on hechos.linea_id = lineas.linea_id
    where
        fechas.anio = (select ultimo_anio.anio from ultimo_anio)
        and not fechas.es_festivo
        and not hechos.es_atipico
    group by hechos.fecha, lineas.linea, fechas.dia_semana, fechas.nombre_dia

),

por_dia as (

    -- Total del sistema por fecha antes de promediar: promediar líneas daría otra cosa.
    select linea, fecha, dia_semana, nombre_dia, afluencia from diaria
    union all
    select
        null as linea, fecha, dia_semana, nombre_dia, sum(afluencia) as afluencia
    from diaria
    group by fecha, dia_semana, nombre_dia

)

select
    linea,
    dia_semana,
    nombre_dia,
    (select ultimo_anio.anio from ultimo_anio) as anio,
    avg(afluencia) as promedio,
    100.0 * avg(afluencia)
    / (
        sum(sum(afluencia)) filter (where dia_semana <= 5) over (partition by linea)
        / sum(count(*)) filter (where dia_semana <= 5) over (partition by linea)
    ) as pct_de_lunes_a_viernes
from por_dia
group by linea, dia_semana, nombre_dia
order by linea nulls first, dia_semana
