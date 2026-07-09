# Spec · Planilha-Cofre / Reconciliação (Google Sheets)

**Objetivo:** o HUB de dados do OS. Recebe vendas (plataforma) e mídia (ads), calcula a
reconciliação e alimenta os dashboards do Looker.

## Abas

### 1. `LEIA-ME`
Como alimentar (manual: export CSV semanal; avançado: webhook/n8n), com prints do caminho de
export na Hotmart e Kiwify.

### 2. `Vendas` (fonte: plataforma — a verdade do dinheiro)

| Col | Campo | Origem |
|---|---|---|
| A | data | export/webhook |
| B | produto | export |
| C | valor_bruto | export |
| D | taxa_plataforma | export (ou % na Config) |
| E | status | `aprovada` / `reembolsada` / `chargeback` |
| F | origem_src | parâmetro `src` (Hotmart) / utm_source (Kiwify) |
| G | origem_sck | parâmetro `sck` / utm_content |
| H | valor_liquido | fórmula: `=SE(E2="aprovada";C2-D2;0)` |

### 3. `Ads` (fonte: gerenciadores — o custo)

| Col | Campo |
|---|---|
| A | data · B | canal (`meta`/`google`/`tiktok`) · C | campanha · D | criativo (utm_content) |
| E | investimento · F | impressões · G | cliques · H | leads · I | conversões_reportadas |

### 4. `Reconciliação` (a aba que evita a loucura)

Semanal, uma linha por semana:

| Campo | Fórmula |
|---|---|
| vendas_plataforma | `=CONT.SES(Vendas!A:A;">="&A2;Vendas!A:A;"<"&A2+7;Vendas!E:E;"aprovada")` |
| conversões_meta | `=SOMASES(Ads!I:I;Ads!A:A;">="&A2;Ads!A:A;"<"&A2+7;Ads!B:B;"meta")` |
| **taxa_match** | `=SEERRO(conversões_meta/vendas_plataforma;"–")` |
| flag | `=SE(taxa_match<0,5;"🔴 SINAL QUEBRADO";SE(taxa_match<0,7;"🟡 degradado";SE(taxa_match>1,1;"🟠 contagem dupla";"🟢 ok")))` |

### 5. `Resumo` (a aba que o Looker lê)

Consolidação diária via `QUERY`/`SOMASES` juntando `Vendas` + `Ads`:
`data | investimento_total | leads | vendas | receita_liquida | cpl | cac | roas`
— colunas calculadas, uma linha por dia. **É a única aba conectada ao Looker** (mantém o
dashboard rápido e estável mesmo com abas brutas crescendo).

### 6. `Config`
Metas (CPL máx, conversão esperada, faturamento alvo), % taxa da plataforma, fuso, produto ativo.

## Construção do master
1. Criar abas conforme spec, proteger fórmulas, inputs em amarelo.
2. Carregar 2 semanas de dados fictícios de exemplo (que já mostram uma reconciliação 🟡 — didático).
3. Compartilhar como somente-ver para clonagem.
