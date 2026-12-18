# 0004 — Modelo dimensional, resolução de conflitos e fato incremental

**Status:** aceita · **Fase:** 2

## Contexto

O staging entrega 3,33 milhões de coletas limpas, mas com 4 chaves em conflito (ADR 0003) e sem estrutura para consumo analítico. A carga mensal acrescenta ~75 mil linhas, e a ANP republica o mês corrente à medida que ele avança.

## Decisões

### Camadas

| Camada | Modelos | Materialização |
|---|---|---|
| seeds | `produtos`, `unidades_federativas` | tabela (dados de referência versionados) |
| intermediate | `int_coletas__conflitos_resolvidos` | view |
| marts/core | `dim_postos`, `dim_produtos`, `dim_datas`, `fct_precos_coletas` | tabela / incremental |
| marts/analytics | `mart_precos_mensais_uf` | tabela |

### Conflitos de preço

Quando a mesma coleta (posto × produto × dia) chega com preços diferentes, o intermediate usa **a média** e marca `tem_conflito_preco = true`, preservando `qtd_registros_origem`.

- *Alternativa descartada — "o último registro":* a origem não tem hora da coleta nem ordem confiável dentro do arquivo; "último" seria arbitrário.
- *Alternativa descartada — descartar a coleta:* perderia informação válida (o posto existia e foi pesquisado) por um problema de 0,0001% das linhas.
- A flag permite que o consumidor exclua esses casos se a média não servir para a análise dele.

### Estrela

- Fato no grão da coleta; dimensões de posto, produto e data com chaves substitutas (hash).
- `dim_postos` é **SCD tipo 1** (estado atual). Para não perder contexto histórico já agora, o fato carrega `uf` e `bandeira_na_coleta` como atributos degenerados. O SCD tipo 2 entra na fase 3.
- Produtos vêm de um **seed** de-para: renomear ou agrupar produtos é decisão de negócio versionada em CSV, e um produto novo sem de-para falha o teste `not_null` de `produto_id` (o join é `left` de propósito, para não sumir com linhas).

### Fato incremental

- `delete+insert` por `coleta_id`, reprocessando uma **janela de 35 dias** a partir da maior data carregada (`var('lookback_dias')`).
- Por que janela e não só "data > máximo": a ANP republica o mês corrente e pode corrigir dias já publicados; 35 dias cobrem o mês inteiro mais folga.
- Validação: uma segunda execução reprocessou 93.882 linhas (26/10 a 30/11/2026) em vez de 3,3 milhões, com contagem e soma de preços idênticas às de um `--full-refresh`.

## Consequências

- Correções da origem anteriores à janela exigem `dbt build --full-refresh -s fct_precos_coletas` (cerca de 7 s localmente).
- O mart mensal é tabela recalculada inteira: ~7 mil linhas, barato; não vale a complexidade de incremental.
