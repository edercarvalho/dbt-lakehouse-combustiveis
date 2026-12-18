{#- Calendário diário cobrindo toda a série (2023 em diante) e o ano corrente. -#}
with dias as (

    {{ dbt_utils.date_spine(
        datepart="day",
        start_date="cast('2023-01-01' as date)",
        end_date="cast(date_trunc('year', current_date) + interval '1 year' as date)"
    ) }}

)

select
    cast(date_day as date)                          as data,
    extract(year from date_day)::int                as ano,
    extract(quarter from date_day)::int             as trimestre,
    extract(month from date_day)::int               as mes,
    strftime(date_day, '%Y-%m')                     as ano_mes,
    extract(isoyear from date_day)::int             as ano_iso,
    extract(week from date_day)::int                as semana_iso,
    extract(isodow from date_day)::int              as dia_semana_iso,
    extract(isodow from date_day) in (6, 7)         as fim_de_semana
from dias
