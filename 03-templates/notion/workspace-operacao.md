# Spec · Workspace de Operação (Notion)

**Objetivo:** onde o trabalho acontece no dia a dia. 4 databases + home. Distribuído como
template duplicável do Notion (botão "Duplicar").

## Home (página inicial)
Visão da semana: atalhos para os 4 databases, o SOP da vez, e callout com as 3 regras do OS
(fonte de verdade / margem / UTM sempre).

## Database 1 · KPI Tracker

| Propriedade | Tipo |
|---|---|
| Período | data (mês) ou nome do lançamento |
| Modelo | select: `lancamento` / `perpetuo` |
| Cliente | relation → Base de Clientes (p/ freelancer multi-cliente) |
| Investimento, Leads, CPL, Vendas, Receita, Margem % | number |
| Meta batida? | select: 🟢 / 🟡 / 🔴 |
| Aprendizado | text |

Views: **por mês** (tabela), **por cliente** (board), **linha do tempo**.

## Database 2 · Calendário de Conteúdo

| Propriedade | Tipo |
|---|---|
| Data | date |
| Canal | select: `instagram` `tiktok` `youtube` `email` |
| Pilar | select (definidos pelo usuário — ex.: autoridade, prova, bastidor, oferta) |
| Formato | select: `reels` `carrossel` `story` `live` `post` |
| Status | select: 💡 ideia → ✍️ produção → ✅ aprovado → 📤 publicado |
| Gancho | text (o hook — primeiro segundo/primeira linha) |
| CTA | text |
| Link UTM | url (gerado no UTM Builder) |
| Alcance / Salvamentos / Leads | number (preenchido D+3) |
| **Vencedor?** | checkbox — alimenta a fila de teste pago (SOP-03) |

Views: **calendário**, **kanban por status**, **por pilar**, **🏆 vencedores** (filtro checkbox).

## Database 3 · Biblioteca de SOPs
Os 4 SOPs do OS como páginas com checkboxes **duplicáveis por execução** (template button:
"Nova execução do SOP-01"). Propriedades: SOP, cliente, data, executor, status.

## Database 4 · Base de Clientes (freelancer/agência)

| Propriedade | Tipo |
|---|---|
| Cliente | title |
| Produto / nicho | text |
| Modelo | select: lançamento / perpétuo / misto |
| Plataforma | select: hotmart / kiwify / eduzz / outro |
| Status do setup | select: ⬜ pendente → 🔧 rastreamento → 📊 dashboards → ✅ operando |
| Links | url: planilha-cofre, cockpit, painel mensal |
| Fee mensal | number |
| Saúde | select: 🟢 🟡 🔴 (subjetivo, revisado no relatório mensal) |

> Esta base é a semente do salto freelancer → agência: o mesmo workspace opera 1 ou 15 clientes.

## Construção do master
Montar workspace com dados de exemplo (1 cliente fictício, 2 semanas de calendário, 1 execução
de SOP), publicar como template público duplicável.
