{#-
    Dimensão de postos (SCD tipo 1): estado atual de cada CNPJ.
    Para análises no tempo, use dim_postos_historico (SCD tipo 2).
-#}
select
    {{ dbt_utils.generate_surrogate_key(['atual.cnpj_revenda']) }} as posto_id,
    atual.*,
    uf.uf_nome,
    uf.regiao_sigla,
    uf.regiao_nome
from {{ ref('int_postos__estado_atual') }} as atual
left join {{ ref('unidades_federativas') }} as uf
    on atual.uf = uf.uf
