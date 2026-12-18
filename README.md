# dbt-lakehouse-combustiveis

[![ci](https://github.com/edercarvalho/dbt-lakehouse-combustiveis/actions/workflows/ci.yml/badge.svg)](https://github.com/edercarvalho/dbt-lakehouse-combustiveis/actions/workflows/ci.yml)

Lakehouse local com **dbt + DuckDB + Parquet** sobre a série histórica de preços de combustíveis da ANP (~75 mil coletas por mês em postos de todo o Brasil).

📚 **Documentação do dbt (linhagem, colunas, testes):** https://edercarvalho.github.io/dbt-lakehouse-combustiveis/

O objetivo é demonstrar, num projeto que qualquer pessoa consegue clonar e rodar, as práticas que vagas de Analytics/Data Engineering com dbt pedem: modelagem em camadas, testes e contratos, incremental, snapshots, CI, documentação e orquestração. Cada decisão está registrada em [`docs/decisions`](docs/decisions).

## Arquitetura

```
 ANP (gov.br)                 landing                  bronze                         dbt (DuckDB)
 página da série  ──catálogo──► CSV original ──contrato──► Parquet (texto, Hive)  ──source externa──►  staging ─► intermediate ─► marts
 histórica         + download   + manifesto   de colunas    dataset=/ano=/mes=                     (views)   (conflitos)   (estrela)
                    idempotente   SHA-256
```

| Camada | Onde | Conteúdo |
|---|---|---|
| landing | `data/lake/landing/anp/` | CSV exatamente como publicado + `_manifest.jsonl` |
| bronze | `data/lake/bronze/anp/precos_revenda/` | Parquet zstd, todas as colunas em texto, colunas de linhagem |
| staging | `stg_anp__precos_revenda` | tipagem, limpeza, chave substituta, testes de contrato |
| seeds | `produtos`, `unidades_federativas`, `bandeiras_de_para` | de-paras e dados de referência versionados em CSV |
| intermediate | `int_coletas__conflitos_resolvidos` | uma linha por coleta; conflitos de preço resolvidos e sinalizados |
| marts/core | `fct_precos_coletas`, `dim_postos`, `dim_postos_historico`, `dim_produtos`, `dim_datas` | esquema estrela; fato **incremental** com janela de 35 dias; postos em **SCD2** |
| snapshots | `snap_postos` | snapshot `check` do dbt para capturar mudanças futuras dos postos |
| marts/analytics | `mart_precos_mensais_uf` | preço médio/mediano/mín/máx por mês × UF × produto, com variação mensal |

### Carga atual (jan/2023 a nov/2026)

| Métrica | Valor |
|---|---|
| Arquivos da origem | 92 (gasolina/etanol e diesel/GNV, 46 meses cada; abr/2026 não publicado pela ANP) |
| Coletas no fato | 3,33 milhões, de 14,3 mil postos |
| Landing (CSV) → bronze (Parquet zstd) | 543 MB → 55 MB |
| Histórico de postos | 17,4 mil versões; 1.719 postos trocaram de bandeira desde 2023 |
| `dbt build` | 11 modelos, 3 seeds, 1 snapshot, 49 data tests, 3 unit tests e constraints de contrato: tudo passa, com 1 WARN (conflito de chave da origem, tratado no intermediate — ver [ADR 0003](docs/decisions/0003-bronze-texto-staging-tipado.md) e [ADR 0004](docs/decisions/0004-modelagem-dimensional-incremental.md)) |
| Incremental | reexecução reprocessa ~94 mil linhas (janela de 35 dias) em vez de 3,3 milhões; resultado idêntico ao full refresh |

### Exemplo: gasolina comum no Brasil

Gerado por [`analyses/gasolina_media_anual_brasil.sql`](transform/analyses/gasolina_media_anual_brasil.sql) (registrado como *exposure* no dbt).

| Ano | Preço médio (R$/l) | Postos pesquisados | Variação |
|---|---|---|---|
| 2023 | 5,53 | 10.027 | — |
| 2024 | 5,93 | 10.992 | +7,2% |
| 2025 | 6,25 | 8.635 | +5,4% |
| 2026 (até nov) | 6,54 | 8.288 | +4,6% |

## Camada semântica

Métricas definidas uma vez em [`models/semantic/precos.yml`](transform/models/semantic/precos.yml) (MetricFlow): `preco_medio`, `preco_mediano`, `coletas`, `postos_pesquisados`, `taxa_conflito_preco` e `variacao_preco_medio_mensal`.

```bash
cd transform
PYTHONUTF8=1 DBT_PROFILES_DIR=. LAKE_ROOT=../data/lake DUCKDB_PATH=../data/warehouse/dev.duckdb \
  uv run mf query --metrics preco_medio,variacao_preco_medio_mensal \
  --group-by metric_time__month,produto__produto_nome \
  --where "{{ Dimension('produto__produto_nome') }} = 'Gasolina comum'" --start-time 2026-07-01
```

```
metric_time__month   produto__produto_nome   preco_medio   variacao_preco_medio_mensal
2026-07-01           Gasolina comum              6.61793                    -0.00582183
2026-08-01           Gasolina comum              6.56829                    -0.00750209
2026-09-01           Gasolina comum              6.55781                    -0.00159503
2026-10-01           Gasolina comum              6.53713                    -0.00315314
2026-11-01           Gasolina comum              6.49963                    -0.00573616
```

## Orquestração

[Dagster](orchestration/lakehouse_orchestration/definitions.py) com `dagster-dbt`: a ingestão é um asset ligado à source do dbt, cada modelo é um asset e cada teste um *asset check*. O job `pipeline_completo` roda toda segunda às 6h e reprocessa os 2 últimos meses (a ANP republica o mês corrente).

```bash
uv run dagster dev                                  # UI em http://localhost:3000 (grafo, execuções, checks)
uv run dagster job execute -m lakehouse_orchestration.definitions -j pipeline_completo
```

## Como executar

Requer [uv](https://docs.astral.sh/uv/). Comandos a partir da raiz do repositório:

```bash
uv sync
uv run pytest -q                                  # testes da ingestão

uv run anp-ingest --since 2023-01                 # baixa e carrega a bronze (~600 MB)
uv run anp-ingest --dry-run                       # só lista o catálogo

export DBT_PROJECT_DIR=transform DBT_PROFILES_DIR=transform
uv run dbt deps
uv run dbt build                                  # modelos + testes (target dev)
DBT_TARGET=prod uv run dbt build                  # schemas de produção
```

No PowerShell, troque `export` por `$env:DBT_PROJECT_DIR="transform"; $env:DBT_PROFILES_DIR="transform"`.

## Qualidade

| Camada de garantia | Onde |
|---|---|
| Testes Python (pytest) | `tests/` — catálogo, contrato do CSV, bronze idempotente |
| Unit tests do dbt | `_*unit_tests.yml` — formato BR, conflito de preço, gaps-and-islands |
| Data tests | grão, relacionamentos, domínios, intervalos do SCD2 (`mutually_exclusive_ranges`) |
| Contratos | `fct_precos_coletas`, `dim_produtos`, `mart_precos_mensais_uf` (tipos + constraints) |
| Freshness | `dbt source freshness` — idade da coleta mais recente (aviso 45 d, erro 75 d) |
| Lint | SQLFluff (SQL) e Ruff (Python), via pre-commit |
| CI | lint, pytest, `dbt build` 2× sobre amostra real versionada e slim CI nos PRs |
| Docs | `dbt docs` publicado no GitHub Pages a cada merge na `main` |

Para desenvolver: `uv run pre-commit install`.

## Estrutura

```
ingestion/anp_ingest/   catálogo, download e conversão para bronze (Python + DuckDB)
orchestration/          definições do Dagster (assets, job, schedule)
transform/              projeto dbt
  models/staging/anp/   sources, modelo de staging e testes
  models/intermediate/  regras de negócio (resolução de conflitos)
  models/marts/         esquema estrela (core) e agregados para BI (analytics)
  models/semantic/      semantic models e métricas (MetricFlow)
  seeds/                dados de referência versionados
  analyses/             consultas de exemplo
  macros/               limpeza (formato BR) e generate_schema_name
tests/                  testes unitários da ingestão (pytest) e amostra de dados do CI
scripts/                geração da amostra do CI
.github/workflows/      CI
docs/decisions/         registros de decisão de arquitetura (ADRs)
docs/perguntas-de-entrevista.md
```

## Roadmap

- [x] **Fase 1 — Ingestão e staging:** catálogo resiliente, landing idempotente, bronze em Parquet, staging tipado e testado
- [x] **Fase 2 — Intermediate e marts:** esquema estrela (fato de preços, dimensões de posto, produto e data), seeds, fato incremental com janela de reprocessamento, mart mensal
- [x] **Fase 3 — SCD2:** histórico de postos reconstruído com gaps-and-islands + snapshot do dbt; de-para de rótulos de bandeira
- [x] **Fase 4 — Qualidade e CI:** unit tests do dbt, contratos de modelo, source freshness, SQLFluff, Ruff, pre-commit, CI com slim CI
- [x] **Fase 5 — Documentação e camada semântica:** dbt docs no GitHub Pages, métricas com MetricFlow (ratio e derived com offset), time spine, exposure
- [x] **Fase 6 — Orquestração:** Dagster com assets dbt, testes como asset checks, schedule semanal, validação no CI

## Dados

Fonte: [ANP — Série histórica de preços de combustíveis](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis), dados abertos. Os dados não são versionados no repositório: a ingestão os baixa da origem.

---

Desenvolvido com assistência de IA (Claude). As decisões de arquitetura e seus trade-offs estão documentados em `docs/decisions`.
