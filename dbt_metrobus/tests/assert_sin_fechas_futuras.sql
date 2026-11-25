-- No puede haber pasajeros de un día que aún no ocurre.
select *
from {{ ref('fct_afluencia_diaria') }}
where fecha > current_date
