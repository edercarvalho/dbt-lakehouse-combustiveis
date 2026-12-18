# dbt-lakehouse-combustiveis

Lakehouse local com **dbt + DuckDB + Parquet** sobre a série histórica de preços de combustíveis da ANP (~75 mil coletas por mês em postos de todo o Brasil).

O objetivo é demonstrar, num projeto que qualquer pessoa consegue clonar e rodar, as práticas que vagas de Analytics/Data Engineering com dbt pedem: modelagem em camadas, testes e contratos, incremental, snapshots, CI, documentação e orquestração. Cada decisão está registrada em [`docs/decisions`](docs/decisions).

## Arquitetura

```
 ANP (gov.br)                 landing                  bronze                         dbt (DuckDB)
 página da série  ──catálogo──► CSV original ──contrato──► Parquet (texto, Hive)  ──source externa──►  staging ─► intermediate ─► marts
 histórica         + download   + manifesto   de colunas    dataset=/ano=/mes=                     (views)     (fase 2)       (fase 2)
                    idempotente   SHA-256
```

| Camada | Onde | Conteúdo |
|---|---|---|
| landing | `data/lake/landing/anp/` | CSV exatamente como publicado + `_manifest.jsonl` |
| bronze | `data/lake/bronze/anp/precos_revenda/` | Parquet zstd, todas as colunas em texto, colunas de linhagem |
| staging | `stg_anp__precos_revenda` | tipagem, limpeza, chave substituta, testes de contrato |

### Carga atual (jan/2023 a nov/2026)

| Métrica | Valor |
|---|---|
| Arquivos da origem | 92 (gasolina/etanol e diesel/GNV, 46 meses cada; abr/2026 não publicado pela ANP) |
| Linhas no staging | 3,33 milhões |
| Landing (CSV) → bronze (Parquet zstd) | 543 MB → 55 MB |
| `dbt build` | 1 modelo, 16 testes: 16 PASS, 1 WARN (conflito de chave conhecido, ver [ADR 0003](docs/decisions/0003-bronze-texto-staging-tipado.md)) |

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

## Estrutura

```
ingestion/anp_ingest/   catálogo, download e conversão para bronze (Python + DuckDB)
transform/              projeto dbt
  models/staging/anp/   sources, modelo de staging e testes
  macros/               limpeza (formato BR) e generate_schema_name
tests/                  testes unitários da ingestão (pytest)
docs/decisions/         registros de decisão de arquitetura (ADRs)
docs/perguntas-de-entrevista.md
```

## Roadmap

- [x] **Fase 1 — Ingestão e staging:** catálogo resiliente, landing idempotente, bronze em Parquet, staging tipado e testado
- [ ] **Fase 2 — Intermediate e marts:** modelo dimensional (fato de preços, dimensões de posto, produto, localidade, data), materialização incremental
- [ ] **Fase 3 — Snapshots:** histórico SCD2 de postos (bandeira, endereço)
- [ ] **Fase 4 — Qualidade e CI:** testes unitários do dbt, contratos de modelo, source freshness, SQLFluff, pre-commit, slim CI
- [ ] **Fase 5 — Documentação e camada semântica:** dbt docs no GitHub Pages, métricas com MetricFlow, exposures
- [ ] **Fase 6 — Orquestração:** agendamento da ingestão e do dbt, observabilidade

## Dados

Fonte: [ANP — Série histórica de preços de combustíveis](https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/serie-historica-de-precos-de-combustiveis), dados abertos. Os dados não são versionados no repositório: a ingestão os baixa da origem.

---

Desenvolvido com assistência de IA (Claude). As decisões de arquitetura e seus trade-offs estão documentados em `docs/decisions`.
