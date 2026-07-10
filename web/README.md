# Superfícies web do Martech OS

Três páginas estáticas, cada uma um HTML único self-contained (zero dependência, zero build).
Hospede em qualquer estático: **Netlify, Vercel, Cloudflare Pages ou GitHub Pages**.

| Superfície | Arquivo | Papel no funil |
|---|---|---|
| **Landing / lista de fundadores** | `landing/index.html` | Destino da mídia paga · captura lead |
| **Diagnóstico grátis** | `04-diagnostico/app/index.html` | Lead magnet · qualificador |
| **Área de membros** | `entrega/index.html` | O que o cliente recebe · URL não-listada |

## Fluxo

```
Mídia paga → landing (lista de fundadores) ─┐
                                            ├─→ nutrição por e-mail → (checkout, quando existir) → entrega/
Conteúdo orgânico → diagnóstico (lead) ─────┘
```

## Antes de publicar: preencher os CONFIG

Cada página tem um bloco `CONFIG` no topo do `<script>`. Nada funciona "de verdade" sem preencher.

### `landing/index.html`
```js
PIXEL_ID: ""          // ID do Pixel do Meta (obrigatório p/ mídia paga)
LEAD_WEBHOOK_URL: ""  // webhook da sua ferramenta de e-mail (recebe o lead da lista)
DIAGNOSTICO_URL: ""   // opcional: mostra o CTA secundário do diagnóstico
```
- O Pixel só carrega se `PIXEL_ID` estiver preenchido (seguro para testar local).
- Eventos disparados: `PageView`, `ViewContent` (ao ver a oferta), `Lead` (ao enviar o form).
- O form já **captura e repassa as UTMs** da URL no payload do lead — a taxonomia do próprio
  blueprint, aplicada ao nosso funil.

### `entrega/index.html`
```js
TEMPLATE_LINKS: { cockpit, painelPerpetuo, planilhaCofre, utmBuilder, calcMargem, planner, notion }
DIAGNOSTICO_COMPLETO_URL: ""
```
- Cole o link de **"fazer uma cópia"** de cada master (Google Sheets/Looker/Notion) quando montá-los.
- Link vazio = botão "🔒 Em breve"; preenchido = botão ativo "Fazer uma cópia".
- Tem `noindex` — não aparece em buscas. Publique numa **URL não-listada** e envie manualmente.

## Rastreamento avançado (quando quiser)
A landing usa Pixel no navegador. Para recuperar sinal perdido por iOS/bloqueadores, ative a
**API de Conversões (CAPI)** server-side — o passo a passo é o mesmo do `02-sops/sop-01-setup-de-rastreamento.md`.
Sim: o nosso próprio funil segue o playbook que vendemos.

## Teste local
Abra os arquivos direto no navegador (`file://`) — tudo roda client-side. Para testar UTM na
landing: `landing/index.html?utm_source=meta&utm_medium=paid-social&utm_campaign=teste`.
