"""
Estúdio Cívico — Gerador de Boletins & Vídeos Verticais 9:16 (HTML5 -> MP4)
Seguindo Dinheiro Público (S.D.P.) — Pirapora / MG

Inspirado em:
- heygen-com/hyperframes (Write HTML, render deterministic MP4)
- pbakaus/impeccable + blader/humanizer (design editorial limpo, tabular-nums, texto direto)
- Curadoria Visual v5.0: Casino Verde & Latão, Frame in a Frame, Regra dos Terços,
  Blob Tracking e 1-bit Dither (@tonesterpaints, @createwithalena, @wxll.hx, @jxframes)
- cloudflare/security-audit-skill (escape HTML contra XSS e proteção contra CSV Formula Injection)
"""

from __future__ import annotations

import html
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

VALID_STYLES = ("casino_editorial", "blob_tracking", "dither_1bit")

_SDP_LOGO_SVG = """
<svg width="56" height="56" viewBox="0 0 512 512" aria-hidden="true">
  <defs>
    <linearGradient id="stBg" x1="12%" y1="10%" x2="88%" y2="90%"><stop offset="0%" stop-color="#264D3E"/><stop offset="100%" stop-color="#0D1F18"/></linearGradient>
    <linearGradient id="stBr" x1="15%" y1="10%" x2="85%" y2="90%"><stop offset="0%" stop-color="#F5D993"/><stop offset="100%" stop-color="#B0812B"/></linearGradient>
  </defs>
  <rect x="20" y="20" width="472" height="472" rx="112" fill="url(#stBg)" stroke="#DFB460" stroke-opacity="0.5" stroke-width="8"/>
  <path d="M 314 314 L 386 386" stroke="url(#stBr)" stroke-width="40" stroke-linecap="round"/>
  <circle cx="228" cy="228" r="118" fill="#10251E" stroke="#F7F3EA" stroke-width="28"/>
  <rect x="166" y="242" width="26" height="46" rx="8" fill="#F7F3EA" fill-opacity="0.88"/>
  <rect x="215" y="204" width="26" height="84" rx="8" fill="#F7F3EA"/>
  <rect x="264" y="166" width="26" height="122" rx="8" fill="url(#stBr)"/>
  <rect x="154" y="298" width="148" height="10" rx="5" fill="url(#stBr)"/>
</svg>
"""


def sanitize_csv_cell(value: Any) -> str:
    """
    Neutraliza CSV/Excel Formula Injection (Cloudflare DATA-ISOLATION-AND-LIFECYCLE):
    células iniciadas por =, +, -, @, tab ou CR podem executar fórmulas maliciosas no Excel.
    """
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def format_brl(value: Any) -> str:
    try:
        num = float(value or 0.0)
    except (TypeError, ValueError):
        num = 0.0
    formatted = f"{num:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


def collect_civic_bulletin_data(
    conn: sqlite3.Connection,
    year: Optional[str] = None,
    top_n: int = 5,
) -> Dict[str, Any]:
    """Extrai dados reais e auditáveis do fiscal_povo.db com citações de fonte."""
    old_factory = conn.row_factory
    conn.row_factory = sqlite3.Row
    try:
        if year and str(year).isdigit():
            c_rows = conn.execute(
                "SELECT year, number, supplier, cnpj, modality, object_text, amount, source, url "
                "FROM contracts WHERE year = ? ORDER BY amount DESC LIMIT ?",
                (str(year), top_n),
            ).fetchall()
            tot_row = conn.execute(
                "SELECT COUNT(*) AS qtd, COALESCE(SUM(amount), 0) AS total FROM contracts WHERE year = ?",
                (str(year),),
            ).fetchone()
            period_label = f"Exercício {year}"
        else:
            c_rows = conn.execute(
                "SELECT year, number, supplier, cnpj, modality, object_text, amount, source, url "
                "FROM contracts ORDER BY amount DESC LIMIT ?",
                (top_n,),
            ).fetchall()
            tot_row = conn.execute(
                "SELECT COUNT(*) AS qtd, COALESCE(SUM(amount), 0) AS total FROM contracts"
            ).fetchone()
            period_label = "Base Consolidada"

        em_row = conn.execute(
            "SELECT COUNT(*) AS qtd, COALESCE(SUM(valor), 0) AS total FROM emendas"
        ).fetchone()
        al_row = conn.execute("SELECT COUNT(*) AS qtd FROM alerts").fetchone()
        gz_row = conn.execute("SELECT COUNT(*) AS qtd FROM gazettes").fetchone()

        return {
            "generated_at": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "period_label": period_label,
            "contracts_count": int(tot_row["qtd"] or 0),
            "contracts_total": float(tot_row["total"] or 0.0),
            "emendas_count": int(em_row["qtd"] or 0),
            "emendas_total": float(em_row["total"] or 0.0),
            "alerts_count": int(al_row["qtd"] or 0),
            "gazettes_count": int(gz_row["qtd"] or 0),
            "top_contracts": [dict(r) for r in c_rows],
        }
    finally:
        conn.row_factory = old_factory


def _style_theme_css(style: str) -> str:
    if style == "blob_tracking":
        return """
        :root {
          --bg: #0A0E10;
          --stage-a: #0E1518;
          --stage-b: #080C0E;
          --paper: rgba(16, 26, 30, 0.94);
          --ink: #F3EFE6;
          --muted: #8FA7A3;
          --accent: #E64B2E;
          --amount: #F5D993;
          --line: rgba(230, 75, 46, 0.34);
          --frame-border: rgba(243, 239, 230, 0.16);
        }
        .stage::before {
          content: "";
          position: absolute;
          inset: 28px;
          border: 1.5px dashed rgba(230, 75, 46, 0.42);
          pointer-events: none;
        }
        .row {
          position: relative;
          border: 1.5px solid rgba(230, 75, 46, 0.55);
          border-left: 6px solid var(--accent);
        }
        .row::after {
          content: "TRACK::LOCK";
          position: absolute;
          top: -12px;
          right: 16px;
          background: var(--accent);
          color: #FFFFFF;
          font-family: "Cascadia Mono", Consolas, monospace;
          font-size: 13px;
          font-weight: 700;
          letter-spacing: 0.1em;
          padding: 2px 8px;
        }
        """
    if style == "dither_1bit":
        return """
        :root {
          --bg: #080808;
          --stage-a: #111111;
          --stage-b: #080808;
          --paper: #161616;
          --ink: #F5F5F2;
          --muted: #B8B8B2;
          --accent: #FFFFFF;
          --amount: #FFFFFF;
          --line: rgba(255, 255, 255, 0.30);
          --frame-border: rgba(255, 255, 255, 0.45);
        }
        .stage {
          background-image:
            radial-gradient(rgba(255, 255, 255, 0.11) 1.2px, transparent 1.2px),
            linear-gradient(170deg, #101010 0%, #050505 100%) !important;
          background-size: 10px 10px, 100% 100% !important;
        }
        .kpi, .row {
          border: 2px solid #FFFFFF !important;
          background: #0B0B0B !important;
          box-shadow: 8px 8px 0 #FFFFFF !important;
        }
        """
    # Padrão: casino_editorial (Casino Verde + Latão + Papel 7527 U + Frame in a Frame)
    return """
    :root {
      --bg: #09130F;
      --stage-a: #173329;
      --stage-b: #0D1F18;
      --paper: rgba(23, 50, 40, 0.92);
      --ink: #F5F1E8;
      --muted: #AFC2B8;
      --accent: #DFB460;
      --amount: #F6DC97;
      --line: rgba(223, 180, 96, 0.30);
      --frame-border: rgba(245, 241, 232, 0.16);
    }
    .stage::before {
      content: "";
      position: absolute;
      inset: 28px;
      border: 1.5px solid var(--frame-border);
      pointer-events: none;
    }
    """


def render_civic_reel_html(data: Dict[str, Any], style: str = "casino_editorial") -> str:
    """
    Gera documento HTML5 9:16 (1080x1920) pronto para visualização, print ou renderização
    determinística em MP4 (padrão HyperFrames), com estéticas Casino Editorial, Blob Tracking ou 1-bit Dither.
    """
    chosen_style = style if style in VALID_STYLES else "casino_editorial"
    esc = html.escape
    period = esc(str(data.get("period_label") or "Base Consolidada"))
    gen_at = esc(str(data.get("generated_at") or ""))
    c_count = int(data.get("contracts_count") or 0)
    c_total = esc(format_brl(data.get("contracts_total")))
    e_count = int(data.get("emendas_count") or 0)
    e_total = esc(format_brl(data.get("emendas_total")))
    a_count = int(data.get("alerts_count") or 0)
    g_count = int(data.get("gazettes_count") or 0)

    items_html: List[str] = []
    for idx, c in enumerate(data.get("top_contracts") or [], start=1):
        supplier = esc(str(c.get("supplier") or "Fornecedor não informado")[:62])
        number = esc(str(c.get("number") or "S/N"))
        yr = esc(str(c.get("year") or ""))
        source = esc(str(c.get("source") or "Portal Oficial"))
        obj = esc(str(c.get("object_text") or "")[:110])
        val = esc(format_brl(c.get("amount")))
        delay_ms = 220 + idx * 140
        rank_label = f"[0{idx}]" if chosen_style == "blob_tracking" else f"0{idx}"
        items_html.append(
            f"""
            <article class="row" style="animation-delay:{delay_ms}ms">
              <div class="row-head">
                <span class="rank">{rank_label}</span>
                <span class="supplier">{supplier}</span>
                <span class="amount">{val}</span>
              </div>
              <p class="obj">{obj}</p>
              <div class="meta">Contrato {number} ({yr}) · Fonte: {source}</div>
            </article>
            """
        )

    rows_block = "\n".join(items_html) or '<p class="empty">Nenhum contrato carregado para o período selecionado.</p>'
    style_css = _style_theme_css(chosen_style)

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=1080, initial-scale=1.0" />
  <title>Boletim Cívico — Seguindo Dinheiro Público ({period})</title>
  <style>
    {style_css}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: var(--bg);
      color: var(--ink);
      font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
      display: grid;
      place-items: center;
      min-height: 100vh;
      padding: 24px;
    }}
    .stage {{
      width: 1080px;
      height: 1920px;
      background: linear-gradient(155deg, var(--stage-a) 0%, var(--stage-b) 100%);
      border: 2px solid var(--line);
      padding: 72px 68px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      position: relative;
      overflow: hidden;
      box-shadow: 0 36px 80px -24px rgba(0, 0, 0, 0.72);
    }}
    .brand-bar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 20px;
    }}
    .brand-id {{
      display: inline-flex;
      align-items: center;
      gap: 16px;
    }}
    .eyebrow {{
      display: inline-flex;
      align-items: center;
      gap: 12px;
      font-size: 22px;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      color: var(--accent);
      font-weight: 700;
    }}
    .style-chip {{
      font-family: "Cascadia Mono", Consolas, monospace;
      font-size: 16px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--muted);
      border: 1px solid var(--line);
      padding: 6px 12px;
      border-radius: 6px;
    }}
    h1 {{
      margin-top: 28px;
      font-family: Georgia, "Times New Roman", serif;
      font-size: 68px;
      line-height: 1.04;
      font-weight: 700;
      letter-spacing: -0.02em;
    }}
    .subtitle {{
      margin-top: 18px;
      font-size: 27px;
      color: var(--muted);
      line-height: 1.38;
      max-width: 880px;
    }}
    .kpis {{
      display: grid;
      grid-template-columns: 1.618fr 1fr;
      gap: 20px;
      margin-top: 40px;
    }}
    .kpi {{
      background: var(--paper);
      border: 1px solid var(--frame-border);
      border-top: 4px solid var(--accent);
      padding: 26px 28px;
      box-shadow: 0 18px 36px -22px rgba(0, 0, 0, 0.55);
    }}
    .kpi-label {{
      font-size: 19px;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.09em;
    }}
    .kpi-val {{
      margin-top: 10px;
      font-size: 44px;
      font-weight: 800;
      font-variant-numeric: tabular-nums;
      color: var(--ink);
    }}
    .kpi-sub {{
      margin-top: 6px;
      font-size: 19px;
      color: var(--muted);
    }}
    .section-title {{
      margin-top: 42px;
      margin-bottom: 18px;
      font-size: 24px;
      text-transform: uppercase;
      letter-spacing: 0.12em;
      color: var(--accent);
      font-weight: 700;
    }}
    .list {{
      display: flex;
      flex-direction: column;
      gap: 18px;
      flex: 1;
    }}
    .row {{
      background: var(--paper);
      border: 1px solid var(--frame-border);
      border-left: 5px solid var(--accent);
      padding: 22px 26px;
      opacity: 0;
      transform: translateY(20px);
      animation: rise 520ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
      box-shadow: 0 14px 28px -20px rgba(0, 0, 0, 0.50);
    }}
    .row-head {{
      display: grid;
      grid-template-columns: 74px 1fr auto;
      align-items: baseline;
      gap: 14px;
    }}
    .rank {{
      font-family: "Cascadia Mono", Consolas, monospace;
      font-size: 24px;
      font-weight: 800;
      color: var(--accent);
      font-variant-numeric: tabular-nums;
    }}
    .supplier {{
      font-size: 25px;
      font-weight: 700;
      color: var(--ink);
    }}
    .amount {{
      font-size: 27px;
      font-weight: 800;
      color: var(--amount);
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }}
    .obj {{
      margin-top: 10px;
      font-size: 21px;
      color: var(--ink);
      opacity: 0.86;
      line-height: 1.35;
    }}
    .meta {{
      margin-top: 10px;
      font-size: 18px;
      color: var(--muted);
      font-family: "Cascadia Mono", Consolas, monospace;
    }}
    .foot {{
      border-top: 1px solid var(--line);
      padding-top: 24px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 20px;
      color: var(--muted);
    }}
    .foot strong {{ color: var(--ink); }}
    @keyframes rise {{
      to {{ opacity: 1; transform: translateY(0); }}
    }}
  </style>
</head>
<body>
  <main class="stage" data-format="9:16" data-fps="30" data-duration-sec="12" data-style="{esc(chosen_style)}">
    <section>
      <div class="brand-bar">
        <div class="brand-id">
          {_SDP_LOGO_SVG}
          <div class="eyebrow">Seguindo Dinheiro Público · Pirapora / MG</div>
        </div>
        <span class="style-chip">{esc(chosen_style.replace("_", " "))}</span>
      </div>

      <h1>Raio-X dos Contratos Públicos</h1>
      <p class="subtitle">{period} — Dados extraídos de fontes oficiais municipais e federais (Contass, PNCP e AMM-MG).</p>

      <div class="kpis">
        <div class="kpi">
          <div class="kpi-label">Contratos Monitorados</div>
          <div class="kpi-val">{c_total}</div>
          <div class="kpi-sub">{c_count} registros consolidados</div>
        </div>
        <div class="kpi">
          <div class="kpi-label">Emendas &amp; Atos</div>
          <div class="kpi-val">{e_total}</div>
          <div class="kpi-sub">{e_count} emendas · {g_count} diários · {a_count} sinais</div>
        </div>
      </div>

      <h2 class="section-title">Maiores Contratos Registrados</h2>
      <div class="list">
        {rows_block}
      </div>
    </section>

    <footer class="foot">
      <div><strong>S.D.P. · Transparência Cidadã</strong> · Dados públicos verificáveis</div>
      <div>Gerado em {gen_at}</div>
    </footer>
  </main>
</body>
</html>
"""


def export_civic_bulletin(
    conn: sqlite3.Connection,
    output_dir: Path,
    year: Optional[str] = None,
    style: str = "casino_editorial",
) -> Dict[str, Any]:
    """Gera e salva o boletim 9:16 HTML5 pronto para visualização ou render MP4 via HyperFrames/FFmpeg."""
    chosen_style = style if style in VALID_STYLES else "casino_editorial"
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    data = collect_civic_bulletin_data(conn, year=year, top_n=5)
    html_content = render_civic_reel_html(data, style=chosen_style)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = f"_{year}" if year and str(year).isdigit() else "_consolidado"
    out_file = output_dir / f"boletim_civico_pirapora{suffix}_{chosen_style}_{stamp}.html"
    out_file.write_text(html_content, encoding="utf-8")

    return {
        "ok": True,
        "style": chosen_style,
        "html_path": str(out_file),
        "ffmpeg_available": bool(shutil.which("ffmpeg")),
        "hyperframes_hint": f'npx hyperframes render "{out_file}" --output "{out_file.with_suffix(".mp4")}"',
        "summary": {
            "contracts_count": data["contracts_count"],
            "emendas_count": data["emendas_count"],
            "alerts_count": data["alerts_count"],
            "gazettes_count": data["gazettes_count"],
        },
    }
