-- Todo día y línea con dato válido en alguna fuente debe existir en la serie unificada. Avisa, por
-- ejemplo, si Simple publica un mes que Desglosada todavía no tiene.
{{ config(warn_if='>0', error_if='>70') }}

select fecha, linea_id
from {{ ref('stg_afluencia_simple') }}
where es_valida
union
select fecha, linea_id
from {{ ref('stg_afluencia_desglosada') }}
where es_valida
except
select fecha, linea_id
from {{ ref('int_afluencia_unificada') }}
