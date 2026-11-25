-- Grano: una fila por línea.
-- Sale de los datos y no de un catálogo fijo: una línea nueva aparece sola.

select
    linea_id,
    linea,
    min(fecha) as primera_fecha_con_datos,
    max(fecha) as ultima_fecha_con_datos
from {{ ref('int_afluencia_unificada') }}
group by linea_id, linea
