{#-
    Coletas com rótulos de bandeira padronizados pelo seed bandeiras_de_para.
    Sem isso, renomeações de rótulo da ANP (ex.: VIBRA ENERGIA -> VIBRA) apareceriam
    como trocas de bandeira no SCD2. Ephemeral: vira CTE nos modelos que o usam.
-#}
{{ config(materialized='ephemeral') }}

select
    coletas.* replace (coalesce(de_para.bandeira, coletas.bandeira) as bandeira)
from {{ ref('stg_anp__precos_revenda') }} as coletas
left join {{ ref('bandeiras_de_para') }} as de_para
    on coletas.bandeira = de_para.bandeira_anp
