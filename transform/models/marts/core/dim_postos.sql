{#-
    Dimensão de postos (SCD tipo 1): atributos da coleta mais recente de cada CNPJ.
    O histórico de mudanças (bandeira, endereço) fica para o SCD tipo 2 da fase 3.
-#}
with coletas as (

    select * from {{ ref('stg_anp__precos_revenda') }}

),

atual as (

    select
        cnpj_revenda,
        arg_max(revenda_nome, data_coleta)  as revenda_nome,
        arg_max(bandeira, data_coleta)      as bandeira,
        arg_max(logradouro, data_coleta)    as logradouro,
        arg_max(numero, data_coleta)        as numero,
        arg_max(bairro, data_coleta)        as bairro,
        arg_max(cep, data_coleta)           as cep,
        arg_max(municipio, data_coleta)     as municipio,
        arg_max(uf, data_coleta)            as uf,
        min(data_coleta)                    as primeira_coleta,
        max(data_coleta)                    as ultima_coleta,
        count(*)                            as qtd_coletas
    from coletas
    group by cnpj_revenda

)

select
    {{ dbt_utils.generate_surrogate_key(['atual.cnpj_revenda']) }} as posto_id,
    atual.*,
    uf.uf_nome,
    uf.regiao_sigla,
    uf.regiao_nome
from atual
left join {{ ref('unidades_federativas') }} as uf
    on atual.uf = uf.uf
