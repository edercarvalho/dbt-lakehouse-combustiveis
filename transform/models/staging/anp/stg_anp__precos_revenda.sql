{#-
    Staging: uma linha por coleta de preço (posto × produto × dia).
    Só limpeza e tipagem 1:1 com a origem; nenhuma regra de negócio ou agregação aqui.
-#}
with source as (

    select * from {{ source('anp', 'precos_revenda') }}
    -- linhas totalmente vazias (";;;;...") existem em alguns CSVs da origem (ex.: diesel-gnv 2023-01)
    where coalesce(cnpj_da_revenda, produto, data_da_coleta, valor_de_venda) is not null

),

cleaned as (

    select
        lpad({{ only_digits('cnpj_da_revenda') }}, 14, '0')     as cnpj_revenda,
        {{ clean_text('revenda') }}                             as revenda_nome,
        {{ clean_text('bandeira') }}                            as bandeira,

        {{ clean_text('regiao_sigla') }}                        as regiao_sigla,
        {{ clean_text('estado_sigla') }}                        as uf,
        {{ clean_text('municipio') }}                           as municipio,
        {{ clean_text('bairro') }}                              as bairro,
        {{ clean_text('nome_da_rua') }}                         as logradouro,
        {{ clean_text('numero_rua') }}                          as numero,
        {{ clean_text('complemento') }}                         as complemento,
        lpad({{ only_digits('cep') }}, 8, '0')                  as cep,

        {{ clean_text('produto') }}                             as produto,
        case
            when unidade_de_medida ilike '%litro%' then 'litro'
            when unidade_de_medida ilike '%m%3%'
              or unidade_de_medida ilike '%m³%' then 'm3'
        end                                                     as unidade_medida,

        {{ br_date('data_da_coleta') }}                         as data_coleta,
        {{ br_decimal('valor_de_venda') }}                      as valor_venda,
        {{ br_decimal('valor_de_compra') }}                     as valor_compra,

        dataset                                                 as grupo_produto,
        cast(ano as integer)                                    as ano_referencia,
        cast(mes as integer)                                    as mes_referencia,
        _source_file                                            as arquivo_origem,
        _ingested_at                                            as ingerido_em

    from source

),

{#-
    Remove só duplicatas técnicas (linhas 100% idênticas, inclusive arquivo de origem).
    Mesma chave com valores diferentes NÃO é resolvida aqui: o teste unique falha e o
    conflito precisa de uma regra de negócio explícita.
-#}
deduplicated as (

    select distinct * from cleaned

)

select
    {{ dbt_utils.generate_surrogate_key(['cnpj_revenda', 'produto', 'data_coleta']) }} as coleta_id,
    *
from deduplicated
