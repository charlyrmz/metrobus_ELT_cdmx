-- Contrasta la regla de festivos con fechas verificables a mano: los que se recorren a lunes, los
-- cambios de gobierno y días que ya no son festivos.
with esperados (fecha, es_festivo) as (

    values
    (date '2005-11-20', true),   -- antes de 2006 no se recorría
    (date '2006-02-06', true),   -- primer lunes de febrero
    (date '2006-03-21', true),   -- transitorio 2.º: el tercer lunes de marzo rige desde 2007
    (date '2006-03-20', false),
    (date '2012-12-01', true),   -- cambio de gobierno
    (date '2018-12-01', true),   -- cambio de gobierno
    (date '2024-10-01', true),   -- cambio de gobierno, ya en octubre
    (date '2025-03-17', true),   -- tercer lunes de marzo
    (date '2025-11-17', true),   -- tercer lunes de noviembre
    (date '2026-09-16', true),
    (date '2024-12-01', false),  -- el cambio de gobierno pasó a octubre
    (date '2025-10-01', false),  -- no hubo cambio de gobierno
    (date '2025-02-05', false),  -- se recorrió al lunes 3
    (date '2025-03-21', false)   -- se recorrió al lunes 17

)

select esperados.*, fechas.es_festivo as obtenido
from esperados
left join {{ ref('dim_fecha') }} as fechas on esperados.fecha = fechas.fecha
where fechas.es_festivo is distinct from esperados.es_festivo
