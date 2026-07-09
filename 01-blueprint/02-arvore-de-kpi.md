# Árvore de KPI Canônica

North Star: **ROI / Faturamento**. Existem dois modelos de operação no infoproduto — cada um tem
sua árvore. Identifique o seu (ou os dois, se opera misto) e acompanhe SOMENTE estes números.

## Modelo 1 — Lançamento

```
Faturamento = Leads × Conversão de vendas × Ticket médio
```

| KPI | Fórmula | O que responde |
|---|---|---|
| **CPL** | Investimento ÷ Leads | Quanto custa encher o funil? |
| **Comparecimento** | Presentes ÷ Inscritos | O aquecimento funcionou? |
| **Conversão de carrinho** | Vendas ÷ Leads | A oferta converte? |
| **ROI** | (Faturamento − Investimento) ÷ Investimento | O lançamento deu lucro? |

### Faixas de referência (ilustrativas — calibre com seus dados)

| Métrica | Faixa comum |
|---|---|
| CPL nicho amplo | R$ 2–8 |
| CPL nicho premium | R$ 8–25 |
| Comparecimento em webinar | 15–35% |
| Conversão de carrinho | 1–5% |

## Modelo 2 — Perpétuo

```
Receita = Visitantes × Conversão de checkout × Ticket
```

| KPI | Fórmula | O que responde |
|---|---|---|
| **CAC** | Investimento ÷ Compradores | Quanto custa um cliente? |
| **ROAS** | Receita ÷ Investimento | O tráfego se paga? |
| **LTV** | Ticket × Recompra média | Quanto vale um cliente no tempo? |
| **Margem de contribuição** | Receita − (CAC + taxas + reembolsos) | Sobra dinheiro DE VERDADE? |

## ⭐ A regra de ouro: margem, não ROAS bruto

O ROAS que o gestor comemora **não é lucro**. No infoproduto, dois custos comem o ROAS aparente:

- **Taxa da plataforma**: ~10% (Hotmart/Kiwify + processamento)
- **Reembolso**: 5–15% é normal no infoproduto (garantia de 7 dias é obrigatória por lei)

### Exemplo real

| | ROAS aparente | Margem real |
|---|---|---|
| Receita | R$ 100.000 | R$ 100.000 |
| (−) Taxa plataforma 10% | — | −R$ 10.000 |
| (−) Reembolso 10% | — | −R$ 10.000 |
| (−) Investimento em ads | R$ 40.000 | −R$ 40.000 |
| **Resultado** | **ROAS 2,5** | **R$ 40.000 (margem 40%)** |

Um ROAS 2,5 com reembolso de 25% seria **prejuízo**. Por isso a Calculadora de Margem Real
(ver `03-templates/sheets/calculadora-margem-real.md`) é template obrigatório do OS.

## Hierarquia de decisão

1. **Margem de contribuição** — decide se escala ou corta.
2. **CAC / CPL vs. meta** — decide onde otimizar.
3. **Conversão por etapa** — decide o que consertar no funil.
4. **Métricas de plataforma (CTR, CPM, hook rate)** — decidem otimização de criativo. Nunca decisão de negócio.
