# Martech OS

**Um stack de marketing com IA em cinco camadas, ponta a ponta e reproduzível — com mensuração de
incrementalidade embutida.**

[![CI](https://github.com/jpclima96/martech-os/actions/workflows/ci.yml/badge.svg)](https://github.com/jpclima96/martech-os/actions/workflows/ci.yml)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue)
![dbt + DuckDB](https://img.shields.io/badge/dbt-DuckDB-orange)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

🇺🇸 [Read in English](README.md)

> 🚧 **Construído em público, uma camada por pull request.** Os Passos 0–1 estão prontos: a
> fundação, o negócio simulado e a camada de coleta. O resto chega em ordem — veja o
> [roadmap](docs/roadmap.md) (em inglês).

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
| **L2** Registro do cliente | Camadas no dbt, identity resolution, contratos de modelo, testes, matriz de sistema de registro | ⏳ Passo 2 |
| **L3** Modelos | Propensão de lead com validação temporal, calibração e model card | ⏳ Passo 3 |
| **L4** Ativação | Reverse ETL com campos dedicados, lotes registrados e reversíveis, gate de consentimento, holdout | ⏳ Passo 4 |
| **L5** Mensuração ⭐ | Pré-registro, poder estatístico, ingênuo vs. incremental, CUPED, CATE, recuperação da verdade | ⏳ Passo 5 |

Cada armadilha listada no artigo — modelo antes de dado limpo, score que ninguém usa, sobrescrever o
CRM, medir sem holdout — é demonstrada e evitada.
[Como cada uma é tratada →](docs/architecture.md#the-articles-pitfalls-and-where-they-are-handled)

## O que já existe

`make demo` na escala cheia (≈ 80 s num notebook):

```text
✓ L0 simulate   60,000 leads (15,000 in the launch cohort) · 1,528,328 records in 481 files · 9,418 malformed planted
✓ L1 collect    1,528,328 received · 1,518,910 loaded · 9,418 quarantined · 101,130 UTM values outside the vocabulary
✓ L2 transform  dbt build passed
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
  [Contratos de dados](docs/data-contracts.md) · [Roadmap](docs/roadmap.md)
- Decisões: [ADRs 0001–0005](docs/adr/)

## Créditos

Modelo de camadas e armadilhas de
[*The AI Marketing Stack: Layers, Data Flows and What Each Part Does*](https://resources.rework.com/libraries/ai-for-marketing/ai-marketing-stack)
(Rework, 2026). Todos os dados deste repositório são sintéticos.

## Licença

[MIT](LICENSE) © João Lima
