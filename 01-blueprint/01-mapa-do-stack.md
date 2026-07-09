# Mapa do Stack — Arquitetura de Referência D2C (Infoproduto)

O Martech OS **não substitui** as ferramentas que você já usa. Ele entrega a **camada de medição
pronta** e conecta as demais camadas por convenção (UTMs, integrações nativas, planilha-cofre).

## As 6 camadas

| # | Camada | Função | Ferramentas comuns (BR) |
|---|---|---|---|
| 1 | **Aquisição** | Tráfego pago + orgânico | Meta Ads, Google/YouTube Ads, TikTok Ads, IG/YT orgânico |
| 2 | **Captura** | Landing / opt-in / VSL | Elementor, Typebot, páginas da própria plataforma |
| 3 | **Nutrição** | E-mail + WhatsApp | ActiveCampaign, RD Station, Leadlovers, ManyChat |
| 4 | **Conversão** | Checkout + área de membros | Hotmart, Kiwify, Eduzz, Guru, Ticto |
| 5 | **Retenção** | Recorrência, comunidade | Área de membros, Circle, grupo de WhatsApp |
| 6 | **Medição** | Rastreamento + dashboards | **← o Martech OS entrega esta camada pronta** |

## A camada de medição (o que o OS instala)

```
  Meta Ads ──┐
  Google ────┤            ┌──────────────────┐      ┌──────────────┐
  TikTok ────┼─ UTMs ────▶│  PLANILHA-COFRE   │─────▶│    LOOKER     │
             │  Pixel+CAPI│  (Google Sheets)  │      │  (dashboards) │
  Hotmart/ ──┘  src/sck   │  hub de dados +   │      └──────────────┘
  Kiwify        postback  │  reconciliação    │      ┌──────────────┐
                          └──────────────────┘─────▶│    NOTION     │
                                                     │  (operação)   │
                                                     └──────────────┘
```

**Por que essa arquitetura:**

- **Google Sheets como hub**: a plataforma de vendas não tem conector nativo no Looker. A planilha
  é o ponto de encontro dos dados de ads e de vendas — manual no início, automatizável depois (n8n/Make).
- **Looker como visualização**: gratuito, white-label, conecta nativamente ao Sheets.
- **Notion como operação**: calendário, SOPs e tracker vivem onde o trabalho acontece.
- **Quem mantém o software são eles** (Google, Notion) — não você. Zero manutenção de infraestrutura.

## Onde cada dado nasce (e onde ele é confiável)

| Dado | Nasce em | Confiável para |
|---|---|---|
| Investimento, impressões, cliques | Plataforma de ads | Otimização de campanha |
| Sessões, origem, comportamento | GA4 | Jornada e funil |
| **Vendas, faturamento, reembolso** | **Plataforma (Hotmart/Kiwify)** | **Dinheiro — a fonte única de verdade** |
| Leads | Ferramenta de e-mail / plataforma | Contagem de topo de funil |

> ⚠️ **Nunca some vendas de fontes diferentes.** Cada sistema conta com regras próprias de
> atribuição e janela. Dinheiro se conta na plataforma. Ponto.
