# Taxonomia de UTM — A Disciplina que Conserta a Atribuição

Sem convenção de UTM, nenhum dashboard do mundo te diz **qual criativo vendeu**.
A taxonomia é rígida de propósito: consistência vale mais que perfeição.

## Regras gerais (inegociáveis)

1. **Tudo minúsculo.** `meta`, nunca `Meta` ou `META` (GA4 diferencia maiúsculas → duplica linhas).
2. **Sem acento, sem espaço.** Separador é `-` dentro do valor e `_` entre blocos.
3. **Todo link pago tem UTM completa.** Sem exceção. Link orgânico importante também.
4. **Use o UTM Builder** (`03-templates/sheets/utm-builder.md`) — nunca digite na mão.

## Os 5 parâmetros

| Parâmetro | O que é | Valores permitidos / formato | Exemplo |
|---|---|---|---|
| `utm_source` | De onde vem | `meta` `google` `tiktok` `youtube` `email` `whatsapp` `afiliado` | `meta` |
| `utm_medium` | Tipo de tráfego | `paid-social` `cpc` `email` `organic` `affiliate` `bio` | `paid-social` |
| `utm_campaign` | Qual campanha | `{produto}_{tipo}_{aaaa-mm}` | `metodox_lancamento_2026-03` |
| `utm_content` | Qual criativo/público | `{criativo}_{publico}` | `vsl-depoimento_lookalike-2` |
| `utm_term` | Público/palavra (opcional) | livre, padronizado | `interesse-empreender` |

### Exemplo de URL completa

```
https://pagina.com/inscricao?utm_source=meta&utm_medium=paid-social&utm_campaign=metodox_lancamento_2026-03&utm_content=vsl-depoimento_lookalike-2
```

## ⭐ O ponto crítico: levar a UTM até o CHECKOUT

O pixel perde a venda porque o checkout mora em domínio de terceiro (Hotmart/Kiwify).
A UTM que morre na página de captura **não atribui venda a criativo**. Solução por plataforma:

### Hotmart
- Use os parâmetros nativos **`src`** e **`sck`** nos links de checkout, espelhando a UTM:
  `?src=meta-lancamento&sck=vsl-depoimento_lookalike-2`
- Ative a **integração nativa de Pixel + API de Conversões** (Ferramentas → Pixel de rastreamento).
- Configure **postback/webhook** de venda aprovada → alimenta a Planilha-Cofre.

### Kiwify / Eduzz / Guru
- Essas plataformas **repassam UTMs** da página para o checkout — garanta que o link do botão
  de compra **carrega os parâmetros da URL da página** (a maioria dos construtores tem opção
  "passar parâmetros de URL"; no Elementor use link dinâmico).
- Ative pixel nativo + webhook de venda.

### Teste de fumaça (5 min, faça sempre)
1. Abra sua página com uma UTM de teste (`utm_content=teste-manual`).
2. Vá até o checkout e verifique se os parâmetros continuam na URL.
3. Faça uma compra de teste (ou use o modo sandbox da plataforma).
4. Confira se a venda aparece na plataforma **com a origem de teste**.

Se o passo 2 falhar, **pare tudo e conserte** — nada do que vier depois vai medir certo.

## Governança

- A aba `Config` do UTM Builder é o **dicionário oficial** de valores permitidos.
- Valor novo (nova fonte, novo tipo de criativo)? Adicione primeiro no dicionário, use depois.
- Auditoria mensal: filtre o GA4 por `utm_source` e procure variantes fora do padrão
  (`Meta`, `facebook`, `fb`) → corrija a origem que as gerou.
