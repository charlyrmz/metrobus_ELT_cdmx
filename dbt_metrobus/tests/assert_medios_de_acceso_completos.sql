-- Desde el corte, cada día y línea debe traer los dos medios de acceso. Si faltara uno, el total
-- saldría incompleto sin que nada más lo notara cuando Simple ya no sirva de referencia.
{{ config(warn_if='>0', error_if='>10') }}

select fecha, linea_id, count(*) as medios
from {{ ref('int_afluencia_unificada') }}
where fuente = 'DESGLOSADA'
group by fecha, linea_id
having count(distinct medio_acceso) < 2
