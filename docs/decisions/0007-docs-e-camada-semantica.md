# 0007 — Documentação publicada e camada semântica

**Status:** aceita · **Fase:** 5

## Contexto

Os marts respondem perguntas fixas (ex.: preço mensal por UF), mas cada consumidor que quisesse "preço médio por bandeira e trimestre" reescreveria a mesma lógica — e cada um com sua definição de "preço médio". Além disso, a documentação do dbt só existia para quem rodasse o projeto localmente.

## Decisões

### Documentação no GitHub Pages

- Workflow `docs.yml`: a cada push na `main`, roda o build sobre a amostra versionada, gera `dbt docs generate --static` (um único HTML) e publica no Pages.
- Página inicial própria (`__overview__`) com o fluxo do projeto e por onde começar.
- Limitação aceita: as estatísticas do catálogo refletem a amostra, não a base completa. Está explicado na própria página.

### Camada semântica (MetricFlow)

- **Semantic models** sobre `fct_precos_coletas` (medidas e dimensões da coleta), `dim_produtos` e `dim_postos`, ligados por entidades (`produto`, `posto`).
- **Métricas:** `preco_medio`, `preco_mediano`, `coletas`, `postos_pesquisados`, `taxa_conflito_preco` (ratio) e `variacao_preco_medio_mensal` (derived com `offset_window: 1 month`).
- `dim_datas` é declarada como **time spine** — a mesma tabela de calendário dos marts.
- Validação: `mf validate-configs` sem erros nem avisos, inclusive contra o banco.

Por que as duas coisas (marts e métricas)? O mart mensal é uma tabela física, rápida e estável para um painel conhecido; as métricas definem o cálculo **uma vez** para consultas ad hoc em qualquer recorte (`metric_time` em dia/mês/ano, produto, UF, bandeira).

### Exposures

Só uma exposure real: a tabela do README gerada pela analysis de gasolina. Não foram criadas exposures para painéis inexistentes — exposure documenta um consumidor de verdade, e ela aparece na linhagem para mostrar o impacto de mudar o fato.

## Consequências

- No Windows, o CLI `mf` precisa de `PYTHONUTF8=1` (o console padrão quebra a saída).
- A camada semântica depende do dbt Core + MetricFlow local; no dbt Cloud ela seria servida pela Semantic Layer API para ferramentas de BI.
