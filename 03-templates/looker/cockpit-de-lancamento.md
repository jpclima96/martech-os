# Spec · ⭐ Cockpit de Lançamento (Looker Studio)

**O template "uau" do OS — lidera o marketing.** É o painel que o infoprodutor abre 2× por dia
durante o carrinho aberto. Fonte de dados: aba `Resumo` da Planilha-Cofre (conexão nativa
Looker ↔ Sheets).

## Configuração global
- Tema white-label: logo e cor do usuário (instrução no LEIA-ME: Tema → personalizar).
- Controles no topo: intervalo de datas + filtro de canal.
- Metas vindas da aba `Config` da Planilha-Cofre (goal lines e comparações).

## Página 1 · Visão Geral

Linha de scorecards (cada um **vs. meta**, com seta e cor condicional 🟢🟡🔴):

`Investimento | Leads | CPL | Comparecimento | Vendas | Faturamento | Conv. carrinho | ROI`

- Cor condicional: verde ≥ meta · amarelo 70–99% · vermelho < 70% — espelha os gatilhos do SOP-02.
- Abaixo: série temporal Faturamento acumulado vs. meta (linha de referência).

## Página 2 · Captação
- Série temporal: leads/dia vs. ritmo necessário (linha de meta).
- Série temporal: CPL diário + CPL acumulado.
- Barras: leads e CPL **por canal**.
- Tabela: **por criativo** (`utm_content`): investimento, leads, CPL — ordenada por CPL.

## Página 3 · Carrinho Aberto
- Série temporal: vendas por dia (e por hora no D0-D1 se o export permitir).
- Scorecard grande: conversão acumulada (vendas ÷ leads) vs. meta.
- **Projeção de fechamento**: campo calculado `vendas_atuais ÷ %_típico_do_dia` com curva-padrão
  editável na Config (D1 ≈ 35%, D2 ≈ 50%, último dia ≈ 100% — calibrável com histórico).
- Barras: vendas por origem (`src`/`utm_source`).

## Página 4 · Criativos
Tabela mestre por `utm_content`: investimento, impressões, CTR, leads, CPL, vendas, receita,
**ROI por criativo**. Heatmap de cor na coluna ROI. Alimenta a decisão escala/itera/mata (SOP-03).

## Campos calculados (Looker)

```
CPL           = investimento_total / leads
Conv_carrinho = vendas / leads
ROI           = (receita_liquida - investimento_total) / investimento_total
Ritmo_meta    = meta_leads / dias_captacao * dias_decorridos
```

## Construção do master
1. Criar com a Planilha-Cofre de exemplo conectada.
2. Ativar "usar minhas próprias credenciais" nas instruções de cópia (o clone aponta para a
   cópia da planilha do usuário — passo a passo com prints no LEIA-ME).
3. Rodapé discreto: "feito com Martech OS" (o mini-loop de distribuição — removível).
