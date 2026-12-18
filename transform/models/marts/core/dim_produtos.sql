select
    {{ dbt_utils.generate_surrogate_key(['produto_anp']) }} as produto_id,
    produto_anp,
    produto_nome,
    combustivel,
    unidade_medida
from {{ ref('produtos') }}
