# Guia de Reconciliação — Meta/TikTok × GA4 × Plataforma

## Por que os números NUNCA batem (e por que isso é normal)

| Causa | Efeito |
|---|---|
| Janelas de atribuição diferentes | Meta usa 7d clique/1d view; GA4 usa last-click com janela própria |
| Clique vs. visualização | Meta conta venda de quem só VIU o anúncio; GA4 não |
| iOS / consentimento / bloqueadores | Meta perde sinal → subreporta; modelagem tenta compensar → distorce |
| Checkout em domínio de terceiro | Sessão quebra entre página e Hotmart/Kiwify → GA4 perde a venda |
| Fuso horário e timing | Venda às 23h50 cai em dias diferentes em cada sistema |
| Reembolsos | Plataforma desconta; ads e GA4 não sabem que a venda voltou |

**Conclusão: não existe "número certo" entre os três. Existe o papel certo de cada um.**

## A metodologia (a regra que evita a loucura)

1. **Dinheiro se conta na PLATAFORMA** (Hotmart/Kiwify). É onde o Pix caiu. Fonte única de verdade
   para faturamento, reembolso e ticket. Todo relatório financeiro sai daqui.
2. **Plataforma de ads é SINAL DE OTIMIZAÇÃO.** Serve para comparar campanha A vs. B, criativo A
   vs. B. Nunca reporte faturamento pelo número do Meta.
3. **GA4 é JORNADA.** Origem, comportamento, funil, conversão por etapa. Não é caixa registradora.
4. **NUNCA some os três.** Cada um conta a mesma venda com regra diferente — somar = contar em dobro.

## Maximizando o match do sinal

Quanto melhor o sinal que volta para o Meta, melhor o algoritmo otimiza. Checklist:

- [ ] Pixel instalado na página de captura e obrigado/vendas
- [ ] **API de Conversões (CAPI)** ativa via integração nativa da plataforma de vendas
- [ ] Postback/webhook de venda aprovada configurado
- [ ] Eventos deduplicados (event_id igual no Pixel e na CAPI — a integração nativa cuida disso)
- [ ] Advanced matching ligado (e-mail/telefone hasheados)

## SOP semanal de reconciliação (15 min, toda segunda)

1. Abra a aba `Reconciliação` da Planilha-Cofre.
2. Puxe: **vendas da plataforma** (semana anterior) e **conversões reportadas pelo Meta**.
3. Calcule a **taxa de match**: `conversões do Meta ÷ vendas da plataforma`.
4. Interprete:

| Taxa de match | Leitura | Ação |
|---|---|---|
| 70–100% | Sinal saudável | Nenhuma |
| 50–70% | Sinal degradado | Revisar CAPI/postback; conferir deduplicação |
| < 50% | Sinal quebrado | Rodar o SOP-01 (Setup de Rastreamento) do zero |
| > 110% | Contagem dupla | Pixel e CAPI duplicando evento — verificar event_id |

5. Registre a taxa na planilha (histórico revela degradação lenta — ex.: update de iOS).

> 📌 **Desvio > 20% em relação à semana anterior = investigar na hora.** Algo mudou: um pixel
> caiu, uma integração desligou, um construtor de página foi trocado.
