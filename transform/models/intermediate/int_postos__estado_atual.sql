{#-
    Estado atual de cada posto: atributos da coleta mais recente por CNPJ.
    Alimenta dim_postos (SCD1) e o snapshot snap_postos (captura de mudanças daqui em diante).
-#}
with coletas as (

    select * from {{ ref('int_coletas__padronizadas') }}

)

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
