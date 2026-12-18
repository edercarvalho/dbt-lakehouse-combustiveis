-- Preço médio anual da gasolina comum no Brasil e variação sobre o ano anterior.
-- Compile com `dbt compile -s gasolina_media_anual_brasil` e rode o SQL gerado no DuckDB.
with anual as (

    select
        extract(year from fct.data_coleta) as ano,
        round(avg(fct.valor_venda), 2)     as preco_medio,
        count(distinct fct.posto_id)       as postos
    from {{ ref('fct_precos_coletas') }} as fct
    inner join {{ ref('dim_produtos') }} as produtos
        on fct.produto_id = produtos.produto_id
    where produtos.produto_anp = 'GASOLINA'
    group by extract(year from fct.data_coleta)

)

select
    ano,
    preco_medio,
    postos,
    round(100.0 * (preco_medio / lag(preco_medio) over (order by ano) - 1), 1) as variacao_pct
from anual
order by ano
