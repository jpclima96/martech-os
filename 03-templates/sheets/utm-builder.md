# Spec · UTM Builder (Google Sheets)

**Objetivo:** gerar URLs com UTM válida SEM digitação livre — dropdowns forçam a taxonomia.

## Abas

### 1. `LEIA-ME`
Instruções de uso (3 passos) + link para a taxonomia (`01-blueprint/03-taxonomia-utm.md` resumida).

### 2. `Builder` (a aba de trabalho)

| Col | Campo | Tipo | Regra |
|---|---|---|---|
| A | URL base | Input livre | Validação: começa com `https://` |
| B | utm_source | **Dropdown** (da aba Config) | obrigatório |
| C | utm_medium | **Dropdown** | obrigatório |
| D | Produto | **Dropdown** | vira 1º bloco do campaign |
| E | Tipo de campanha | **Dropdown** (`lancamento`, `perpetuo`, `remarketing`, `captacao`) | 2º bloco |
| F | Ano-mês | Input `aaaa-mm` | validação por regex |
| G | Criativo | Input padronizado | minúsculo, sem espaço (validação) |
| H | Público | Input padronizado | idem |
| I | **URL final** | **Fórmula** | ver abaixo |

**Fórmula da coluna I:**
```
=SE(OU(A2="";B2="";C2="";D2="");"";
  A2 & "?utm_source=" & B2 & "&utm_medium=" & C2 &
  "&utm_campaign=" & D2 & "_" & E2 & "_" & F2 &
  "&utm_content=" & G2 & "_" & H2)
```

**Validação anti-erro (colunas G e H):** dados → validação → fórmula personalizada
`=E(EXATO(G2;MINÚSCULA(G2));ÉERROS(LOCALIZAR(" ";G2)))` — rejeita maiúscula e espaço.

### 3. `Config` (o dicionário oficial)
Colunas: `sources` | `mediums` | `produtos` | `tipos`. É a fonte dos dropdowns.
**Regra de governança:** valor novo entra AQUI primeiro, nunca direto no Builder.

### 4. `Checkout` (Hotmart/Kiwify)
Gera a versão do link de checkout com `src`/`sck` espelhando a UTM:
```
src  = <source>-<tipo>          → ex.: meta-lancamento
sck  = <criativo>_<publico>     → ex.: vsl-depoimento_lookalike-2
```

## Construção do master
1. Criar a planilha com as 4 abas conforme spec.
2. Proteger todas as células exceto inputs (fundo amarelo claro nos inputs).
3. Carregar 3 linhas de exemplo preenchidas.
4. Compartilhar como "qualquer pessoa com o link pode **ver**" → comprador usa "Arquivo → Fazer uma cópia".
