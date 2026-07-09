# Spec · Painel Perpétuo / Relatório Mensal (Looker Studio)

**Objetivo:** a visão mensal do negócio em perpétuo — e o PDF white-label que o freelancer
entrega ao cliente (SOP-04). Fonte: aba `Resumo` da Planilha-Cofre.

## Página 1 · Visão Geral do Mês
- Scorecards com comparação vs. mês anterior: `Receita líquida | Investimento | ROAS real |
  CAC | LTV | **Margem de contribuição**`.
- Margem é o número MAIOR da página (hierarquia visual = hierarquia de decisão).
- Série de 13 meses: receita × investimento × margem (a tendência conta a história).

## Página 2 · Aquisição por Canal
- Barras empilhadas: investimento por canal ao longo do mês.
- Tabela por canal: investimento, leads, CPL, vendas, receita, ROAS — ordenada por **receita**
  (não por clique).
- Callout fixo de rodapé: *"Receita atribuída via parâmetros da plataforma (src/utm). Ads é
  sinal de otimização — o total oficial é o da plataforma."* (educa o cliente do freelancer).

## Página 3 · Funil
Funil visual com taxa de conversão em cada degrau:
`Visitantes → Leads → Iniciou checkout → Venda`
- Cada degrau com % vs. mês anterior (Δ colorido).
- O degrau com maior queda relativa ganha destaque — é o "conserte isso" do relatório.

## Página 4 · Criativos do Mês
Top 5 / Bottom 5 por ROI (`utm_content`) + mini-série do criativo líder.

## Página 5 · Nota Metodológica (1 página, estática)
Explica em linguagem de cliente: fonte de verdade, por que Meta ≠ GA4 ≠ plataforma, janela de
reembolso. **Esta página evita a reunião mensal de "mas o Meta diz outra coisa".**

## Export
Arquivo → Download → PDF, com a narrativa de 5 blocos do SOP-04 no corpo do e-mail.

## Construção do master
Igual ao Cockpit: exemplo conectado, instruções de clonagem com prints, rodapé
"feito com Martech OS" removível.
