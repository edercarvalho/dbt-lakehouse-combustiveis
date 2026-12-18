{#-
    Fato de preços no grão da coleta (posto × produto × dia).

    Incremental com janela de reprocessamento: a cada execução, reprocessa os últimos
    `lookback_dias` (padrão 35) a partir da maior data já carregada. Isso cobre o mês
    corrente sendo republicado pela ANP e correções tardias, sem reprocessar 3+ milhões
    de linhas. delete+insert pela chave garante idempotência. Ver ADR 0004.
-#}
{{
    config(
        materialized='incremental',
        unique_key='coleta_id',
        incremental_strategy='delete+insert',
        on_schema_change='append_new_columns'
    )
}}

with coletas as (

    select * from {{ ref('int_coletas__conflitos_resolvidos') }}
    {% if is_incremental() %}
        where data_coleta >= (
            select max(carregado.data_coleta) - interval '{{ var("lookback_dias", 35) }} days'
            from {{ this }} as carregado
        )
    {% endif %}

)

select
    coletas.coleta_id,
    {{ dbt_utils.generate_surrogate_key(['coletas.cnpj_revenda']) }} as posto_id,
    produtos.produto_id,
    coletas.data_coleta,
    coletas.valor_venda,
    coletas.unidade_medida,
    coletas.tem_conflito_preco,
    coletas.qtd_registros_origem,
    -- atributos do posto no dia da coleta (a dimensão guarda só o estado atual)
    coletas.uf,
    coletas.bandeira                                                 as bandeira_na_coleta,
    coletas.arquivo_origem,
    current_timestamp                                                as carregado_em
from coletas
-- left join + teste not_null em produto_id: produto novo na origem falha o teste em vez de sumir
left join {{ ref('dim_produtos') }} as produtos
    on coletas.produto = produtos.produto_anp
