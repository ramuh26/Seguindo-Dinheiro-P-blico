"""
Estúdio Cívico — Gerador de Boletins & Vídeos Verticais 9:16 (HTML5 -> MP4)
Fiscal do Povo Piraporense — Pirapora / MG

Inspirado em:
- heygen-com/hyperframes (Write HTML, render deterministic MP4)
- pbakaus/impeccable + blader/humanizer (design editorial limpo, tabular-nums, texto direto)
- cloudflare/security-audit-skill (escape HTML contra XSS e proteção contra CSV Formula Injection)
"""

from __future__ import annotations

import html
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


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


def render_civic_reel_html(data: Dict[str, Any]) -> str:
    """
    Gera documento HTML5 9:16 (1080x1920) pronto para visualização, print ou renderização
    determinística em MP4 (padrão HyperFrames), com design editorial de alto contraste.
    """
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
        items_html.append(
            f"""
            <article class="row" style="animation-delay:{delay_ms}ms">
              <div class="row-head">
                <span class="rank">0{idx}</span>
                <span class="supplier">{supplier}</span>
                <span class="amount">{val}</span>
              </div>
              <p class="obj">{obj}</p>
              <div class="meta">Contrato {number} ({yr}) · Fonte: {source}</div>
            </article>
            """
        )

    rows_block = "\n".join(items_html) or '<p class="empty">Nenhum contrato carregado para o período selecionado.</p>'

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=1080, initial-scale=1.0" />
  <title>Boletim Cívico — Fiscal do Povo Piraporense ({period})</title>
  <style>
    :root {{
      --bg: #0B1220;
      --paper: #111A2E;
      --ink: #F8FAFC;
      --muted: #94A3B8;
      --accent: #F59E0B;
      --line: rgba(148, 163, 184, 0.22);
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      background: #05080F;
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
      background: linear-gradient(170deg, #0E172A 0%, #090F1C 100%);
      border: 2px solid var(--line);
      padding: 72px 64px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      position: relative;
      overflow: hidden;
    }}
    .eyebrow {{
      display: inline-flex;
      align-items: center;
      gap: 14px;
      font-size: 24px;
      letter-spacing: 0.14em;
      text-transform: uppercase;
      color: var(--accent);
      font-weight: 700;
    }}
    .eyebrow::before {{
      content: "";
      width: 36px;
      height: 4px;
      background: var(--accent);
    }}
    h1 {{
      margin-top: 24px;
      font-size: 68px;
      line-height: 1.04;
      font-weight: 800;
      letter-spacing: -0.02em;
    }}
    .subtitle {{
      margin-top: 18px;
      font-size: 28px;
      color: var(--muted);
      line-height: 1.35;
    }}
    .kpis {{
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 20px;
      margin-top: 40px;
    }}
    .kpi {{
      background: var(--paper);
      border-top: 4px solid var(--accent);
      padding: 26px 28px;
    }}
    .kpi-label {{
      font-size: 21px;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }}
    .kpi-val {{
      margin-top: 10px;
      font-size: 42px;
      font-weight: 800;
      font-variant-numeric: tabular-nums;
    }}
    .kpi-sub {{
      margin-top: 6px;
      font-size: 20px;
      color: var(--muted);
    }}
    .section-title {{
      margin-top: 44px;
      margin-bottom: 18px;
      font-size: 26px;
      text-transform: uppercase;
      letter-spacing: 0.1em;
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
      border-left: 5px solid var(--accent);
      padding: 22px 26px;
      opacity: 0;
      transform: translateY(20px);
      animation: rise 520ms cubic-bezier(0.22, 1, 0.36, 1) forwards;
    }}
    .row-head {{
      display: grid;
      grid-template-columns: 56px 1fr auto;
      align-items: baseline;
      gap: 14px;
    }}
    .rank {{
      font-size: 26px;
      font-weight: 800;
      color: var(--accent);
      font-variant-numeric: tabular-nums;
    }}
    .supplier {{
      font-size: 26px;
      font-weight: 700;
      color: var(--ink);
    }}
    .amount {{
      font-size: 28px;
      font-weight: 800;
      color: #FDE68A;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }}
    .obj {{
      margin-top: 10px;
      font-size: 22px;
      color: #CBD5E1;
      line-height: 1.35;
    }}
    .meta {{
      margin-top: 10px;
      font-size: 19px;
      color: var(--muted);
    }}
    .foot {{
      border-top: 1px solid var(--line);
      padding-top: 24px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 21px;
      color: var(--muted);
    }}
    .foot strong {{ color: var(--ink); }}
    @keyframes rise {{
      to {{ opacity: 1; transform: translateY(0); }}
    }}
  </style>
</head>
<body>
  <main class="stage" data-format="9:16" data-fps="30" data-duration-sec="12">
    <section>
      <div class="eyebrow">Fiscal do Povo · Pirapora / MG</div>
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
      <div><strong>Transparência Cidadã</strong> · Dados públicos verificáveis</div>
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
) -> Dict[str, Any]:
    """Gera e salva o boletim 9:16 HTML5 pronto para visualização ou render MP4 via HyperFrames/FFmpeg."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    data = collect_civic_bulletin_data(conn, year=year, top_n=5)
    html_content = render_civic_reel_html(data)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = f"_{year}" if year and str(year).isdigit() else "_consolidado"
    out_file = output_dir / f"boletim_civico_pirapora{suffix}_{stamp}.html"
    out_file.write_text(html_content, encoding="utf-8")

    return {
        "ok": True,
        "html_path": str(out_file),
        "ffmpeg_available": bool(shutil.which("ffmpeg")),
        "hyperframes_hint": f'npx hyperframes render "{out_file}" --output "{out_file.with_suffix(".mp4")}"',
        "summary": {
            "contracts_count": data["contracts_count"],
            "emendas_count": data["emendas_count"],
            "alerts_count": data["alerts_count"],
        },
    }
