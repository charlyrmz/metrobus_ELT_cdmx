-- ¿Qué tanto cayó cada línea en la pandemia y cuánto se recuperó?
-- Cada mes se compara con el mismo mes de 2019 (= 100) para quitar la estacionalidad.
with base_2019 as (

    select linea_id, mes, promedio_diario
    from marts.mart_afluencia_mensual_linea
    where anio = 2019 and es_mes_completo

)

select
    mensual.inicio_mes,
    mensual.linea_id,
    mensual.linea,
    100.0 * mensual.promedio_diario / base.promedio_diario as indice_2019
from marts.mart_afluencia_mensual_linea as mensual
inner join base_2019 as base on mensual.linea_id = base.linea_id and mensual.mes = base.mes
where mensual.anio >= 2019 and mensual.es_mes_completo
order by mensual.linea_id, mensual.inicio_mes
