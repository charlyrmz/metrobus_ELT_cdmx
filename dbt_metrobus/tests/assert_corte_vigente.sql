-- Si el portal publicara Desglosada desde antes, convendría adelantar el corte y ganar detalle; si
-- empezara después, la serie tendría un hueco. En ambos casos hay que revisar la variable.
{{ config(severity='warn') }}

select min(fecha) as inicio_real
from {{ ref('stg_afluencia_desglosada') }}
where es_valida
having min(fecha) is distinct from cast('{{ var("fecha_inicio_desglosada") }}' as date)
