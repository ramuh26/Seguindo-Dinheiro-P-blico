---
version: "7.0"
name: sdp-editorial-lua-cheia
summary: >
  Sistema visual editorial suíço flat do S.D.P — Seguindo Dinheiro Público (Desktop Tkinter,
  Portal Web Flask/HTML e Ícones), com Modo Claro (#FFFFFF + #0C2539) como tema padrão e os 3
  temas noturnos oficiais do Lua Cheia (Azul Cariano, Azul Lunar e Dark Miami) selecionáveis em
  Configurações e Temas.

colors:
  # Modo Claro (padrão)
  modo_claro:
    bg: "#FFFFFF"
    surface: "#FFFFFF"
    surface_elevated: "#F2F7F8"
    surface_hover: "#E5EFF1"
    border_hairline: "#CCE0E3"
    border_solid: "#0C2539"
    ink: "#0C2539"
    ink_inverse: "#FFFFFF"
    ink_secondary: "#355368"
    ink_muted: "#4A6678"
    positive: "#1B5E20"
    warning: "#B45309"
    danger: "#E74E18"

  # Tema 1 — Azul Cariano (Lua Cheia)
  azul_cariano:
    bg: "#0C2539"
    surface: "#133147"
    surface_elevated: "#173B54"
    border: "#2B5566"
    accent: "#B4D7D8"
    ink: "#EEF6F7"
    ink_secondary: "#B4D7D8"
    ink_muted: "#8CB8D0"

  # Tema 2 — Azul Lunar (The Moon)
  azul_lunar:
    bg: "#1B1C30"
    surface: "#292A44"
    surface_elevated: "#313352"
    border: "#434668"
    accent: "#DCE3EF"
    ink: "#F2F4F8"
    ink_secondary: "#B8C0CF"
    ink_muted: "#9AA6BA"

  # Tema 3 — Dark Miami (Matte Ceramic)
  dark_miami:
    bg: "#220B14"
    surface: "#2D101B"
    surface_elevated: "#361321"
    border: "#4B2031"
    accent: "#DCE3EA"
    metallic: "#C8B6AB"
    ink: "#F5F2F0"
    ink_secondary: "#C7B8C0"
    ink_muted: "#C8B6AB"

typography:
  web_display:
    fontFamily: "'Barlow Condensed', 'Bahnschrift SemiCondensed', 'Arial Narrow', sans-serif"
    textTransform: uppercase
    letterSpacing: "0.14em a 0.24em"
    fontWeight: 700
  web_body:
    fontFamily: "'Plus Jakarta Sans', 'Segoe UI', system-ui, sans-serif"
    fontWeight: 400
    lineHeight: 1.45
  web_mono:
    fontFamily: "ui-monospace, 'Cascadia Mono', Consolas, monospace"
    fontVariant: tabular-nums
  desktop_display:
    fontFamily: "'Bahnschrift SemiCondensed', 'Segoe UI', sans-serif"
    fontWeight: bold
  desktop_body:
    fontFamily: "'Segoe UI', sans-serif"
    rowHeight: 32px
---

# DESIGN.md — S.D.P (`Seguindo Dinheiro Público`) · Direção Visual Anti-AI-Slop

## 1. Visual Theme & Atmosphere
Sistema editorial suíço/jurídico *flat* inspirado no padrão **Lua Cheia** (`zachmann.law` / `ZachmannPDF`). Prioriza leitura fria e objetiva de documentos fiscais, contratos, convênios e emendas: zero sombras projetadas, zero gradientes roxo-azul decorativos e zero ruído visual no cabeçalho. O **Modo Claro** abre por padrão para máxima legibilidade diurna em telas de trabalho; os 3 temas escuros oficiais (**Azul Cariano**, **Azul Lunar** e **Dark Miami Matte Ceramic**) vivem exclusivamente dentro de **Configurações e Temas**.

## 2. Color Palette & Roles
Todos os componentes consomem exclusivamente tokens semânticos (`th[...]` no Desktop e variáveis CSS `--bg`, `--surface`, `--border`, `--ink`, `--ink-secondary`, `--ink-muted`, `--accent` no Portal Web):
- **Superfícies:** `--bg` (fundo da janela), `--surface` (cartões e barras de filtro), `--surface-elevated` (linhas alternadas / cabeçalhos auxiliares).
- **Contraste WCAG AA (>= 4.5:1):** textos secundários e auxiliares sobre superfícies escuras devem atingir contraste mínimo de 4,5:1 (ex.: `#8CB8D0` sobre `#133147` em `azul_cariano`).
- **Semântica fiscal:** `--positive` (conformidade / economia), `--warning` (atenção / pendência), `--danger` (sobrepreço / irregularidade crítica).

## 3. Typography Rules
- **Display / Títulos de Seção:** `Barlow Condensed` (Web) / `Bahnschrift SemiCondensed` (Desktop), caixa alta, espaçamento controlado.
- **Corpo e Tabelas:** `Plus Jakarta Sans` peso `400` (Web) e `Segoe UI` (Desktop) para nitidez em monitores Windows 1080p.
- **Valores Monetários e Códigos:** fonte monoespaçada e **`tabular-nums` obrigatório** (`font-variant-numeric: tabular-nums`) em colunas de R$, CPF/CNPJ, datas e KPIs para alinhamento vertical perfeito.

## 4. Component Stylings
- **Cabeçalho Principal (Calm by Default):** barra única e limpa sem botões rápidos de paleta/cor. Acesso a temas centralizado em **Configurações e Temas**.
- **Barras de Filtro (`_register_filter_bar` no Desktop):** sempre registradas para troca dinâmica de tema, com borda de `1px`, campos de entrada usando `window_bg` + `card_value` e botão primário usando `btn_primary_bg` / `btn_primary_fg`.
- **Sub-abas (`FluidRoundedNotebook` / `.nav-strip`):** ocupam 100% da área útil abaixo do banner sem empilhar múltiplos cartões dentro de cartões.
- **Modais de Detalhamento:** herdam o tema ativo (`window_bg`, `card_bg`, `card_value`, `card_title`) e sempre exibem link/botão direto para a fonte primária oficial.

## 5. Layout Principles
- **Drawer Recolhível:** a faixa de resumo/KPIs do topo permanece recolhida por padrão (ou acionável sob demanda), maximizando a altura das tabelas de auditoria.
- **Grade de Espaçamento:** múltiplos de `4px`/`8px` (`padx=10`, `pady=6` em barras; `28px` de respiro lateral no Portal Web).
- **Estados Completos (5 Estados):** carregamento explícito, tabela populada com `tabular-nums`, estado vazio com ação **Limpar busca**, erro inline com ação **Tentar novamente** e foco visível via teclado (`:focus-visible`).

## 6. Depth & Elevation
- **Hierarquia Flat:** separação entre blocos feita por bordas sólidas finas (`1px` estrutural, `2px` a `7px` em cabeçalhos editoriais) e mudança de plano cromático entre `bg` e `surface`, sem `box-shadow` artificial.

## 7. Do's and Don'ts
- **Faça:** usar tokens de tema em todas as barras, botões, árvores (`Treeview`) e modais; preservar `tabular-nums` em todos os números; usar português natural direto em rótulos e mensagens.
- **Não faça:** hardcodear `#FFFFFF`, `#F8FAFC`, `#F1F5F9` ou `#1E293B` dentro de `build_*_tab` ou `open_*_details`; colocar botões de tema no header principal; aninhar cards com bordas redundantes; usar jargões ou emojis excessivos em textos de auditoria.

## 8. Responsive Behavior
- **Desktop:** `Treeview` com barras de rolagem horizontal e vertical, redimensionamento elástico (`expand=True, fill="both"`), modal de configurações rolável via `Canvas` + `<MouseWheel>`.
- **Portal Web:** container fluido até `1240px`, barra de abas horizontal rolável, tabela com `overflow-x: auto` e Floating Pill Dock inferior para navegação rápida em páginas longas.

## 9. Agent Prompt Guide
Ao criar ou editar telas no S.D.P:
1. Leia `DESIGN.md` e use apenas tokens do dicionário `THEMES` (Desktop) ou variáveis `:root[data-theme]` (Web).
2. No Desktop, toda barra de pesquisa/filtro deve ser registrada com `self._register_filter_bar(...)` e re-estilizada automaticamente por `apply_theme()`.
3. Valide os 4 temas (`modo_claro`, `azul_cariano`, `azul_lunar`, `dark_miami`) e rode os testes unitários antes de compilar `SDP.exe`.
