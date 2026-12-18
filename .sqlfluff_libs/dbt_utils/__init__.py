"""Stubs dos macros do dbt_utils para o SQLFluff (templater jinja) conseguir renderizar os modelos.

Só a forma do SQL importa para o lint; o dbt real continua usando o pacote dbt_utils.
"""


def generate_surrogate_key(field_list):
    return "md5(" + " || '-' || ".join(f"cast({f} as varchar)" for f in field_list) + ")"


def date_spine(datepart, start_date, end_date):
    return f"select unnest(generate_series({start_date}, {end_date}, interval 1 {datepart})) as date_day"
