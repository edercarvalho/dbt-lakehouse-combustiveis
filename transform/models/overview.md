{% docs __overview__ %}
# Lakehouse de preços de combustíveis (ANP)

Documentação gerada pelo dbt para o projeto
[dbt-lakehouse-combustiveis](https://github.com/edercarvalho/dbt-lakehouse-combustiveis).

**Fluxo:** página da ANP → landing (CSV) → bronze (Parquet) → `staging` → `intermediate` → `marts`.

| Camada | O que procurar |
|---|---|
| `stg_anp__precos_revenda` | tipagem do formato brasileiro e testes de contrato da origem |
| `int_coletas__conflitos_resolvidos` | regra para preços conflitantes da origem |
| `int_postos__versoes` | SCD2 reconstruído com gaps-and-islands |
| `fct_precos_coletas` | fato incremental com contrato |
| `mart_precos_mensais_uf` | agregado mensal pronto para BI |

Use o **grafo de linhagem** (ícone no canto inferior direito) para navegar entre os modelos.

> Este site é gerado no CI a partir de uma amostra dos dados (~8 mil linhas), então as
> estatísticas de tabela refletem a amostra, não a base completa (3,3 milhões de linhas).

Decisões de arquitetura: [docs/decisions](https://github.com/edercarvalho/dbt-lakehouse-combustiveis/tree/main/docs/decisions).
{% enddocs %}
