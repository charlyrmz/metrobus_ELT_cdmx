-- Desde su primer dato, cada línea debe tener todos los días hasta el último publicado. Pocos
-- huecos advierten (una línea puede cerrar un día); muchos son un error.
{{ config(enabled=var('exigir_serie_continua'), warn_if='>0', error_if='>30') }}

with dias as (

    select distinct linea_id, fecha from {{ ref('int_afluencia_unificada') }}

),

periodos as (

    select
        linea_id,
        min(fecha) as desde,
        (select max(todos.fecha) from dias as todos) as hasta
    from dias
    group by linea_id

),

esperados as (

    select
        linea_id,
        cast(unnest(generate_series(desde, hasta, interval 1 day)) as date) as fecha
    from periodos

)

select * from esperados
except
select linea_id, fecha from dias
