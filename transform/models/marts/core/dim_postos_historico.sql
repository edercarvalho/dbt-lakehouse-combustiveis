{#-
    Dimensão de postos SCD tipo 2: uma linha por versão (nome, bandeira, município, UF).
    Intervalo semiaberto [valido_de, valido_ate); a versão atual tem valido_ate = 9999-12-31.
-#}
select
    versoes.posto_versao_id,
    {{ dbt_utils.generate_surrogate_key(['versoes.cnpj_revenda']) }} as posto_id,
    versoes.cnpj_revenda,
    versoes.versao,
    versoes.revenda_nome,
    versoes.bandeira,
    versoes.municipio,
    versoes.uf,
    uf.regiao_nome,
    versoes.valido_de,
    versoes.valido_ate,
    versoes.ultima_observacao,
    versoes.versao_atual
from {{ ref('int_postos__versoes') }} as versoes
left join {{ ref('unidades_federativas') }} as uf
    on versoes.uf = uf.uf
