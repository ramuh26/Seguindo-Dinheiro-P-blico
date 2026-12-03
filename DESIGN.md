---
version: "6.0"
name: sdp-lua-cheia-editorial
summary: >
  Identidade visual Lua Cheia (Minimalismo Editorial Suíço / Jurídico Preto & Branco flat,
  derivado de ZachmannPDF / zachmann.law) aplicada ao S.D.P — Seguindo Dinheiro Público
  (Portal Web em templates/index.html e Desktop Tkinter em monitoramento_app.py + ui_intel_modals.py).
  Preserva todas as funcionalidades de auditoria cívica, tabular-nums, zero emojis e compatibilidade
  com temas anteriores selecionáveis em Configurações.

colors:
  # Lua Cheia Claro (padrão)
  bg: "#FFFFFF"
  surface: "#FFFFFF"
  surface-elevated: "#F5F5F5"
  surface-structural: "#E5E4E4"
  bg-dark: "#000000"
  ink: "#000000"
  ink-inverse: "#FFFFFF"
  ink-secondary: "#525252"
  border-hairline: "#E5E4E4"
  border-solid: "#000000"
  positive: "#1B5E20"
  warning: "#B45309"
  danger: "#E74E18"

  # Lua Cheia Noturno ([data-theme="dark"] & lua_cheia_noturno)
  dark-bg: "#000000"
  dark-surface: "#0F0F0F"
  dark-surface-elevated: "#1A1A1A"
  dark-border-hairline: "#2E2E2E"
  dark-border-solid: "#FFFFFF"
  dark-ink: "#FFFFFF"
  dark-ink-secondary: "#B3B3B3"
  dark-positive: "#66BB6A"
  dark-warning: "#FFB74D"
  dark-danger: "#FF6B3D"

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

rounded:
  container: 0px
  button: 3px
  desktop-flat-tab: 2px

components:
  web-topbar:
    backgroundColor: "rgba(255, 255, 255, 0.96)"
    borderBottom: "1px solid #E5E4E4"
  web-hero-divider:
    borderBottom: "7px solid #000000"
  web-metrics-strip:
    backgroundColor: "#F5F5F5"
    border: "2px solid #000000"
    boxShadow: none
  web-nav-tab:
    borderBottom: "2px solid #000000"
    hoverFill: "vertical height 0% -> 100% #000000"
  web-btn-primary:
    border: "4px solid #000000"
    borderRadius: "3px"
    hoverFill: "horizontal width 0% -> 100% #000000"
  web-footer-band:
    backgroundColor: "#000000"
    textColor: "#FFFFFF"
---

# DESIGN.md — S.D.P (`Seguindo Dinheiro Público`) · Estilo Lua Cheia

## 1. Visual Theme & Atmosphere
O **S.D.P — Seguindo Dinheiro Público** adota a direção **Lua Cheia (Minimalismo Editorial Suíço P&B Flat)** herdada de `ZachmannPDF` / `zachmann.law`: superfícies planas em branco puro (`#FFFFFF`) e cinza estrutural (`#F5F5F5`), faixas binárias em preto absoluto (`#000000`), bordas sólidas sem sombras (`box-shadow: none`) e cantos retos (`0px`/`3px`).

## 2. Temas Disponíveis no Desktop (`monitoramento_app.py`)
1. `lua_cheia` (Padrão) — Preto & Branco Editorial (`flat_corners: True`)
2. `lua_cheia_noturno` — Invertido Noturno (`flat_corners: True`)
3. Temas preservados em *Configurações e Temas*: `casino_verde`, `casino_verde_escuro`, `ginkgo_auditoria`, `clean_neutro`, `modo_escuro`, `auditoria_tce`, `pje_tjmg`.
