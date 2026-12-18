# 0001 — dbt + DuckDB sobre Parquet como lakehouse local

**Status:** aceita · **Fase:** 1

## Contexto

O projeto precisa demonstrar práticas de engenharia analítica (modelagem em camadas, testes, CI) sobre um volume realista (milhões de linhas), sem depender de conta em nuvem paga para quem clonar o repositório.

## Decisão

- **Armazenamento:** arquivos Parquet particionados no padrão Hive (`dataset=/ano=/mes=`), compressão zstd.
- **Motor:** DuckDB, embarcado, lendo o Parquet diretamente (`read_parquet` com `hive_partitioning`).
- **Transformação:** dbt-core com o adapter dbt-duckdb. A bronze é declarada como *source* externa (`external_location`), sem cópia para dentro do banco.

## Alternativas consideradas

| Opção | Por que não agora |
|---|---|
| BigQuery / Snowflake | Exigem conta e credenciais; quem clona não consegue rodar. O perfil pode ser adicionado depois sem mudar os modelos (SQL majoritariamente portável). |
| Spark local + Delta | Muito mais pesado para o volume (~3,5 mi linhas); a demonstração de dbt ficaria em segundo plano. |
| Postgres | Exigiria ingestão para dentro do banco, perdendo a separação storage/compute típica de lakehouse. |

## Consequências

- Roda em qualquer máquina com Python (`uv sync`) e no CI gratuito.
- Concorrência de escrita do DuckDB é limitada (um processo escritor por arquivo) — aceitável para batch.
- Sem formato de tabela transacional (Iceberg/Delta) por enquanto: reprocessamento é por sobrescrita de partição, garantida pela ingestão.
