# Spec · Planner de Lançamento (Google Sheets)

**Objetivo:** metas, cronograma e budget do lançamento em um lugar — e o registro diário de
decisões do Cockpit (SOP-02).

## Abas

### 1. `Metas` (preenchida no D-30)

| Campo | Como definir |
|---|---|
| Faturamento alvo | decisão de negócio |
| Ticket | preço da oferta |
| Vendas necessárias | `faturamento ÷ ticket` |
| Conversão de carrinho esperada | histórico (ou 2% conservador na 1ª vez) |
| **Leads necessários** | `vendas ÷ conversão` |
| CPL máximo | `budget de captação ÷ leads necessários` |
| Budget total e por fase | 60% captação / 25% aquecimento-remarketing / 15% carrinho (padrão inicial) |

> A conta de trás pra frente (faturamento → vendas → leads → CPL máx) é o coração do planner:
> transforma "quero 100k" em um número diário verificável.

### 2. `Cronograma`
Linhas = tarefas por fase (captação D-21→D-1, aquecimento D-7→D0, carrinho D0→D7).
Colunas: fase, tarefa, responsável, prazo, status, dependência.
Pré-carregado com o cronograma-padrão de um lançamento semente (30 linhas).

### 3. `Diário de bordo` (o registro do SOP-02)
Uma linha por dia: `data | fase | leads | cpl_acum | vendas | fato do dia | decisão tomada`.
Vira o histórico que alimenta a retrô e o próximo lançamento.

### 4. `Fechamento`
Realizado vs. meta em todos os KPIs + campos da retrô (3 aprendizados, 1 mudança).
Puxa a margem real da Calculadora (instrução de copiar o resultado, sem link entre arquivos —
robustez > elegância).

## Construção do master
Inputs amarelos, exemplo completo de um lançamento fictício preenchido, `LEIA-ME` com a ordem:
Metas → Cronograma → (rodar SOP-01) → Diário → Fechamento.
