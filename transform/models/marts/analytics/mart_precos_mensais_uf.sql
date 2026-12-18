{#- Preço por mês, UF e produto, com variação sobre o mês anterior. Pronto para BI. -#}
with precos as (

    select
        date_trunc('month', fct.data_coleta)::date as mes,
        fct.uf,
        fct.produto_id,
        fct.posto_id,
        fct.valor_venda
    from {{ ref('fct_precos_coletas') }} as fct

),

agregado as (

    select
        mes,
        uf,
        produto_id,
        count(*)                                   as qtd_coletas,
        count(distinct posto_id)                   as qtd_postos,
        (avg(valor_venda))::decimal(10, 3)         as preco_medio,
        (median(valor_venda))::decimal(10, 3)      as preco_mediano,
        min(valor_venda)                           as preco_minimo,
        max(valor_venda)                           as preco_maximo,
        (stddev_samp(valor_venda))::decimal(10, 3) as preco_desvio_padrao
    from precos
    group by mes, uf, produto_id

)

select
    agregado.mes,
    agregado.uf,
    uf.uf_nome,
    uf.regiao_nome,
    produtos.produto_nome,
    produtos.combustivel,
    produtos.unidade_medida,
    agregado.qtd_coletas,
    agregado.qtd_postos,
    agregado.preco_medio,
    agregado.preco_mediano,
    agregado.preco_minimo,
    agregado.preco_maximo,
    agregado.preco_desvio_padrao,
    (
        100.0 * (agregado.preco_medio / lag(agregado.preco_medio) over janela - 1)
    )::decimal(8, 2) as variacao_pct_mes_anterior
from agregado
inner join {{ ref('dim_produtos') }} as produtos
    on agregado.produto_id = produtos.produto_id
left join {{ ref('unidades_federativas') }} as uf
    on agregado.uf = uf.uf
window janela as (partition by agregado.uf, agregado.produto_id order by agregado.mes)
