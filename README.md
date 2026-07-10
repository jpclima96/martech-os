# Martech OS — Analytics + Social OS para Infoprodutores

> **O sistema de medição pré-pronto para quem vive de lançamento e perpétuo.**
> No infoproduto os números nunca batem: o Meta diz uma coisa, o GA4 diz outra, a Hotmart diz outra.
> O Martech OS resolve **rastreamento, reconciliação e cockpit de lançamento** — sem você precisar
> montar nada do zero.

## O que é (e o que não é)

- **É** um produto martech produtizado: blueprint estratégico + templates prontos + SOPs + diagnóstico.
- **É** IP + configuração de ferramentas que você já usa (Google Sheets, Looker Studio, Notion).
- **NÃO é** um SaaS. Nada é hospedado por nós, nenhum dado seu passa pela gente.
- **NÃO é** curso. É sistema pronto: cada template clona e conecta em menos de 30 minutos,
  e o sistema completo entra no ar em um fim de semana (ver `00-comece-aqui.md`).

## Modelo de negócio

| Camada | O quê | Papel |
|---|---|---|
| **Grátis** | Diagnóstico Martech (6 perguntas) | Lead magnet + qualificação |
| **R$ 97 (único)** | O OS completo: blueprint + templates + SOPs + diagnóstico completo | Tripwire auto-liquidante |
| **Consultoria** | Done-for-you de escopo fechado (começa pelo Setup de Rastreamento) | Receita real |
| **Recorrente (opcional)** | Comunidade + atualizações de templates | Receita contínua |

## Mapa do repositório

```
00-comece-aqui.md  → O guia de implementação do comprador (o fim de semana, na ordem certa)
01-blueprint/      → A estratégia: mapa do stack, árvore de KPI, taxonomia UTM, reconciliação
02-sops/           → Os 4 playbooks operacionais (setup, cockpit, criativo, relatório)
03-templates/      → Especificações de construção dos templates (Sheets, Notion, Looker)
04-diagnostico/    → O quiz: perguntas, lógica de score, estrutura do PDF e o app stateless
05-funil/          → Oferta R$97, sequência de nutrição e métricas do funil
landing/           → Landing de vendas / lista de fundadores (destino da mídia paga)
entrega/           → Área de membros: o que o cliente recebe (URL não-listada)
web/               → Como hospedar as superfícies e preencher os CONFIG
docs/              → Documento de estratégia consolidado (HTML navegável)
```

## Superfícies web (o funil, na prática)

```
Mídia paga → landing/ (lista de fundadores) ─┐
                                             ├→ nutrição → [checkout futuro] → entrega/
Orgânico → 04-diagnostico/app/ (lead) ───────┘
```

Todas são HTML único self-contained. Setup e CONFIG em `web/README.md`.
> **Estado atual:** sem gateway de pagamento — o CTA da landing é **lista de espera / pré-venda**.
> O checkout entra depois; a área de membros (`entrega/`) já está pronta para ser entregue por URL não-listada.

## Ordem de implementação (para o comprador do OS)

1. **SOP-01 Setup de Rastreamento** — sem isso, todo o resto mede lixo. Sempre primeiro.
2. **UTM Builder + Taxonomia** — a disciplina que faz o dado nascer certo.
3. **Planilha-Cofre** — o hub de dados que alimenta tudo.
4. **Cockpit de Lançamento (Looker)** — a visão diária do carrinho aberto.
5. **Notion (operação)** — calendário, KPI tracker e SOPs no dia a dia.

## Regras do produto

- **Conectar e usar em < 30 min** por template. Se precisar de mais, o setup guiado/consultoria existe para isso.
- **Fonte única de verdade para dinheiro = a plataforma de vendas.** Ads é sinal, GA4 é jornada. Nunca some os três.
- **Otimize por margem de contribuição, não por ROAS bruto.**
