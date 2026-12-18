# 0002 — Ingestão guiada pelo catálogo da página da ANP

**Status:** aceita · **Fase:** 1

## Contexto

A ANP publica um CSV por mês e grupo de produto, mas o padrão de nomes muda com frequência. Exemplos reais da mesma série:

```
2025/precos-gasolina-etanol-06.csv
2026/01-dados-abertos-precos-gasolina-etanol.csv
2026/02-cados-abertos-preco-gasolina-etanol.csv          ← erro de digitação na origem
2026/06-dados-abertos-precos-2026-06-gasolina-etanol.csv
2026/10-gasolina-etanol.csv
```

Além disso, meses podem não ser publicados (abril/2026 não existe) e o servidor recusa clientes sem User-Agent de navegador.

## Decisão

1. Ler a página da série histórica e extrair os links (`catalog.py`), em vez de montar URLs por padrão.
2. Interpretar período e grupo de produto a partir do nome com regras explícitas e testadas; **falhar** em ambiguidades (período duplicado, ano do nome ≠ ano da pasta) e **ignorar com aviso** nomes irreconhecíveis.
3. Reportar meses ausentes como aviso, sem falhar: é uma condição da origem, não um erro do pipeline.
4. Landing idempotente (não baixa de novo o que já existe; `--force` reprocessa), escrita atômica e manifesto com SHA-256.
5. Bronze com dialeto CSV declarado (sem auto-detecção) e validação do cabeçalho contra um contrato de colunas: mudança de schema na origem quebra na ingestão, com mensagem clara.

## Alternativas consideradas

- **URL fixa por padrão de nome:** quebraria a cada mudança de nomenclatura (já aconteceu 4 vezes em 2026).
- **Arquivos semestrais (`dsas`):** um arquivo por semestre reduziria o número de downloads, mas a partir de 2022 eles vêm em `.zip` e só são publicados ao fim do semestre — pior para cargas incrementais mensais.

## Consequências

- Mudança de layout HTML da página quebra a descoberta — mitigado pelos testes com nomes reais e por um erro explícito quando nenhum arquivo é encontrado.
- Correções retroativas da ANP em meses já baixados exigem `--force` (ver evolução na fase 6, orquestração).
