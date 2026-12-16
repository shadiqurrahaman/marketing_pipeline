{#- The single "as of" date used by every day-count and flag. Set via var('reporting_date'). -#}
{% macro reporting_date() -%}
    cast('{{ var("reporting_date") }}' as date)
{%- endmacro %}
