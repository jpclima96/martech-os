# Martech OS

**Um stack de marketing com IA em cinco camadas, ponta a ponta e reproduzível — com mensuração de
incrementalidade embutida.**

[![CI](https://github.com/jpclima96/martech-os/actions/workflows/ci.yml/badge.svg)](https://github.com/jpclima96/martech-os/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue)
![dbt + DuckDB](https://img.shields.io/badge/dbt-DuckDB-orange)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

🇺🇸 [Read in English](README.md)

> 🚧 **Construído em público, uma camada por pull request.** Os Passos 0–4 estão prontos: a
> fundação, o negócio simulado, a coleta, o registro do cliente, o score de leads e a ativação, com
> o circuito fechado. A mensuração (L5) é a próxima — veja o [roadmap](docs/roadmap.md) (em inglês).

## Por que este projeto

Colocar IA no marketing não falha dentro do modelo — falha nas passagens entre sistemas. Como diz
[*The AI Marketing Stack*](https://resources.rework.com/libraries/ai-for-marketing/ai-marketing-stack):
*"Modelos são fáceis de alugar. Dados limpos, conexões confiáveis e regras claras são o que você
realmente precisa construir."*

O Martech OS constrói esse stack para um caso de uso concreto — **lead → qualificação → nutrição** —
como uma agência pequena faria para um cliente PME, e responde à pergunta que todo time de marketing
deveria fazer à sua IA:

> **A nutrição feita com IA realmente gerou mais vendas — ou só mirou em quem já ia comprar?**

Como os dados são sintéticos e têm um **efeito causal plantado**, a resposta é verificável: a camada
de mensuração precisa recuperar o efeito verdadeiro dentro do seu intervalo de confiança.

## As cinco camadas

```mermaid
flowchart LR
    SIM["L0 · Mundo simulado<br/>verdade plantada + armadilhas de qualidade"] --> L1
    L1["L1 · Coleta de dados<br/>tracking plan · contratos · consentimento"] --> L2["L2 · Registro do cliente<br/>dbt · identity resolution"]
    L2 --> L3["L3 · Modelos<br/>score de lead"]
    L3 --> L4["L4 · Ativação<br/>reverse ETL · regras de write-back"]
    L4 --> L5["L5 · Mensuração<br/>holdout pré-registrado"]
    L5 -. "feedback" .-> L1
    L5 -. "dados de retreino" .-> L3
```

| Camada | O que demonstra | Status |
|---|---|---|
| **L0** Mundo simulado | SaaS B2B com seed, circuito fechado, resultados potenciais com efeito heterogêneo plantado, 20+ armadilhas de qualidade plantadas | ✅ Passo 1 |
| **L1** Coleta de dados | Tracking plan → contratos JSON Schema versionados, formato do export GA4, validação + quarentena conferida contra o livro de armadilhas, auditoria de UTM | ✅ Passo 1 |
| **L2** Registro do cliente | Camadas no dbt, GA4 incremental com janela de lookback, grafo de identidade, contratos de modelo aplicados, unit tests, matriz de sistema de registro | ✅ Passo 2 |
| **L3** Modelos | Propensão de lead sobre features point-in-time no dbt (teste de vazamento por viagem no tempo), validação temporal, calibração, challenger, reason codes, model card | ✅ Passo 3 |
| **L4** Ativação | Sorteio estratificado e auditável; reverse ETL para CRM e ESP sob regras de write-back (campos dedicados, lotes registrados, idempotentes e reversíveis, portão de consentimento); o mundo reage ao que chegou à ESP | ✅ Passo 4 |
| **L5** Mensuração ⭐ | Pré-registro, poder estatístico, ingênuo vs. incremental, CUPED, CATE, recuperação da verdade | ⏳ Passo 5 |

Cada armadilha listada no artigo — modelo antes de dado limpo, score que ninguém usa, sobrescrever o
CRM, medir sem holdout — é demonstrada e evitada.
[Como cada uma é tratada →](docs/architecture.md#the-articles-pitfalls-and-where-they-are-handled)

## O que já existe

`make demo` na escala cheia (≈ 3 min num notebook) fecha o circuito e termina com um **placar
contra a verdade plantada**:

```text
✓ L0 simulate   60,000 leads (15,000 in the launch cohort) · 1,527,708 records in 481 files · 9,432 malformed planted
✓ L1 collect    1,527,708 received · 1,518,276 loaded · 9,432 quarantined · 101,091 UTM values outside the vocabulary
✓ L2 transform  dbt build passed (24 models, 2 seeds, 84 tests, 2 unit tests) · 59,683 contacts from 62,493 lead records
✓ L3 score      logistic v1 · validation AUC 0.736 (challenger 0.729 · rule 0.660) · Brier 0.0604 · top-decile lift 3.1×
✓ L4 activate   12,532 eligible → 8,772 AI nurture / 3,760 holdout (stratified by score decile) · CRM ai_* fields only
  ↳ the loop closes: the world responds to what L4 did
  ✓ L0 respond  8,770 launch leads found on the ESP's ai_nurture list · 43,300 nurture emails · 1,243 subscriptions
  ✓ L1 collect · ✓ L2 transform   outcomes of the launch cohort loaded
· L5 measure    pending (Step 5)

Scorecard — the stack vs the planted truth (evaluation only)
  ✓ quarantine = trap ledger          15/15 malformation classes caught exactly
  ✓ duplicate deliveries removed      3,894 / 3,894 planted
  ✓ late GA4 rows kept                22,049 / 22,049 planted (incremental lookback window)
  ✓ bot sessions filtered             precision 100.0% · recall 100.0%
  ✓ identity: lead records → person   precision 100.0% · recall 100.0% (2,810 same-person pairs)
  ✓ subscriptions → right contact     99.5% vs 74.6% with a naive email join
  ✓ conversion label vs truth (Y0)    44,753 / 44,759 history leads (6 hidden by a quarantined subscription)
  · acquisition channel vs truth      87.7% — no analytics consent, stripped UTMs
  · out-of-time AUC (launch cohort)   0.716 vs 0.736 in validation · ceiling 0.839 (the true p0)
  · propensity ≠ uplift               true uplift by score decile: 2.5 3.1 3.2 3.2 3.1 2.9 2.8 2.6 2.3 2.1 p.p.
  ✓ consent gate                      0 of 8,772 leads on the nurture list lack true marketing consent
  ✓ randomisation (SRM)               30.0% holdout, exact in every decile · χ² p = 0.99
  ✓ balance on the true baseline      d = −0.009 between arms
  ✓ write-back rules                  every sync batch left the sales-owned CRM fields unchanged
  · true effect to recover (L5)       SATE +2.81 p.p. on the 12,532 randomised leads
```

- **Um negócio com resposta conhecida.** A *CaixaFlow* (SaaS B2B fictício para PMEs) gera um ano de
  exports do GA4, webhooks de CRM/e-mail/cobrança e gasto de mídia. A nutrição por IA tem um **efeito
  plantado de +2,7 p.p.**, quase zero para quem compraria de qualquer jeito. →
  [simulador](docs/simulator.md)
- **Circuito fechado.** A stack pontua e sorteia os leads de lançamento *antes* de o desfecho existir;
  só então o mundo revela o desfecho do braço sorteado.
- **Contratos, não esperança.** Um tracking plan em YAML gera contratos JSON Schema versionados
  (SchemaVer). O GA4 é contratado sobre o formato do export para o BigQuery, com `event_params`
  aninhado para `UNNEST`. O CI falha se houver drift. → [contratos de dados](docs/data-contracts.md) ·
  [tracking plan](docs/tracking-plan.md)
- **O livro de armadilhas é o gabarito dos testes.** Todo defeito plantado pelo simulador é contado.
  A quarentena tem que bater *exatamente* com ele, por fonte e motivo, e
  `recebidos = carregados + quarentena`.
- **Um perfil governado por pessoa.** dbt sobre DuckDB: staging → um grafo de identidade em SQL
  (propagação do menor rótulo, com teste de convergência) → marts com **contratos aplicados** e um
  dono por campo. A cobrança B2B casa com a conta, não com um e-mail. →
  [identity resolution](docs/identity-resolution.md) · [sistema de registro](docs/system-of-record.md)
  · [warehouse](warehouse/README.md)
- **Um score que conhece seus limites.** As features são cortadas no momento de decisão de cada
  lead, no dbt, e um teste de "viagem no tempo" prova que nenhuma enxerga o futuro. Uma regressão
  logística calibrada vence um challenger de boosting e a regra de "levantou a mão" num período
  posterior — e o placar mostra o detalhe: o uplift verdadeiro é maior nos decis do meio, não no
  topo. → [model card](docs/model-card.md)
- **Uma ativação em que vendas confia, e um circuito que fecha de verdade.** Todo lead elegível é
  sorteado 70/30 dentro do seu decil de score, por um hash com sal que qualquer pessoa pode
  recalcular. Os scores chegam ao CRM só por campos dedicados, em lotes registrados, idempotentes e
  reversíveis, e a lista da ESP fica atrás de um portão de consentimento. Depois, o mundo reage ao
  que de fato chegou à ESP, e não ao que a stack pretendia, e os desfechos voltam pelo L1 e pelo
  L2. → [ativação](docs/activation.md) · [desenho do experimento](docs/experiment-design.md)

## Como rodar

Requer Python 3.11+. Sem contas, sem credenciais, sem custo de nuvem.

```bash
make setup   # cria a .venv e instala
make demo    # roda o pipeline inteiro, camada por camada
make test    # roda os testes
```

## Mapa do repositório

```
src/martech_os/   a CLI mos e um módulo Python por camada (cada um com seu README)
tracking/         L1 — tracking plan, vocabulário de UTM, contratos JSON Schema gerados
warehouse/dbt/    L2 — o projeto dbt (DuckDB local, target BigQuery esboçado)
app/              dashboard (Passo 6)
docs/             arquitetura, registros de decisão (ADRs), roadmap
tests/            testes (também rodam no CI)
```

## Documentação (em inglês)

- [Arquitetura](docs/architecture.md) · [Mundo simulado](docs/simulator.md) ·
  [Contratos de dados](docs/data-contracts.md) · [Warehouse](warehouse/README.md) ·
  [Identity resolution](docs/identity-resolution.md) · [Sistema de registro](docs/system-of-record.md)
  · [Model card](docs/model-card.md) · [Ativação](docs/activation.md) ·
  [Desenho do experimento](docs/experiment-design.md) · [Roadmap](docs/roadmap.md)
- Decisões: [ADRs 0001–0009](docs/adr/)

## Créditos

Modelo de camadas e armadilhas de
[*The AI Marketing Stack: Layers, Data Flows and What Each Part Does*](https://resources.rework.com/libraries/ai-for-marketing/ai-marketing-stack)
(Rework, 2026). Todos os dados deste repositório são sintéticos.

## Licença

[MIT](LICENSE) © João Lima
