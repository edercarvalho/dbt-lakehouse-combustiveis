{#-
    SCD tipo 2 reconstruído a partir das observações (gaps-and-islands).

    1. diario:   um conjunto de atributos por posto e dia de coleta;
    2. marcado:  sinaliza os dias em que algum atributo mudou em relação à coleta anterior;
    3. ilhas:    soma acumulada das mudanças = número da versão;
    4. versoes:  uma linha por versão, válida de [valido_de, valido_ate).

    Diferente do snapshot (que só enxerga mudanças a partir da primeira execução), isto
    recupera o histórico de toda a série já carregada. Ver ADR 0005.
-#}
with coletas as (

    select * from {{ ref('int_coletas__padronizadas') }}

),

diario as (

    select
        cnpj_revenda,
        data_coleta,
        -- min() sobre o struct escolhe um conjunto determinístico se o mesmo dia tiver divergências
        min(struct_pack(
            revenda_nome := revenda_nome,
            bandeira     := bandeira,
            municipio    := municipio,
            uf           := uf
        )) as atributos
    from coletas
    group by cnpj_revenda, data_coleta

),

marcado as (

    select
        *,
        atributos is distinct from lag(atributos) over (
            partition by cnpj_revenda order by data_coleta
        ) as mudou
    from diario

),

ilhas as (

    select
        *,
        sum(case when mudou then 1 else 0 end) over (
            partition by cnpj_revenda order by data_coleta
            rows between unbounded preceding and current row
        ) as versao
    from marcado

),

versoes as (

    select
        cnpj_revenda,
        versao,
        any_value(atributos)    as atributos,
        min(data_coleta)        as valido_de,
        max(data_coleta)        as ultima_observacao
    from ilhas
    group by cnpj_revenda, versao

)

select
    {{ dbt_utils.generate_surrogate_key(['cnpj_revenda', 'versao']) }} as posto_versao_id,
    cnpj_revenda,
    versao,
    atributos.revenda_nome,
    atributos.bandeira,
    atributos.municipio,
    atributos.uf,
    valido_de,
    coalesce(
        lead(valido_de) over (partition by cnpj_revenda order by versao),
        date '9999-12-31'
    )                                                       as valido_ate,
    ultima_observacao,
    lead(valido_de) over (partition by cnpj_revenda order by versao) is null as versao_atual
from versoes
