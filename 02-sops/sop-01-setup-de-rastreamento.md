# SOP-01 · Setup de Rastreamento

> **O gargalo nº 1.** Montar dashboard antes de consertar o rastreamento é passar batom em
> dado-lixo. Este SOP vem SEMPRE primeiro. Tempo estimado: 2–4 horas (uma vez por produto/funil).

## Pré-requisitos

- Acesso admin: Gerenciador de Negócios (Meta), conta de anúncio, plataforma de vendas, GA4, site/página.
- O UTM Builder clonado (`03-templates/sheets/utm-builder.md`).

## Checklist de execução

### Bloco A — Pixel & CAPI (Meta)
- [ ] 1. Criar/confirmar o Pixel no Gerenciador de Eventos.
- [ ] 2. Instalar o Pixel na página de captura e página de obrigado (via GTM ou nativo do construtor).
- [ ] 3. Ativar a **integração nativa** da plataforma de vendas com o Meta (Hotmart: Ferramentas →
       Pixel de rastreamento; Kiwify: Apps → Pixel). Isso liga Pixel **e CAPI** no checkout.
- [ ] 4. Ligar advanced matching (dados hasheados) na configuração do Pixel.
- [ ] 5. Validar no **Test Events**: disparar `PageView` na captura, `Lead` no obrigado,
       `Purchase` numa compra de teste. Confirmar deduplicação (evento aparece 1×, não 2×).

### Bloco B — UTM até o checkout
- [ ] 6. Definir a taxonomia no dicionário do UTM Builder (aba Config).
- [ ] 7. Gerar os links de campanha SEMPRE pelo UTM Builder.
- [ ] 8. Hotmart: espelhar UTM nos parâmetros `src`/`sck` do link de checkout.
       Kiwify/Eduzz: ativar repasse de parâmetros da página → botão de compra.
- [ ] 9. **Teste de fumaça**: navegar com UTM de teste até o checkout e confirmar que os
       parâmetros sobrevivem (ver `01-blueprint/03-taxonomia-utm.md`).

### Bloco C — GA4
- [ ] 10. Criar propriedade GA4 + fluxo de dados do site.
- [ ] 11. Marcar `generate_lead` como conversão (lead na página de obrigado).
- [ ] 12. Ativar coleta de sinais do Google e retenção de dados em 14 meses.

### Bloco D — Postback de vendas → Planilha-Cofre
- [ ] 13. Configurar webhook/postback de "venda aprovada" e "reembolso" na plataforma.
- [ ] 14. Destino: manual (export semanal CSV) ou automático (n8n/Make → Sheets — camada
       avançada/opcional; ver `03-templates/README.md`).
- [ ] 15. Confirmar que a venda de teste apareceu na aba `Vendas` da Planilha-Cofre **com origem**.

## Critério de pronto (Definition of Done)

✅ Compra de teste aparece: (1) na plataforma com `src/sck` corretos, (2) no Test Events do Meta
como `Purchase` deduplicado, (3) na Planilha-Cofre com origem preenchida.

Se qualquer um dos três falhar, o setup NÃO está pronto.

## Erros comuns

| Sintoma | Causa provável |
|---|---|
| Purchase duplicado no Meta | Pixel manual + integração nativa ao mesmo tempo → desligar o manual |
| Venda sem origem na plataforma | Link de checkout sem `src/sck` / repasse de parâmetro desligado |
| GA4 zerado de conversão | Sessão quebra no domínio do checkout — esperado; use a plataforma p/ vendas |
| Match < 50% na reconciliação | CAPI desligada ou advanced matching sem dados |
