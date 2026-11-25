-- Grano: una fila por medio de acceso. Viene de un seed porque las descripciones no están en los
-- datos: son las notas del portal.

select
    medio_acceso_id,
    medio_acceso,
    descripcion,
    es_desglosado
from {{ ref('medios_acceso') }}
