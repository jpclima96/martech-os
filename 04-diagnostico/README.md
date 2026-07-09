# Diagnóstico Martech

A única peça de software do OS — **stateless por regra de produto** (ver
`logica-de-score.md`). É lead magnet, momento "uau" e qualificador de consultoria ao mesmo tempo.

## Conteúdo

| Arquivo | O quê |
|---|---|
| `logica-de-score.md` | Princípios, pilares, pesos, faixas e cálculo |
| `perguntas.md` | Banco completo: 6 perguntas (grátis) + 25 (completo) + mapeamento p/ módulos |
| `estrutura-do-pdf.md` | Estrutura dos dois PDFs de resultado |
| `app/index.html` | **App funcional da versão grátis** — HTML único, zero dependência |

## Publicando o app

1. Edite o bloco `CONFIG` no topo do `<script>` em `app/index.html`:
   - `WEBHOOK_URL`: webhook da sua ferramenta de e-mail (ActiveCampaign/RD/Brevo ou um n8n).
     Recebe `POST` JSON com `{nome, email, modelo, score, banda, gargalo, pilares}` —
     use `score`/`gargalo` como campos customizados para **segmentar a nutrição**.
   - `CHECKOUT_URL`: o link do R$97 (o app anexa UTM automaticamente, com o gargalo no
     `utm_content` — você saberá qual dor converteu 😉).
2. Hospede o arquivo em qualquer estático: Netlify, Vercel, GitHub Pages, Cloudflare Pages.
3. Pronto. Sem banco, sem backend, sem manutenção.

## O "PDF" da versão grátis

O botão "Baixar em PDF" usa `window.print()` com folha de estilo de impressão — o navegador
gera o PDF localmente. Zero infra. (O PDF rico de 8–12 páginas é da versão completa, dentro
do R$97 — ver `estrutura-do-pdf.md`.)
