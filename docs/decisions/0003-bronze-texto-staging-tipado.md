# 0003 — Bronze em texto, tipagem no staging do dbt

**Status:** aceita · **Fase:** 1

## Contexto

Os CSVs usam vírgula decimal, data `dd/mm/aaaa`, CNPJ formatado com espaço à esquerda e CEP com hífen. Converter tipos na ingestão esconderia problemas (um valor inválido viraria nulo silenciosamente no Python).

## Decisão

- **Bronze:** todas as colunas como `VARCHAR`, valores idênticos à origem; só os nomes de coluna são normalizados para snake_case e são adicionadas colunas de linhagem (`_source_url`, `_source_file`, `_ingested_at`).
- **Staging (`stg_anp__precos_revenda`):** tipagem com `try_cast`/`try_strptime` via macros (`br_decimal`, `br_date`, `only_digits`, `clean_text`). Falhas de conversão viram nulo e são **detectadas pelos testes** `not_null`, em vez de quebrar a carga ou passar despercebidas.
- **Grão e chave:** uma linha por CNPJ × produto × data de coleta; `coleta_id` é uma chave substituta (hash) desse grão, testada com `unique` + `not_null`.
- Staging é 1:1 com a origem: sem padronização de nomes de produto, regras de negócio ou joins — isso fica para a camada intermediate (fase 2).
- **Exceção — artefatos técnicos do arquivo**, encontrados pelos próprios testes na primeira carga:
  - linhas totalmente vazias (`;;;;`) — 1.477 no arquivo diesel-gnv de 01/2023 — são descartadas;
  - linhas 100% idênticas (mesmo arquivo, mesmos valores) são reduzidas a uma (`select distinct`).
  - Já **a mesma chave com valores diferentes** não é resolvida no staging, porque escolher qual valor vale é regra de negócio e precisa ser explícita.

### Conflitos de chave encontrados na carga completa (2023-01 a 2026-11)

Com 3,33 milhões de linhas, restaram **4 chaves em conflito**: um único posto (Taubaté/SP, junho/2024), com dois preços diferentes no mesmo dia para gasolina e gasolina aditivada, em duas datas de coleta. Nenhuma outra coluna diferencia os registros.

- O teste `unique` de `coleta_id` usa limites: **avisa** com qualquer conflito (`warn_if: ">0"`) e **quebra** acima de 50 (`error_if: ">50"`). Assim, um caso isolado conhecido não bloqueia o pipeline, mas uma degradação da origem bloqueia.
- `store_failures: true` grava as chaves em conflito numa tabela de auditoria a cada execução.
- A resolução (regra de qual preço considerar e uma flag de conflito) entra na camada intermediate, na fase 2.

## Consequências

- Reprocessar a lógica de tipagem não exige baixar nem reconverter nada: basta `dbt build`.
- O staging é uma *view*: barato de manter, sempre reflete a bronze. Materializações mais pesadas (incremental) entram nos marts.
