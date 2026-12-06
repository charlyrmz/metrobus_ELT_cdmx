-- Grano: una fila por día, en años completos desde el primero hasta el último con datos.
-- Se genera con SQL en vez de tomar las fechas de los hechos: así existen también los días sin
-- afluencia, que es lo que permite detectar huecos.

with limites as (

    select
        date_trunc('year', min(fecha)) as desde,
        date_trunc('year', max(fecha)) + interval 1 year - interval 1 day as hasta
    from {{ ref('int_afluencia_unificada') }}

),

dias as (

    select cast(unnest(generate_series(desde, hasta, interval 1 day)) as date) as fecha
    from limites

),

partes as (

    select
        fecha,
        year(fecha) as anio,
        quarter(fecha) as trimestre,
        month(fecha) as mes,
        day(fecha) as dia,
        -- ISO: 1 = lunes, 7 = domingo.
        isodow(fecha) as dia_semana,
        -- Ocurrencia del día de la semana en el mes: 1 = primer lunes, 3 = tercer lunes...
        cast(ceil(day(fecha) / 7.0) as integer) as ocurrencia_en_mes
    from dias

),

-- Descansos obligatorios del artículo 74 de la Ley Federal del Trabajo. Desde 2006 tres de ellos
-- se recorren a lunes (DOF 17-01-2006); el de marzo, desde 2007 por el transitorio segundo del
-- decreto. El cambio de gobierno federal fue el 1 de diciembre hasta 2018 y es el
-- 1 de octubre desde 2024. No incluye jornadas electorales ni Semana Santa.
festivos as (

    select
        *,
        case
            when mes = 1 and dia = 1 then 'Año Nuevo'
            when anio >= 2006 and mes = 2 and dia_semana = 1 and ocurrencia_en_mes = 1
                then 'Día de la Constitución'
            when anio < 2006 and mes = 2 and dia = 5 then 'Día de la Constitución'
            when anio >= 2007 and mes = 3 and dia_semana = 1 and ocurrencia_en_mes = 3
                then 'Natalicio de Benito Juárez'
            when anio < 2007 and mes = 3 and dia = 21 then 'Natalicio de Benito Juárez'
            when mes = 5 and dia = 1 then 'Día del Trabajo'
            when mes = 9 and dia = 16 then 'Día de la Independencia'
            when anio >= 2006 and mes = 11 and dia_semana = 1 and ocurrencia_en_mes = 3
                then 'Día de la Revolución'
            when anio < 2006 and mes = 11 and dia = 20 then 'Día de la Revolución'
            when anio >= 2024 and (anio - 2024) % 6 = 0 and mes = 10 and dia = 1
                then 'Cambio de gobierno federal'
            when anio <= 2018 and (2018 - anio) % 6 = 0 and mes = 12 and dia = 1
                then 'Cambio de gobierno federal'
            when mes = 12 and dia = 25 then 'Navidad'
        end as nombre_festivo
    from partes

)

select
    fecha,
    anio,
    trimestre,
    mes,
    [
        'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto',
        'Septiembre', 'Octubre', 'Noviembre', 'Diciembre'
    ][mes] as nombre_mes,
    cast(date_trunc('month', fecha) as date) as inicio_mes,
    dia,
    dia_semana,
    ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'][dia_semana]
        as nombre_dia,
    dia_semana >= 6 as es_fin_de_semana,
    nombre_festivo is not null as es_festivo,
    nombre_festivo,
    dia_semana <= 5 and nombre_festivo is null as es_dia_habil
from festivos
