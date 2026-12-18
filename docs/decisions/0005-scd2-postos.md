# 0005 — Histórico de postos: SCD2 reconstruído + snapshot do dbt

**Status:** aceita · **Fase:** 3

## Contexto

Postos trocam de bandeira (ex.: IPIRANGA → BRANCA), de nome e, raramente, de município. A `dim_postos` (SCD1) só guarda o estado atual, o que distorce análises como "preço médio por bandeira em 2023".

O snapshot nativo do dbt resolve isso **daqui para frente**: ele compara o estado atual a cada execução. Mas o projeto já tem quase 4 anos de observações datadas, e um snapshot rodado hoje registraria todo esse período como uma única versão.

## Decisão

Usar as duas abordagens, cada uma para o que faz bem:

1. **`dim_postos_historico` — SCD2 reconstruído das observações** (`int_postos__versoes`, técnica *gaps-and-islands*):
   - por posto e dia, um conjunto de atributos (nome, bandeira, município, UF);
   - `lag()` marca os dias em que algo mudou; a soma acumulada das mudanças é o número da versão;
   - cada versão vale em `[valido_de, valido_ate)`; a atual tem `valido_ate = 9999-12-31`.
   - Testes: `dbt_utils.mutually_exclusive_ranges` (sem sobreposição e sem buracos por posto) e `unique` do CNPJ filtrado por `versao_atual`.
2. **`snap_postos` — snapshot `check`** sobre `int_postos__estado_atual`, incluindo endereço, para capturar mudanças futuras como o dbt faz em produção.

### Endereço fora do SCD2 reconstruído

Variações de grafia no endereço entre coletas criariam versões falsas. O snapshot inclui o endereço porque compara só o estado consolidado entre execuções, não cada coleta.

### Rótulos de bandeira renomeados pela ANP

A primeira versão do SCD2 mostrou como "trocas" mais comuns `VIBRA ENERGIA → VIBRA` (1.796) e `ALESAT → ALE` (305). Os dados mostram que são renomeações de rótulo: o rótulo antigo deixa de aparecer e o novo surge no dia útil seguinte (14/07 → 17/07/2023 e 10/05 → 13/05/2024), e a maioria dos postos com o rótulo antigo aparece depois com o novo (94% dos CNPJs VIBRA ENERGIA viraram VIBRA; 74% dos ALESAT viraram ALE — o restante mudou para outras bandeiras ou saiu da amostra). O seed `bandeiras_de_para` padroniza **só esses casos comprovados**, aplicado no `int_coletas__padronizadas` (ephemeral) antes de todos os modelos de posto.

- Resultado: postos com troca de bandeira caíram de 3.515 para 1.719, e as trocas mais comuns passaram a ser reais (IPIRANGA → BRANCA, VIBRA → BRANCA, RAIZEN → BRANCA).
- `TOTALENERGIES → NEXTA` (ago/2025) também tem datas encadeadas, mas não há evidência nos dados de que seja a mesma rede; fica como troca real.

## Consequências

- 17,4 mil versões para 14,3 mil postos (média de 1,22 por posto; 2.364 postos têm mais de uma versão, até 7).
- O snapshot começa a acumular histórico a partir da primeira execução em cada ambiente; no CI ele roda sobre um banco novo.
- Um rótulo novo renomeado pela ANP exige atualizar o seed — é uma decisão de negócio revisada por PR.
