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

## Fase 2 — Intermediate, marts e incremental

**1. Por que existe uma camada intermediate entre staging e marts?**
- Staging é 1:1 com a origem; regras de negócio (aqui, resolver conflito de preço) não pertencem a ele.
- O intermediate isola a regra num lugar só: fato, marts e análises herdam a mesma decisão.

**2. Como você resolveu duas linhas com preços diferentes para a mesma coleta? Por que assim?**
- Média + flag `tem_conflito_preco` + `qtd_registros_origem`.
- "Último registro" seria arbitrário (sem hora nem ordem confiável); descartar perderia dado válido.
- A flag deixa o consumidor decidir; o teste `unique` no intermediate agora é sem tolerância.

**3. Explique a estratégia incremental do fato.**
- `delete+insert` por `coleta_id`, filtrando `data_coleta >= max(data_coleta) - 35 dias`.
- Janela cobre republicação do mês corrente e correções tardias; delete+insert torna a reexecução idempotente.
- Validado: execução incremental = 93,9 mil linhas; resultado idêntico ao full refresh.

**4. Quando você usaria `merge`, `append` ou `delete+insert`?**
- `append`: eventos imutáveis, sem correção (logs). Barato, mas duplica se reexecutar.
- `merge`: atualizações pontuais por chave em warehouses que otimizam MERGE (Snowflake, BigQuery, Databricks).
- `delete+insert`: reprocessar blocos inteiros (janelas/partições); simples e previsível no DuckDB.

**5. O que acontece se a ANP corrigir um preço de 3 meses atrás?**
- Fora da janela: não é capturado no incremental. Opções: `--full-refresh` periódico (barato aqui), aumentar a janela, ou detectar arquivos alterados pelo SHA-256 do manifesto e reprocessar só aqueles meses.

**6. Por que `dim_postos` é SCD1 e como você não perde o histórico?**
- Fase 2 entrega o estado atual; o fato guarda `bandeira_na_coleta` e `uf` (atributos degenerados) para análises históricas.
- SCD2 completo vem na fase 3.

**7. Por que o join com `dim_produtos` é left e não inner?**
- Inner join faria um produto novo na origem sumir em silêncio. Com left join, `produto_id` fica nulo e o teste `not_null` falha, forçando atualizar o seed.

**8. Por que usar seeds aqui? Quando não usar?**
- Dados de referência pequenos, estáveis e decididos pelo negócio (de-para de produtos, UFs): versionados e revisados por PR.
- Não usar para dados grandes ou que mudam com frequência; isso é source.

## Fase 3 — SCD tipo 2

**1. Qual a diferença entre SCD tipo 1 e tipo 2? Onde cada um aparece aqui?**
- Tipo 1 sobrescreve (só estado atual): `dim_postos`.
- Tipo 2 guarda versões com intervalo de validade: `dim_postos_historico` e `snap_postos`.

**2. Por que não usar só o snapshot do dbt?**
- Snapshot compara o estado a cada execução; só enxerga mudanças dali para frente.
- Com histórico datado já disponível, dá para reconstruir o passado com gaps-and-islands. Snapshot fica para capturar o futuro.

**3. Explique gaps-and-islands.**
- Ordena as observações por data; `lag()` compara cada uma com a anterior; onde mudou, marca 1.
- Soma acumulada dessas marcas = identificador da "ilha" (versão). Agrupa por ilha para pegar início e fim.

**4. Como você testa um SCD2?**
- `dbt_utils.mutually_exclusive_ranges` por posto: intervalos não se sobrepõem e não têm buracos.
- Exatamente uma versão atual por posto (`unique` com `where: versao_atual`).
- Chave da versão única (hash de CNPJ + número da versão).

**5. Por que intervalo semiaberto e 9999-12-31 na versão atual?**
- `[valido_de, valido_ate)` evita que uma data caia em duas versões; o join fica `data >= valido_de and data < valido_ate`.
- Data-sentinela em vez de nulo simplifica o join (sem `coalesce`) e o teste de intervalos.

**6. Que problema de dados o SCD2 revelou?**
- As "trocas" mais comuns eram a ANP renomeando rótulos (VIBRA ENERGIA → VIBRA, ALESAT → ALE): o rótulo antigo some e o novo surge no dia útil seguinte, com 94% e 74% dos mesmos CNPJs.
- Padronizei via seed só os casos comprovados; trocas incertas (TOTALENERGIES → NEXTA) ficaram como reais. Postos com troca: 3.515 → 1.719.

**7. Snapshot `check` ou `timestamp`?**
- `timestamp` precisa de uma coluna confiável de atualização na origem; aqui não existe.
- `check` compara as colunas escolhidas; mais caro, mas correto para este caso.

## Fase 4 — Qualidade e CI

**1. Qual a diferença entre data test e unit test no dbt?**
- Data test valida o dado produzido (grão, nulos, relacionamentos) depois que o modelo roda.
- Unit test valida a lógica com entradas fixas e saída esperada, sem depender do dado real. Ex.: a regra de média em conflitos e o gaps-and-islands.

**2. O que é um contrato de modelo e por que usar?**
- `contract: enforced` obriga o modelo a entregar exatamente as colunas e tipos declarados, com constraints. A falha acontece antes de materializar.
- Protege consumidores (BI, outras equipes) de mudanças acidentais. Aqui o contrato revelou que o preço saía como `double` e forçou `decimal(10,3)`.

**3. Teste ou constraint: como decidir?**
- Constraint: invariantes que nunca podem ser violadas e que o banco verifica barato (`not_null`, `primary_key`, `check valor > 0`).
- Teste: regras em que a falha precisa de diagnóstico ou tolerância (`produto_id` nulo = falta de-para; unicidade com `warn_if`/`error_if`).

**4. Como o seu CI testa dbt sem acesso ao dado real?**
- Amostra real e pequena versionada no repositório, gerada por script e escolhida para cobrir os casos difíceis.
- Build rodado duas vezes para exercitar o incremental.

**5. O que é slim CI? Como fez aqui e como seria em produção?**
- Construir só o que mudou (`state:modified+`), comparando com o manifest da base.
- Aqui inclui os ancestrais (`+state:modified+`) porque o banco do CI começa vazio. Em produção: `--defer --state` lendo os pais direto do ambiente de produção, sem reconstruí-los.

**6. Freshness da source mede o quê?**
- Aqui, a idade da coleta mais recente (`loaded_at_field` sobre a data de coleta), e não quando o job rodou. Job verde com dado velho continua sendo problema.

**7. Por que lint de SQL?**
- Padroniza estilo para revisão de código (diffs menores, leitura previsível) e pega erros simples, como referências ambíguas.
- Regras desligadas são decisões documentadas, não silêncio.

## Fase 5 — Documentação e camada semântica

**1. O que é a camada semântica e que problema resolve?**
- Define métricas (cálculo, agregação, dimensões válidas) uma vez, em YAML versionado; consumidores pedem "preço médio por mês e produto" sem reescrever SQL.
- Evita que cada painel tenha sua própria definição de "preço médio".

**2. Diferença entre semantic model, measure e metric?**
- Semantic model: mapeia uma tabela (entidades, dimensões, medidas).
- Measure: agregação básica de uma coluna (`average`, `count_distinct`...).
- Metric: o que o usuário consulta — simple (uma medida), ratio, derived (expressão entre métricas, ex.: variação com `offset_window`), cumulative, conversion.

**3. Por que manter um mart agregado se existe a camada semântica?**
- Mart físico: painel conhecido, consulta barata e estável.
- Métricas: perguntas ad hoc em qualquer recorte com a mesma definição. Os dois convivem.

**4. Para que serve o time spine?**
- Calendário completo que o MetricFlow usa para granularidades (mês, ano), offsets (mês anterior) e para não "pular" períodos sem dados. Aqui é a própria `dim_datas`.

**5. O que é uma exposure e quando criar?**
- Declara um consumidor real de modelos (painel, análise, aplicação) na linhagem; mostra o impacto de mudar um modelo.
- Só para consumidores que existem; exposure fictícia é ruído.

**6. Como a documentação chega a quem não roda o projeto?**
- CI gera `dbt docs generate --static` sobre a amostra e publica no GitHub Pages a cada merge na `main`.

## Fase 6 — Orquestração

**1. Por que Dagster e não Airflow?**
- Dagster é orientado a assets (tabelas), o que casa com dbt: cada modelo vira um asset e cada teste um check, com linhagem nativa.
- Roda localmente com `pip`/`uv`, sem Docker. Airflow (com Cosmos para dbt) é mais comum no mercado e eu saberia usar, mas é mais pesado para um projeto que precisa ser clonável.

**2. Como a ingestão se conecta ao dbt no grafo?**
- O asset de ingestão usa a mesma chave da source do dbt (`get_asset_key_for_source`). O Dagster entende que todos os modelos que leem a source dependem dele.

**3. Como você trata dados republicados pela origem?**
- A cada execução, reprocessa os 2 últimos meses com `--force`; no dbt, o fato incremental tem janela de 35 dias. As duas janelas se cobrem.

**4. Por que agendamento semanal?**
- A ANP atualiza os arquivos do mês ao longo do mês. Diário desperdiçaria execuções; mensal deixaria o dado defasado. A freshness da source (45/75 dias) alerta se algo parar.

**5. Como você sabe se uma execução deu certo além de "o job ficou verde"?**
- Testes do dbt como asset checks por tabela; freshness da source; o WARN conhecido aparece como aviso, não como falha.
- Em produção: alerta em falha de run e em check com erro (Slack/e-mail), e monitoramento do tempo de execução.

**6. Como isso iria para produção?**
- Dagster+ (ou daemon em servidor) para o schedule; DuckDB trocado por warehouse (perfil novo no dbt) ou DuckDB/MotherDuck; lake em object storage (S3/GCS) no lugar de `data/lake`.
