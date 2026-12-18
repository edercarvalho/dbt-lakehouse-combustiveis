# 0008 — Orquestração com Dagster

**Status:** aceita · **Fase:** 6

## Contexto

Até aqui o pipeline era disparado à mão: `anp-ingest` e depois `dbt build`. Faltavam agendamento, dependência explícita entre ingestão e transformação, histórico de execuções e visibilidade do resultado dos testes por tabela.

## Decisão

Dagster com `dagster-dbt`, orientado a **assets**:

- A ingestão é um asset cuja chave é a da source do dbt (`anp/precos_revenda`, via `get_asset_key_for_source`). Assim, todos os modelos dbt aparecem automaticamente como dependentes dela no grafo, sem duplicar a linhagem.
- `@dbt_assets` transforma cada modelo, seed e snapshot em asset (15 no total) e cada teste em **asset check** (49), visíveis por tabela na UI.
- Job `pipeline_completo` (todos os assets) com agendamento **semanal** (segunda, 6h, America/Sao_Paulo). A ANP atualiza os arquivos do mês ao longo do mês; semanal mantém o dado fresco sem desperdício.
- A cada execução, a ingestão **reprocessa os 2 últimos meses com `--force`**, porque a ANP republica o mês corrente. Meses antigos não são baixados de novo.
- Caminhos absolutos para `LAKE_ROOT` e `DUCKDB_PATH`: o dbt roda com diretório de trabalho em `transform/`.
- O CI valida as definições do Dagster (`dagster definitions validate`) depois do `dbt build`.

## Alternativas consideradas

| Opção | Por que não |
|---|---|
| Airflow + Cosmos | Exige Docker/Postgres para rodar localmente; mais pesado para um projeto que precisa ser clonável. O modelo de tasks também é menos natural para dbt do que o de assets. |
| Cron + script | Sem linhagem, sem histórico, sem retentativa nem visibilidade dos testes. |
| Agendamento no GitHub Actions | Bom para CI, mas o site da ANP recusa clientes automatizados e o runner não guarda o lake entre execuções. |

## Validação

Execução real do job completo: ingestão de 10 e 11/2026 (4 arquivos reprocessados), 15 assets materializados, 49 checks avaliados, run com sucesso.

## Consequências

- `dagster dev` sobe a UI local com o grafo completo (ingestão → bronze → staging → marts) e o histórico de execuções.
- O schedule só dispara com o daemon do Dagster rodando (`dagster dev` ou implantação); em produção isso seria Dagster+ ou um daemon em servidor.
- O WARN conhecido do staging aparece como asset check com severidade de aviso, sem falhar o run.
