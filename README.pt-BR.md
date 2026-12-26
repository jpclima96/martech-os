# Martech OS

**Um stack de marketing com IA em cinco camadas, ponta a ponta e reproduzível — com mensuração de
incrementalidade embutida.**

[![CI](https://github.com/jpclima96/martech-os/actions/workflows/ci.yml/badge.svg)](https://github.com/jpclima96/martech-os/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue)
![dbt + DuckDB](https://img.shields.io/badge/dbt-DuckDB-orange)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

🇺🇸 [Read in English](README.md)

> 🚧 **Construído em público, uma camada por pull request.** As cinco camadas funcionam de ponta a
> ponta (Passos 0–5). O dashboard é o próximo — veja o [roadmap](docs/roadmap.md) (em inglês).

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

> **A resposta:** sim. A nutrição aumentou a conversão em 60 dias em **+2,39 p.p.** (IC 95% de
> +1,38 a +3,39), cerca de 300 clientes a mais por trimestre, e o intervalo cobre o efeito verdadeiro
> de +2,81 p.p. Um time sem holdout teria reportado **+9,57 p.p.** para os leads de score alto:
> quatro vezes mais que o real. → [memo de decisão](docs/results.md) (em inglês)

![O relatório ingênuo vs. o efeito incremental, com o efeito verdadeiro marcado](docs/img/effect_naive_vs_incremental.png)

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
| **L5** Mensuração ⭐ | Análise pré-registrada: SRM e balanço, estimativa estratificada, ajuste de Lin/HC2, efeito por decil atrás de um teste de heterogeneidade, ingênuo vs. incremental, política de targeting e base de retreino, memo de decisão, recuperação da verdade | ✅ Passo 5 |

Cada armadilha listada no artigo — modelo antes de dado limpo, score que ninguém usa, sobrescrever o
CRM, medir sem holdout — é demonstrada e evitada.
[Como cada uma é tratada →](docs/architecture.md#the-articles-pitfalls-and-where-they-are-handled)

## O que ele faz

`make demo` na escala cheia (≈ 2–3 min num notebook) fecha o circuito, mede o resultado e termina
com um **placar contra a verdade plantada**:

```text
✓ L0 simulate   60,000 leads (15,000 in the launch cohort) · 1,527,708 records in 481 files · 9,432 malformed planted
✓ L1 collect    1,527,708 received · 1,518,276 loaded · 9,432 quarantined · 101,091 UTM values outside the vocabulary
✓ L2 transform  dbt build passed (24 models, 2 seeds, 84 tests, 2 unit tests) · 59,683 contacts from 62,493 lead records
✓ L3 score      logistic v1 · validation AUC 0.736 (challenger 0.729 · rule 0.660) · Brier 0.0604 · top-decile lift 3.1×
✓ L4 activate   12,532 eligible → 8,772 AI nurture / 3,760 holdout (stratified by score decile) · CRM ai_* fields only
  ↳ the loop closes: the world responds to what L4 did
  ✓ L0 respond  8,770 launch leads found on the ESP's ai_nurture list · 43,300 nurture emails · 1,243 subscriptions
  ✓ L1 collect · ✓ L2 transform   outcomes of the launch cohort loaded
✓ L5 measure    SRM ok (p = 0.99) · effect +2.39 p.p. [+1.38, +3.39] (stratified) · naive +2.73 p.p. · gradient by decile: no (Q p = 0.27) → nurture everyone eligible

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
  ✓ 95% CI covers the true effect     +2.39 p.p. [+1.38, +3.39] vs SATE +2.81 p.p. (error −0.8 SE)
  · variance reduction                SE 1.9% smaller than a plain difference: the score already carries the covariates
  · effect by decile vs true uplift   10/10 decile CIs cover the true uplift (flat: 2.1–3.2 p.p.)
  ✓ recommended policy vs top of score  true incremental conversions: everyone 349 · top 1–3 113 · selected 244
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
- **Uma mensuração que resistiria a uma revisão.** O L5 executa o plano pré-registrado, na ordem.
  Um desbalanço na proporção dos braços (SRM) interrompe a análise. A estimativa principal é
  estratificada como o desenho, e o ajuste por regressão aparece ao lado dela, não no lugar. Os
  efeitos por decil passam por um teste de gradiente antes de alguém mirar neles, o que barra uma
  seleção pela "maldição do vencedor": prometia 287 conversões e entregaria 244. O memo recomenda;
  quem muda as regras é uma pessoa. → [resultados](docs/results.md) ·
  [ADR 0010](docs/adr/0010-stratified-primary-lin-adjustment-heterogeneity-gate.md)

## Como rodar

Requer Python 3.11+. Sem contas, sem credenciais, sem custo de nuvem.

```bash
make setup   # cria a .venv e instala
make demo    # roda o pipeline inteiro, camada por camada
make test    # roda os testes
```

```text
$ mos measure         # só o L5: a análise pré-registrada → data/reports/
$ mos scorecard       # avalia L1–L5 contra a verdade plantada pelo simulador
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
  [Desenho do experimento](docs/experiment-design.md) · [Resultados (memo de decisão)](docs/results.md)
  · [Roadmap](docs/roadmap.md)
- Decisões: [ADRs 0001–0010](docs/adr/)

## Créditos

Modelo de camadas e armadilhas de
[*The AI Marketing Stack: Layers, Data Flows and What Each Part Does*](https://resources.rework.com/libraries/ai-for-marketing/ai-marketing-stack)
(Rework, 2026). Todos os dados deste repositório são sintéticos.

## Licença

[MIT](LICENSE) © João Lima
