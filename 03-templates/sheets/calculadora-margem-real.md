# Spec · Calculadora de Margem Real (Google Sheets)

**Objetivo:** tornar tangível a regra de ouro do OS — *otimize por margem de contribuição,
não por ROAS bruto*. Uma aba, dois blocos, resposta em 60 segundos.

## Aba única `Calculadora`

### Bloco INPUTS (células amarelas)

| Campo | Exemplo |
|---|---|
| Receita bruta do período | R$ 100.000 |
| Investimento em tráfego | R$ 40.000 |
| Taxa da plataforma (%) | 9,9% |
| Reembolso (%) | 10% |
| Custo de ferramentas/mês | R$ 800 |
| Comissão de afiliados (%) | 0–50% |
| Nº de compradores | 260 |
| Ticket médio (auto: receita ÷ compradores) | — |
| Recompra média (p/ LTV) | 1,3 |

### Bloco OUTPUTS (calculados)

| Métrica | Fórmula |
|---|---|
| Receita líquida | `receita × (1 − taxa) × (1 − reembolso) − comissões` |
| **Margem de contribuição** | `receita_liquida − investimento − ferramentas` |
| Margem % | `margem ÷ receita_bruta` |
| **ROAS aparente** | `receita_bruta ÷ investimento` |
| **ROAS real** | `receita_liquida ÷ investimento` |
| CAC | `investimento ÷ compradores` |
| LTV | `ticket × recompra` |
| Razão LTV/CAC | `ltv ÷ cac` (saudável: ≥ 3) |
| **Break-even ROAS** | `1 ÷ ((1−taxa) × (1−reembolso) × (1−comissão))` |

### Bloco VEREDICTO (célula grande, condicional)

```
=SE(margem<=0;"🔴 PREJUÍZO REAL — seu ROAS aparente esconde perda";
 SE(roas_real < 1,5;"🟡 Margem apertada — sem folga p/ escalar";
 "🟢 Saudável — escale mantendo a razão LTV/CAC ≥ 3"))
```

+ linha didática: *"Seu ROAS aparente é `X`, mas o break-even real é `Y` — abaixo disso você
perde dinheiro mesmo 'batendo meta'."*

## Construção do master
1 aba + `LEIA-ME`. Exemplo pré-carregado deliberadamente enganoso: ROAS aparente 2,5 que vira
margem de 12% — o momento "aha" do template.
