{# 'Línea 1', 'linea 1' y 'Linea 1' -> 1. Cualquier otro texto -> NULL. #}
{% macro numero_de_linea(columna) -%}
    try_cast(
        regexp_extract(strip_accents(lower(trim({{ columna }}))), '^linea +([0-9]+)$', 1) as integer
    )
{%- endmacro %}

{#
  Texto -> decimal. 'NaN' y los textos no numéricos -> NULL.
  Se usa decimal y no double a propósito: en double, 'NaN' sería un número especial que contagia
  a sum() y max().
#}
{% macro a_decimal(columna) -%}
    try_cast(trim({{ columna }}) as decimal(18, 6))
{%- endmacro %}
