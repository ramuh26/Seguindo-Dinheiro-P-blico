---
version: "6.1"
name: sdp-lua-cheia-azul
summary: >
  Identidade visual Lua Cheia Azul Institucional (#0A2A66) como tema padrão do S.D.P —
  Seguindo Dinheiro Público (Portal Web em templates/index.html, Desktop Tkinter em
  monitoramento_app.py + ui_intel_modals.py e Ícones em app_icon.*), mantendo a paleta
  Preto & Branco (#000000) disponível para troca imediata, ambas com modo Claro e Escuro.

colors:
  # Lua Cheia Azul — Claro (padrão)
  bg: "#FFFFFF"
  surface: "#FFFFFF"
  surface-elevated: "#F3F6FB"
  border-hairline: "#D8E0EE"
  border-solid: "#0A2A66"
  ink: "#0A2A66"
  ink-inverse: "#FFFFFF"
  ink-secondary: "#4A5A75"
  positive: "#1B5E20"
  warning: "#B45309"
  danger: "#E74E18"

  # Lua Cheia Azul — Escuro ([data-theme="dark"] & lua_cheia_azul_noturno)
  dark-blue-bg: "#061126"
  dark-blue-surface: "#0B1B38"
  dark-blue-elevated: "#0F244A"
  dark-blue-border-hairline: "#1F3660"
  dark-blue-border-solid: "#D4E2FA"
  dark-blue-ink: "#FFFFFF"
  dark-blue-ink-secondary: "#A8BDE0"

  # Lua Cheia Preto — Claro e Escuro (alternativa P&B preservada)
  black-light-ink: "#000000"
  black-light-surface-elevated: "#F5F5F5"
  black-dark-bg: "#000000"
  black-dark-surface: "#0F0F0F"

typography:
  web-display:
    fontFamily: "'Barlow Condensed', 'Bahnschrift SemiCondensed', 'Arial Narrow', sans-serif"
    textTransform: uppercase
    letterSpacing: "0.14em a 0.24em"
    fontWeight: 700
  web-body:
    fontFamily: "'Plus Jakarta Sans', 'Segoe UI', system-ui, sans-serif"
    fontWeight: 300
    lineHeight: 1.45
  web-mono:
    fontFamily: "ui-monospace, 'Cascadia Mono', Consolas, monospace"
    fontVariant: tabular-nums
  desktop-display:
    fontFamily: "'Bahnschrift SemiCondensed', sans-serif"
    fontWeight: bold
  desktop-body:
    fontFamily: "'Segoe UI', sans-serif"
    rowHeight: 32px
---

# DESIGN.md — S.D.P (`Seguindo Dinheiro Público`) · Estilo Lua Cheia Azul & P&B

## 1. Visual Theme & Atmosphere
Sistema editorial suíço/jurídico flat (derivado de `ZachmannPDF` / `zachmann.law`), adotando **Azul Institucional Profundo (`#0A2A66`)** como cor estrutural padrão em Desktop, Portal Web e Ícones, com alternância imediata para **Preto & Branco (`#000000`)**, ambos contando com variantes **Claro** e **Escuro**.

## 2. Temas Disponíveis
- **Desktop (`monitoramento_app.py`):**
  1. `lua_cheia_azul` — Lua Cheia Azul — Claro (Padrão)
  2. `lua_cheia_azul_noturno` — Lua Cheia Azul — Escuro
  3. `lua_cheia` — Lua Cheia Preto — Claro
  4. `lua_cheia_noturno` — Lua Cheia Preto — Escuro
  5. Demais temas preservados em *Configurações e Temas*: `casino_verde`, `casino_verde_escuro`, `ginkgo_auditoria`, `clean_neutro`, `modo_escuro`, `auditoria_tce`, `pje_tjmg`.
- **Portal Web (`templates/index.html`):** botão **Paleta: Preto / Azul** (`data-palette`) + botão **Modo escuro / Modo claro** (`data-theme`), cobrindo todas as 4 combinações com persistência em `localStorage`.
