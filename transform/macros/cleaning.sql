{#- Funções de limpeza reutilizadas nos modelos de staging. -#}

{% macro clean_text(column) -%}
    nullif(upper(trim({{ column }})), '')
{%- endmacro %}

{% macro only_digits(column) -%}
    nullif(regexp_replace({{ column }}, '[^0-9]', '', 'g'), '')
{%- endmacro %}

{#- "6,02" -> 6.020. try_cast devolve null em lixo, que os testes de not_null pegam. -#}
{% macro br_decimal(column, precision=10, scale=3) -%}
    try_cast(replace(trim({{ column }}), ',', '.') as decimal({{ precision }}, {{ scale }}))
{%- endmacro %}

{% macro br_date(column) -%}
    try_strptime(trim({{ column }}), '%d/%m/%Y')::date
{%- endmacro %}
