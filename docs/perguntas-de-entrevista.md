# Perguntas de entrevista por fase

Perguntas que um entrevistador provavelmente faria sobre este projeto, com os pontos que uma boa resposta deveria cobrir. Tente responder com suas palavras antes de ler os pontos.

## Fase 1 — Ingestão e staging

**1. Por que a camada bronze guarda tudo como texto?**
- Fidelidade à origem: dá para auditar e reprocessar sem baixar de novo.
- Conversão de tipo é regra de negócio (formato BR de número e data): fica versionada e testada no dbt.
- Erro de conversão vira nulo detectado por teste, não uma exceção no meio da carga nem um dado perdido em silêncio.

**2. Como a ingestão lida com a origem mudando o nome dos arquivos?**
- Descoberta pelo catálogo (links da página), não por URL montada.
- Regras de interpretação testadas com nomes reais; falha explícita em ambiguidade; aviso em lacunas.

**3. O que acontece se a ANP adicionar uma coluna no CSV?**
- O cabeçalho é validado contra o contrato (`EXPECTED_COLUMNS`); a ingestão daquele arquivo falha com mensagem clara e os demais seguem.
- Decisão consciente: preferir parar a carregar dado com semântica desconhecida. Evolução seria aceitar colunas novas como opcionais (*schema evolution*) com alerta.

**4. Rodar a ingestão duas vezes duplica dados?**
- Não. Landing só baixa o que falta; a bronze grava um arquivo por partição (dataset/ano/mês) e reprocessar sobrescreve aquela partição. Escrita atômica (`.tmp` + rename) evita arquivo pela metade.

**5. Por que o staging é view e não tabela?**
- Staging é transformação leve 1:1; view não ocupa espaço e sempre reflete a bronze.
- Custo de recomputar é baixo no DuckDB lendo Parquet; os modelos consumidos por BI serão materializados (tabela/incremental) nos marts.

**6. Como você definiu o grão e a chave do staging? Como garante que está certo?**
- Grão: CNPJ × produto × data de coleta (verificado no perfilamento: sem duplicatas).
- `coleta_id` = hash do grão via `dbt_utils.generate_surrogate_key`; testes `unique` e `not_null` garantem o grão a cada execução.

**7. Por que sobrescrever `generate_schema_name`?**
- Por padrão, o dbt concatena `target.schema` + schema customizado (`main_staging`) em todo ambiente.
- Em prod quero schemas limpos (`staging`, `marts`); em dev, prefixados (`dev_staging`) para não colidir com prod.

**8. Que testes existem e por que alguns são `warn`?**
- `error`: violações de contrato (chave, UF/região/produto válidos, preço positivo) — dado errado não deve seguir.
- `warn`: sinais de qualidade que não invalidam o dado (CEP malformado, preço acima de R$ 20) — viram alerta para investigação.

**9. Me conta um problema de qualidade de dados que você encontrou neste projeto.**
- Na primeira carga, os testes `not_null` falharam com 1.477 linhas e o `unique` com 3 chaves.
- Investigação: as 1.477 eram linhas vazias (`;;;;`) num único arquivo da origem (diesel-gnv 01/2023); como todas geravam o mesmo hash, também apareciam como chave duplicada. As outras 2 chaves eram linhas 100% idênticas.
- Decisão: descartar linhas vazias e duplicatas idênticas no staging (artefatos técnicos), mas **não** resolver silenciosamente chave igual com valores diferentes — isso continua quebrando o teste, porque é regra de negócio.
- Lição: o teste de grão (`unique`) é o que mais pega problema real; sem ele, a duplicidade iria inflar médias de preço nos marts.

**10. Se isso fosse para BigQuery ou Snowflake, o que mudaria?**
- Novo output no `profiles.yml` com credenciais via `env_var`; a source externa viraria tabela externa (BigQuery external table / Snowflake stage).
- Funções específicas do DuckDB nas macros (`try_strptime`, `regexp_replace` com flag) precisariam de versões por adapter — padrão `adapter.dispatch`.
