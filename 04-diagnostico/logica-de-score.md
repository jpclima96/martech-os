# Diagnóstico Martech — Lógica de Score

## Princípios de design

1. **Honesto, mas com esperança** — revela o buraco (urgência) e o enquadra como resolvível (venda).
2. **Rastreamento pesa mais e vem primeiro** — é a raiz; dashboard sobre dado quebrado é maquiagem.
3. **A escada mora no score** — pilar vermelho no grátis → R$97; vermelho após implementar → consultoria.
4. **E-mail obrigatório para ver o resultado** — o quiz é o motor de leads.
5. **Perguntas de comportamento, não opinião** — "os números batem?", não "você é bom em dados?".

## Os 5 pilares e seus pesos

| Pilar | Peso | Por quê |
|---|---|---|
| Rastreamento & Atribuição | **30%** | Raiz de tudo; dado quebrado contamina o resto |
| UTM & Estrutura de dados | 25% | Sem isso não há atribuição por criativo |
| Dashboards & Medição | 20% | Onde a decisão acontece |
| Funil & Conversão | 13% | Onde o dinheiro vaza |
| Social & Conteúdo | 12% | Topo do funil |

## Cálculo

1. Cada resposta vale **0–3 pontos**.
2. Score do pilar = `pontos ÷ pontos_máximos_do_pilar` → 0–100%.
3. **Nota geral = Σ (score_pilar × peso_pilar)** → 0–100%.
4. **Gargalo nº1** = pilar de menor score (desempate: o de maior peso).

## Faixas

| Faixa | Nome | Mensagem-mestre |
|---|---|---|
| < 30% | 🔴 Crítico | "Você está decidindo no escuro — e pagando caro por isso." |
| 30–60% | 🟡 Em desenvolvimento | "A base existe, mas os vazamentos estão te custando dinheiro todo mês." |
| 60–85% | 🟢 Sólido | "Acima da média — os ajustes agora são de precisão, não de fundação." |
| > 85% | 🔵 Otimizado | "Operação de elite. Seu próximo ganho está em escala e margem." |

## Versões

| | Grátis (topo de funil) | Completa (dentro do R$97) |
|---|---|---|
| Perguntas | 6 (perfil + 1 por pilar) | ~25 (5 por pilar) |
| Saída | Nota + gargalo nº1 + 3 quick wins + CTA R$97 | Radar + roteiro priorizado + checklist + CTA consultoria |
| PDF | 1–2 páginas | 8–12 páginas |
| Gate | **E-mail obrigatório** | já é comprador |

## Implementação (stateless — regra do produto)

```
formulário → função de score pura → tela de resultado + PDF → e-mail via webhook
```

- **Sem banco de dados.** O e-mail vai por webhook direto para a ferramenta de e-mail do dono
  (ActiveCampaign/RD/Brevo) com o score como campos customizados (segmentação da nutrição!).
- App de referência funcional: `app/index.html` (HTML único, zero dependência, hospedável em
  qualquer estático — Netlify/Vercel/GitHub Pages).
