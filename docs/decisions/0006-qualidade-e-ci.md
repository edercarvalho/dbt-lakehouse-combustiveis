# 0006 — Qualidade: testes em camadas, contratos, lint e CI

**Status:** aceita · **Fase:** 4

## Contexto

Até a fase 3, a qualidade dependia de rodar `dbt build` localmente sobre ~600 MB baixados da ANP. Faltavam: garantia automática em cada PR, testes da lógica (não só dos dados), proteção do formato entregue aos consumidores e padrão de estilo.

## Decisões

### Testes em quatro níveis

| Nível | Ferramenta | O que pega |
|---|---|---|
| Código Python | pytest | parsing do catálogo, contrato do CSV, idempotência da bronze |
| Lógica SQL | **unit tests do dbt** (1.8+) | regras com entradas controladas: formato BR no staging, média em conflitos, gaps-and-islands |
| Dados | data tests (genéricos, dbt_utils) | grão, integridade referencial, domínios, intervalos do SCD2 |
| Interface | **contratos** (`contract: enforced`) | tipo e constraints das colunas de `fct_precos_coletas`, `dim_produtos` e `mart_precos_mensais_uf` |

- Os unit tests usam entrada em SQL (`format: sql`): a source é externa (Parquet) e o dbt não consegue inferir os tipos dela, e os intermediates dependem de um modelo ephemeral.
- O contrato do fato exigiu tipar o preço como `decimal(10,3)`. Antes ele saía como `double` (resultado do `avg`), o que é errado para dinheiro.
- `produto_id` no fato continua como **teste**, não constraint: com produto novo na origem, o teste diz o que aconteceu; uma constraint abortaria a carga com uma mensagem genérica.

### Freshness

`loaded_at_field` usa a **data da coleta mais recente**, não a data de ingestão: o que importa é se o dado está atual, não se o job rodou. Limites: aviso com 45 dias, erro com 75 (a ANP publica mensalmente).

### CI sobre amostra versionada

- `tests/fixtures/lake`: ~8 mil linhas reais (~200 KB), geradas por `scripts/make_fixture.py`, cobrindo as trocas de rótulo de bandeira e o conflito de preço de Taubaté.
- O site da ANP recusa clientes automatizados e pode estar fora do ar; o CI não pode depender dele.
- O job `dbt-build` roda o build **duas vezes**: a segunda exercita o caminho incremental.

### Slim CI

Em PRs, o job `dbt-slim` gera o manifest da branch base e constrói `+state:modified+`. Os ancestrais (`+` à esquerda) entram porque o banco do CI começa vazio; num warehouse persistente, o padrão seria `state:modified+ --defer` apontando para produção.

### Lint

- **SQLFluff** (dialeto duckdb, templater jinja com stubs do dbt_utils em `.sqlfluff_libs`). O templater `dbt` foi descartado: exige conexão e compilação completas a cada lint e costuma atrasar em relação às versões novas do dbt.
- Regras desligadas, com motivo, no `.sqlfluff`: `select *` nos CTEs de importação, ordem de colunas por leitura de negócio, nomes de domínio como `mes` e `data`.
- **Ruff** para Python (lint + format).
- **pre-commit** roda os dois localmente, com as versões do `uv.lock`.

## Consequências

- Cada PR mostra lint, pytest, build completo e slim CI em cerca de 2 minutos.
- A amostra do CI não pega problemas que só aparecem em volume (ex.: performance). Isso continua sendo papel da execução completa local ou orquestrada (fase 6).
