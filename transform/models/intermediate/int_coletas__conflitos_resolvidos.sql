{#-
    Resolve o grão: exatamente uma linha por coleta (posto × produto × dia).

    Regra para conflitos (mesma coleta com preços diferentes na origem):
    usa a média dos preços informados e marca a linha com tem_conflito_preco.
    Média em vez de "o último" porque a origem não traz hora nem ordem confiável. Ver ADR 0004.
-#}
with coletas as (

    select * from {{ ref('int_coletas__padronizadas') }}

)

select
    coleta_id,
    cnpj_revenda,
    produto,
    data_coleta,
    unidade_medida,
    cast(avg(valor_venda) as decimal(10, 3)) as valor_venda,  -- avg devolve double; dinheiro é decimal
    count(*) > 1                             as tem_conflito_preco,
    count(*)                                 as qtd_registros_origem,
    -- atributos descritivos do posto no momento da coleta
    any_value(uf)                            as uf,
    any_value(municipio)                     as municipio,
    any_value(bandeira)                      as bandeira,
    max(arquivo_origem)                      as arquivo_origem,
    max(ingerido_em)                         as ingerido_em
from coletas
group by coleta_id, cnpj_revenda, produto, data_coleta, unidade_medida
