# SOP-02 · Cockpit de Lançamento

> Rotina **diária** durante captação e carrinho aberto. 15 minutos por dia, sempre no mesmo
> horário (sugestão: 9h, com dados fechados do dia anterior). Usa o dashboard
> `03-templates/looker/cockpit-de-lancamento.md` alimentado pela Planilha-Cofre.

## Antes do lançamento (D-30 a D-15)

- [ ] Definir metas no Planner de Lançamento: leads, CPL máximo, conversão de carrinho esperada,
      faturamento alvo, budget por fase.
- [ ] Rodar o SOP-01 (rastreamento) e o teste de fumaça.
- [ ] Configurar as metas como goal lines no Cockpit (Looker).

## Fase de captação — rotina diária

1. Abrir o Cockpit → página **Captação**.
2. Ler 3 números: **leads de ontem**, **CPL acumulado**, **ritmo vs. meta** (projeção de leads no fim da captação).
3. Decidir pelos gatilhos:

| Gatilho | Ação |
|---|---|
| CPL > meta por 24h | Revisar criativo/público com pior CPL (página Criativos) — pausar o pior quartil |
| CPL > meta por 72h | Problema não é criativo: revisar oferta da captura / página / promessa |
| Leads < 70% do ritmo p/ meta | Decisão de budget: escalar agora ou reduzir meta de faturamento |
| CPL < 70% da meta | Escalar budget nos conjuntos vencedores (20–30% a cada 48h, não dobrar de uma vez) |

4. Registrar a decisão do dia no Planner (1 linha: dado → decisão → responsável).

## Fase de carrinho aberto — rotina 2×/dia (manhã + 22h)

1. Abrir o Cockpit → página **Carrinho**.
2. Ler: **vendas por hora/dia**, **conversão acumulada** (vendas ÷ leads), **projeção de fechamento**,
   **vendas por origem** (qual canal está convertendo).
3. Gatilhos:

| Gatilho | Ação |
|---|---|
| Conversão < 50% da meta no D2 | Reforçar prova social + urgência na sequência de e-mail/WhatsApp |
| Um canal converte 2× mais | Realocar budget de remarketing para esse canal HOJE |
| Vendas concentradas em 1 criativo | Duplicar verba do criativo no remarketing |
| Pico de reembolso durante carrinho | Revisar promessa dos anúncios vs. página de vendas (desalinhamento) |

## Pós-lançamento (até D+7 do fechamento)

- [ ] Aguardar a janela de reembolso fechar antes do número final.
- [ ] Preencher o fechamento no Planner: realizado vs. meta em cada KPI.
- [ ] Calcular margem real na Calculadora (taxas + reembolso + ferramentas).
- [ ] Retrô de 30 min: 3 aprendizados, 1 mudança para o próximo lançamento.
- [ ] Arquivar o dashboard do lançamento (duplicar com data) — vira histórico comparável.
