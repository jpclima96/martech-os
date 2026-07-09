# Templates — Especificações de Construção

Este diretório contém a **especificação exata** de cada template do OS: abas, colunas, fórmulas,
páginas e gráficos. É o material para construir os masters (que depois são clonados pelos
compradores via "fazer uma cópia").

## Arquitetura

```
Google Sheets (HUB de dados) ──▶ Looker Studio (VISUALIZAÇÃO) 
        │
        └──▶ Notion (OPERAÇÃO: calendário, SOPs, tracker)
```

- O Sheets recebe os dados (vendas da plataforma + ads) — manual no início, automatizável depois.
- O Looker lê o Sheets por conexão nativa (gratuita).
- O Notion organiza o trabalho do dia a dia e não recebe dado bruto.

## ⚠️ Nota de locale (Google Sheets)

As fórmulas das specs usam nomes em **PT-BR** (`SE`, `SOMASES`, `CONT.SES`). Em conta Google
com idioma inglês elas quebram (`IF`, `SUMIFS`, `COUNTIFS`). Construa os masters numa conta
PT-BR e adicione ao LEIA-ME de cada planilha: *"se as fórmulas mostrarem erro, mude o idioma
da planilha em Arquivo → Configurações → Português (Brasil)"*.

## Regra dos 30 minutos

Cada template deve ser **clonável e utilizável em menos de 30 minutos**, com:
1. Aba/página `LEIA-ME` com instruções passo a passo no próprio template.
2. Células de input marcadas em cor (só mexa aqui); fórmulas protegidas.
3. Dados de exemplo pré-carregados que o usuário substitui.

Se o usuário precisa de mais que isso → é caso de **setup guiado (order bump)** ou consultoria.

## Automação (camada avançada — opcional)

Fluxos n8n/Make (ads + vendas → Sheets) **não fazem parte do núcleo do R$97**:
quando a API muda, o fluxo quebra — e manutenção não-remunerada mata produto low-ticket.
São oferecidos como módulo avançado documentado ou implementados via consultoria (paga).

## Índice

| Template | Arquivo | Ferramenta |
|---|---|---|
| UTM Builder | `sheets/utm-builder.md` | Google Sheets |
| Planilha-Cofre / Reconciliação | `sheets/planilha-cofre-reconciliacao.md` | Google Sheets |
| Calculadora de Margem Real | `sheets/calculadora-margem-real.md` | Google Sheets |
| Planner de Lançamento | `sheets/planner-de-lancamento.md` | Google Sheets |
| Workspace de Operação | `notion/workspace-operacao.md` | Notion |
| ⭐ Cockpit de Lançamento | `looker/cockpit-de-lancamento.md` | Looker Studio |
| Painel Perpétuo / Mensal | `looker/painel-perpetuo-mensal.md` | Looker Studio |
