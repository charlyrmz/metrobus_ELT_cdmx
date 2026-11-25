{#
  Por defecto dbt antepone el esquema del perfil (main_staging). Aquí se usa el nombre tal cual
  (staging, intermediate, marts), porque la base es local y no la comparten varias personas.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name | trim if custom_schema_name is not none else target.schema }}
{%- endmacro %}
