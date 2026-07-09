# SOP-03 · Teste de Criativo (Meta Ads)

> Rotina **semanal**. Criativo é a maior alavanca de CPL/CPA depois da oferta — e a única que
> você controla todo dia. Este SOP transforma "postar uns anúncios" em experimento com decisão.

## Princípios

1. **Um teste = uma hipótese.** "Vídeo de depoimento vence VSL cortada porque gera mais confiança."
2. **Teste o gancho antes da produção.** 3 primeiros segundos decidem tudo — varie o hook, não o final.
3. **Métrica de decisão definida ANTES de subir.** Sem isso, todo teste "deu certo" na narrativa.
4. **Volume mínimo antes de julgar**: nada de matar criativo com 500 impressões.

## Estrutura do teste

| Item | Padrão |
|---|---|
| Campanha | CBO com 1 conjunto de teste, público estável (não teste público e criativo juntos) |
| Variantes | 3–5 criativos por rodada, mesma oferta, mesmo público |
| Budget | Mínimo p/ ~50 conversões do evento otimizado por variante na semana (ou 2.000 impressões p/ teste de hook) |
| Duração | 5–7 dias (respeitar aprendizagem do algoritmo — não mexer nas primeiras 72h) |

## Métricas de decisão (em ordem)

| Objetivo do teste | Métrica de decisão | Métrica de apoio |
|---|---|---|
| Hook (atenção) | Hook rate (3s views ÷ impressões) > 25% vídeo | CPM, frequência |
| Interesse | CTR link > 1% | Tempo de vídeo assistido |
| Conversão | **CPL / CPA vs. meta** | Conversão da página (isolar criativo de página) |

> ⚠️ Hook rate alto + CPL alto = criativo chama atenção do público ERRADO. Olhe as duas camadas.

## Rotina semanal (30 min)

1. Exportar desempenho por `utm_content` (Cockpit → página Criativos).
2. Ranquear por métrica de decisão.
3. Aplicar a regra **escala / itera / mata**:
   - **Escala**: vencedor claro (≥20% melhor que a média) → +20–30% budget ou duplicar p/ público frio maior.
   - **Itera**: meio de tabela → gerar 2 variações do gancho do melhor elemento.
   - **Mata**: pior quartil após volume mínimo → pausar sem dó.
4. Registrar no KPI Tracker (Notion): hipótese → resultado → decisão. **Histórico de teste é IP.**
5. Alimentar a fila: todo vencedor orgânico (post com salvamento/compartilhamento acima da média)
   entra na fila de teste pago da semana seguinte.

## Anti-padrões

- Trocar criativo E público E página na mesma semana (não dá para saber o que causou o quê).
- Julgar por "achei bonito" ou por comentário de seguidor.
- Matar criativo em aprendizagem (< 72h ou < volume mínimo).
- Escalar dobrando budget de uma vez (reseta a aprendizagem — suba 20–30% a cada 48h).
