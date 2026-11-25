-- ¿Cómo ha crecido el sistema? Promedio diario por mes, sumando todas las líneas.
-- Se omite julio de 2005: solo tiene 5 días utilizables.
select
    inicio_mes,
    count(*) as lineas_con_datos,
    sum(afluencia_total) / max(dias_con_datos) as promedio_diario
from marts.mart_afluencia_mensual_linea
where inicio_mes > date '2005-07-01'
group by inicio_mes
order by inicio_mes
