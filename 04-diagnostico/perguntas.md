# Diagnóstico Martech — Banco de Perguntas

Todas as respostas mapeiam para 0–3 pontos. Ordem de exibição: perfil → rastreamento → utm →
dashboards → funil → social (a ordem comunica a hierarquia).

## Versão GRÁTIS (6 perguntas)

**P0 · Perfil (sem score)** — "Qual é o seu modelo hoje?"
`Lançamento` / `Perpétuo` / `Recorrência-assinatura` / `Misto` → personaliza textos do resultado.

**P1 · Rastreamento** — "As vendas que o Meta Ads reporta batem com as da sua plataforma (Hotmart/Kiwify)?"
- (0) Nunca comparei
- (1) Nunca batem e não sei por quê
- (2) Divergem, mas sei mais ou menos a razão
- (3) Sei exatamente o papel de cada número e reconcilio toda semana

**P2 · UTM** — "Você sabe qual criativo específico gerou cada venda?"
- (0) Não faço ideia
- (1) Sei só por campanha
- (2) Sei por criativo na captação
- (3) Sim — minha UTM chega até o checkout

**P3 · Dashboards** — "Como você acompanha seus números?"
- (0) Não acompanho / só o saldo da plataforma
- (1) Planilha manual quando dá
- (2) Dashboard que vive desatualizado
- (3) Dashboard automático conectado aos dados

**P4 · Funil** — "Você conhece suas taxas de conversão por etapa (lead → checkout → venda)?"
- (0) Não
- (1) Só o faturamento final
- (2) Algumas etapas
- (3) Funil inteiro medido, com metas por etapa

**P5 · Social** — "Existe um sistema por trás do seu conteúdo?"
- (0) Posto quando dá
- (1) Calendário informal
- (2) Calendário + pilares definidos
- (3) Sistema completo: pilares, teste de criativo e métrica

## Versão COMPLETA (25 perguntas — 5 por pilar)

### Rastreamento & Atribuição (peso 30%)
1. Pixel do Meta dispara `Purchase` na venda? (0 não sei · 1 acho que sim · 2 sim · 3 sim, validado no Test Events)
2. API de Conversões (CAPI) ativa via integração da plataforma? (0–3)
3. Integração nativa plataforma ↔ Meta configurada? (0–3)
4. Postback/webhook de venda aprovada alimenta alguma base sua? (0–3)
5. Com que frequência você reconcilia plataforma × Meta? (0 nunca · 1 já fiz uma vez · 2 todo mês · 3 toda semana com taxa de match)

### UTM & Estrutura de dados (peso 25%)
6. Existe convenção de UTM documentada? (0 não · 1 na cabeça · 2 documentada · 3 documentada + builder)
7. As UTMs seguem padrão consistente (minúsculas, sem variantes)? (0–3)
8. UTM/src/sck chegam até o checkout? (0–3)
9. Você cruza UTM com venda (não só com lead)? (0–3)
10. Links importantes de orgânico/bio também levam UTM? (0–3)

### Dashboards & Medição (peso 20%)
11. Seu dashboard atualiza sozinho? (0 não tenho · 1 manual · 2 semiautomático · 3 automático)
12. Você acompanha CPL/CAC/ROAS/LTV — ou só faturamento? (0–3)
13. Você calcula margem de contribuição (descontando taxa + reembolso)? (0–3)
14. Existe cockpit específico para carrinho aberto? (0–3)
15. Frequência de leitura em campanha ativa? (0 quando lembro · 1 semanal · 2 diária · 3 diária com gatilhos de decisão)

### Funil & Conversão (peso 13%)
16. As etapas do seu funil estão mapeadas? (0–3)
17. Cada etapa tem taxa de conversão medida? (0–3)
18. Existem metas por etapa? (0–3)
19. Você sabe qual etapa vaza mais dinheiro hoje? (0–3)
20. Você testa página/checkout (A/B ou iteração estruturada)? (0–3)

### Social & Conteúdo (peso 12%)
21. Calendário de conteúdo ativo? (0–3)
22. Pilares de conteúdo definidos? (0–3)
23. Teste de criativo estruturado (hipótese → métrica → decisão)? (0–3)
24. Você mede o orgânico até o lead (não só alcance)? (0–3)
25. Vencedores orgânicos viram teste pago sistematicamente? (0–3)

## Mapeamento resposta → recomendação

Cada pergunta com score ≤ 1 aponta para um módulo do OS no roteiro do PDF:

| Pergunta fraca | Módulo recomendado |
|---|---|
| 1–5 | SOP-01 Setup de Rastreamento + guia de reconciliação |
| 6–10 | Taxonomia UTM + UTM Builder |
| 11–15 | Planilha-Cofre + Cockpit/Painel (Looker) + Calculadora de Margem |
| 16–20 | Árvore de KPI + Planner (metas por etapa) |
| 21–25 | Calendário de Conteúdo (Notion) + SOP-03 Teste de Criativo |
