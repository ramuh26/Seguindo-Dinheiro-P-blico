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


def _load_pil_font(size: int, bold: bool = False):
    """Carrega fonte legível do Windows/Linux com fallback seguro para a fonte padrão do Pillow."""
    from PIL import ImageFont

    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        try:
            if Path(path).exists():
                return ImageFont.truetype(path, size=size)
        except Exception:
            continue
    return ImageFont.load_default()


def _wrap_text(text: str, max_chars: int, max_lines: int = 3) -> List[str]:
    words = str(text or "").split()
    if not words:
        return []
    lines: List[str] = []
    cur = ""
    for w in words:
        cand = f"{cur} {w}".strip()
        if len(cand) <= max_chars:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w
            if len(lines) >= max_lines - 1:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines and len(" ".join(words)) > sum(len(x) for x in lines) + max_lines:
        lines[-1] = lines[-1][: max(4, max_chars - 3)].rstrip() + "..."
    return lines


def build_dossier_card_png(dossier: Dict[str, Any], city_label: str = "Município Monitorado") -> bytes:
    """
    Gera um Card Editorial PNG 1080x1350 (4:5 ideal para WhatsApp e Instagram)
    em memória, com KPIs, Raio-X CNPJ/Sócios, sinais de atenção e fontes oficiais.
    """
    from io import BytesIO
    from PIL import Image, ImageDraw

    W, H = 1080, 1350
    img = Image.new("RGB", (W, H), "#0F221B")
    draw = ImageDraw.Draw(img)

    # Moldura editorial (Frame in a Frame)
    draw.rectangle([28, 28, W - 28, H - 28], outline="#DFB460", width=2)
    draw.rectangle([42, 42, W - 42, H - 42], outline="#284A3D", width=1)

    f_eyebrow = _load_pil_font(24, bold=True)
    f_title = _load_pil_font(44, bold=True)
    f_sub = _load_pil_font(24, bold=False)
    f_kpi_lbl = _load_pil_font(19, bold=True)
    f_kpi_val = _load_pil_font(32, bold=True)
    f_sec = _load_pil_font(22, bold=True)
    f_body = _load_pil_font(22, bold=False)
    f_body_b = _load_pil_font(22, bold=True)
    f_foot = _load_pil_font(19, bold=False)

    # Cabeçalho
    draw.text((76, 72), f"SEGUINDO DINHEIRO PÚBLICO  ·  {city_label.upper()}", fill="#DFB460", font=f_eyebrow)
    draw.text((76, 108), "BOLETIM CÍVICO FORENSE", fill="#9BB3A8", font=f_kpi_lbl)

    entidade = str(dossier.get("entidade") or "Entidade Monitorada").strip()
    doc = str(dossier.get("doc") or "").strip()
    y = 148
    for line in _wrap_text(entidade, max_chars=34, max_lines=2):
        draw.text((76, y), line, fill="#F5F1E8", font=f_title)
        y += 52
    if doc:
        draw.text((76, y + 4), f"Documento / CNPJ: {doc}", fill="#DFB460", font=f_sub)
        y += 38

    # Faixa de 3 KPIs
    y += 18
    totals = dossier.get("totals") or {}
    kpis = [
        ("CONTRATOS", format_brl(totals.get("contratos_valor", 0)), f"{int(totals.get('contratos_qtd', 0))} registro(s)"),
        ("PAGO EM DESPESAS", format_brl(totals.get("despesas_valor", 0)), f"{int(totals.get('despesas_qtd', 0))} empenho(s)"),
        ("SINAIS DE ATENÇÃO", str(int(totals.get("alertas_qtd", 0))), "alertas registrados"),
    ]
    card_w = (W - 152 - 32) // 3
    for i, (lbl, val, sub) in enumerate(kpis):
        x0 = 76 + i * (card_w + 16)
        draw.rounded_rectangle([x0, y, x0 + card_w, y + 132], radius=12, fill="#163026", outline="#2E5647", width=2)
        draw.rectangle([x0, y, x0 + card_w, y + 5], fill="#DFB460" if i < 2 else "#E66B4F")
        draw.text((x0 + 18, y + 18), lbl, fill="#9BB3A8", font=f_kpi_lbl)
        draw.text((x0 + 18, y + 50), val[:18], fill="#F5F1E8", font=f_kpi_val)
        draw.text((x0 + 18, y + 94), sub, fill="#AFC2B8", font=f_foot)

    y += 164

    # Bloco Raio-X CNPJ & Sócios (se disponível)
    profile = dossier.get("profile") or {}
    draw.text((76, y), "RAIO-X CADASTRAL & QUADRO SOCIETÁRIO", fill="#DFB460", font=f_sec)
    y += 36
    draw.rounded_rectangle([76, y, W - 76, y + 235], radius=12, fill="#142B22", outline="#284A3D", width=1)
    if profile:
        situacao = profile.get("situacao_cadastral") or "Não informada"
        abertura = profile.get("data_inicio_atividade") or "N/D"
        capital = format_brl(profile.get("capital_social", 0))
        cnae = (profile.get("cnae_principal_descricao") or "")[:68]
        qsa = profile.get("qsa") or []
        socios_txt = ", ".join(s.get("nome", "") for s in qsa[:3] if s.get("nome")) or "Sem sócios listados na base pública"
        draw.text((98, y + 18), f"Situação: {situacao}   ·   Abertura: {abertura}   ·   Capital: {capital}", fill="#F5F1E8", font=f_body_b)
        if cnae:
            draw.text((98, y + 54), f"CNAE: {cnae}", fill="#C8D6CE", font=f_body)
        sy = y + 96
        draw.text((98, sy), "Sócios (QSA):", fill="#DFB460", font=f_kpi_lbl)
        sy += 28
        for sline in _wrap_text(socios_txt, max_chars=74, max_lines=2):
            draw.text((98, sy), sline, fill="#F5F1E8", font=f_body)
            sy += 30
        risks = dossier.get("forensic_risks") or []
        if risks:
            r0 = risks[0]
            draw.text((98, y + 188), f"SINAL: {str(r0.get('alert_type') or '')[:64]}", fill="#F29B7E", font=f_body_b)
    else:
        draw.text((98, y + 30), "Ficha cadastral da Receita Federal não consultada ou entidade sem CNPJ.", fill="#AFC2B8", font=f_body)
        draw.text((98, y + 66), "Use 'Raio-X CNPJ' no painel lateral para enriquecer com BrasilAPI / ReceitaWS.", fill="#8DA89C", font=f_foot)

    y += 264

    # Bloco Principais Contratos / Evidências
    draw.text((76, y), "PRINCIPAIS REGISTROS & EVIDÊNCIAS", fill="#DFB460", font=f_sec)
    y += 36
    contratos = dossier.get("contratos") or []
    alertas = dossier.get("alertas") or []
    items_to_show = []
    for c in contratos[:3]:
        items_to_show.append((
            f"Contrato {c.get('number') or 'S/N'} ({c.get('year') or ''})",
            format_brl(c.get("amount", 0)),
            str(c.get("object_text") or c.get("modality") or "Sem objeto detalhado")[:88],
        ))
    if not items_to_show:
        for a in alertas[:3]:
            items_to_show.append((
                f"Alerta [{a.get('level') or 'ATENÇÃO'}] {a.get('rule') or ''}",
                "",
                str(a.get("reason") or "")[:88],
            ))
    if not items_to_show:
        items_to_show.append(("Base local", "", "Consulte o painel completo do S.D.P para detalhes."))

    for head_txt, val_txt, desc_txt in items_to_show[:3]:
        draw.rounded_rectangle([76, y, W - 76, y + 114], radius=10, fill="#163026", outline="#284A3D", width=1)
        draw.rectangle([76, y, 83, y + 114], fill="#DFB460")
        draw.text((100, y + 14), head_txt[:52], fill="#F5F1E8", font=f_body_b)
        if val_txt:
            draw.text((W - 310, y + 14), val_txt, fill="#F6DC97", font=f_body_b)
        for idx_l, dline in enumerate(_wrap_text(desc_txt, max_chars=74, max_lines=2)):
            draw.text((100, y + 48 + idx_l * 26), dline, fill="#C8D6CE", font=f_foot)
        y += 128

    # Rodapé
    draw.line([(76, H - 108), (W - 76, H - 108)], fill="#2E5647", width=2)
    gen_at = datetime.now().strftime("%d/%m/%Y %H:%M")
    draw.text((76, H - 90), "S.D.P. · Transparência Cidadã  |  Dados públicos verificáveis (Portal Oficial / BrasilAPI)", fill="#AFC2B8", font=f_foot)
    draw.text((76, H - 62), f"Gerado em {gen_at}  ·  Confira sempre a fonte oficial antes de tirar conclusões.", fill="#8DA89C", font=f_foot)

    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def build_dossier_pdf(dossier: Dict[str, Any], city_label: str = "Município Monitorado") -> bytes:
    """
    Gera um Dossiê Forense / Boletim Cívico em PDF (A4) via ReportLab em memória,
    pronto para compartilhamento, protocolo ou audiência pública.
    """
    from io import BytesIO
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=f"Boletim Cívico S.D.P — {dossier.get('entidade') or 'Entidade'}",
    )
    styles = getSampleStyleSheet()
    st_eyebrow = ParagraphStyle("Eyebrow", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#5B6B63"), spaceAfter=4)
    st_title = ParagraphStyle("TitleSDP", parent=styles["Heading1"], fontSize=17, leading=21, textColor=colors.HexColor("#10251E"), spaceAfter=6)
    st_h2 = ParagraphStyle("H2SDP", parent=styles["Heading2"], fontSize=11.5, leading=15, textColor=colors.HexColor("#173329"), spaceBefore=12, spaceAfter=6)
    st_body = ParagraphStyle("BodySDP", parent=styles["Normal"], fontSize=9.2, leading=13, textColor=colors.HexColor("#1E2924"))
    st_small = ParagraphStyle("SmallSDP", parent=styles["Normal"], fontSize=8, leading=11, textColor=colors.HexColor("#52615A"))

    esc = html.escape
    story = []
    gen_at = datetime.now().strftime("%d/%m/%Y %H:%M")
    entidade = str(dossier.get("entidade") or "Entidade Monitorada")
    doc_id = str(dossier.get("doc") or "Não informado")
    totals = dossier.get("totals") or {}

    story.append(Paragraph(f"SEGUINDO DINHEIRO PÚBLICO (S.D.P.) · {esc(city_label.upper())} · GERADO EM {esc(gen_at)}", st_eyebrow))
    story.append(Paragraph(f"Dossiê Forense: {esc(entidade)}", st_title))
    story.append(Paragraph(f"<b>CNPJ / Documento:</b> {esc(doc_id)}", st_body))
    story.append(Spacer(1, 8))

    kpi_table = Table(
        [
            ["Contratos", "Total em Contratos", "Pagamentos", "Total Pago", "Alertas"],
            [
                str(int(totals.get("contratos_qtd", 0))),
                format_brl(totals.get("contratos_valor", 0)),
                str(int(totals.get("despesas_qtd", 0))),
                format_brl(totals.get("despesas_valor", 0)),
                str(int(totals.get("alertas_qtd", 0))),
            ],
        ],
        colWidths=[2.6 * cm, 4.1 * cm, 2.7 * cm, 4.1 * cm, 2.5 * cm],
    )
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173329")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F4F6F5")),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 1), (-1, 1), 9.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5D0")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(kpi_table)

    profile = dossier.get("profile") or {}
    if profile:
        story.append(Paragraph("1. Raio-X Cadastral e Quadro Societário (QSA)", st_h2))
        story.append(Paragraph(
            f"<b>Razão Social:</b> {esc(str(profile.get('razao_social') or entidade))}<br/>"
            f"<b>Situação Cadastral:</b> {esc(str(profile.get('situacao_cadastral') or 'N/D'))} · "
            f"<b>Abertura:</b> {esc(str(profile.get('data_inicio_atividade') or 'N/D'))} · "
            f"<b>Capital Social:</b> {esc(format_brl(profile.get('capital_social', 0)))}<br/>"
            f"<b>CNAE Principal:</b> {esc(str(profile.get('cnae_principal_codigo') or ''))} — {esc(str(profile.get('cnae_principal_descricao') or 'N/D'))}<br/>"
            f"<b>Endereço:</b> {esc(str(profile.get('logradouro') or ''))} — {esc(str(profile.get('municipio') or ''))}/{esc(str(profile.get('uf') or ''))} (CEP {esc(str(profile.get('cep') or 'N/D'))})<br/>"
            f"<b>Fonte Cadastral:</b> {esc(str(profile.get('provider') or 'Receita Federal'))} ({esc(str(profile.get('source_url') or ''))})",
            st_body,
        ))
        qsa = profile.get("qsa") or []
        if qsa:
            story.append(Spacer(1, 4))
            qsa_rows = [["Sócio / Administrador", "Qualificação"]]
            for s in qsa[:12]:
                qsa_rows.append([str(s.get("nome") or ""), str(s.get("qualificacao") or "")])
            t_qsa = Table(qsa_rows, colWidths=[10.5 * cm, 5.5 * cm])
            t_qsa.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEEC")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5D0")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(t_qsa)

    risks = (dossier.get("forensic_risks") or []) + (dossier.get("alertas") or [])
    if risks:
        story.append(Paragraph("2. Sinais de Atenção & Cruzamentos Forenses", st_h2))
        for r in risks[:10]:
            lvl = esc(str(r.get("level") or "ATENÇÃO"))
            title_r = esc(str(r.get("alert_type") or r.get("rule") or "Sinal de auditoria"))
            reason = esc(str(r.get("reason") or ""))
            ev = esc(str(r.get("evidence") or ""))
            story.append(Paragraph(f"<b>[{lvl}] {title_r}:</b> {reason}" + (f" <i>({ev})</i>" if ev else ""), st_body))
            story.append(Spacer(1, 3))

    timeline = dossier.get("timeline") or []
    if timeline:
        story.append(Paragraph("3. Linha do Tempo Forense", st_h2))
        tl_rows = [["Data", "Tipo", "Evento", "Valor"]]
        for ev in timeline[:18]:
            tl_rows.append([
                str(ev.get("data") or "—")[:12],
                str(ev.get("tipo_label") or ev.get("tipo") or "")[:14],
                str(ev.get("titulo") or "")[:64],
                format_brl(ev.get("valor", 0)) if float(ev.get("valor") or 0) > 0 else "—",
            ])
        t_tl = Table(tl_rows, colWidths=[2.3 * cm, 2.5 * cm, 8.4 * cm, 2.8 * cm])
        t_tl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEEC")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5D0")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(t_tl)

    sources = []
    for c in (dossier.get("contratos") or [])[:8]:
        if c.get("url"):
            sources.append(f"Contrato {c.get('number') or 'S/N'}: {c.get('url')}")
    for d in (dossier.get("despesas") or [])[:5]:
        if d.get("url"):
            sources.append(f"Empenho {d.get('number') or 'S/N'}: {d.get('url')}")
    if profile.get("source_url"):
        sources.append(f"Receita Federal ({profile.get('provider')}): {profile.get('source_url')}")

    if sources:
        story.append(Paragraph("4. Fontes Oficiais Verificáveis", st_h2))
        for src in sources[:12]:
            story.append(Paragraph(f"• {esc(src)}", st_small))

    story.append(Spacer(1, 14))
    story.append(Paragraph(
        "Nota Metodológica: Este boletim consolida dados públicos oficiais. Sinais automáticos de atenção "
        "indicam pontos para verificação cidadã e não constituem acusação definitiva de irregularidade.",
        st_small,
    ))

    doc.build(story)
    return buf.getvalue()


def build_zeladoria_card_png(relato: Dict[str, Any], city_label: str = "Município Monitorado") -> bytes:
    """
    Gera em memória um Card Editorial PNG 1080x1350 (4:5 para Instagram/WhatsApp)
    para um relato da Voz da Rua (Zeladoria Cidadã) com cruzamento de gastos públicos.
    """
    from io import BytesIO
    from PIL import Image, ImageDraw

    W, H = 1080, 1350
    img = Image.new("RGB", (W, H), "#0F221B")
    draw = ImageDraw.Draw(img)

    draw.rectangle([28, 28, W - 28, H - 28], outline="#DFB460", width=2)
    draw.rectangle([42, 42, W - 42, H - 42], outline="#284A3D", width=1)

    f_eyebrow = _load_pil_font(22, bold=True)
    f_title = _load_pil_font(42, bold=True)
    f_sub = _load_pil_font(24, bold=False)
    f_lbl = _load_pil_font(19, bold=True)
    f_val = _load_pil_font(34, bold=True)
    f_body = _load_pil_font(23, bold=False)
    f_body_b = _load_pil_font(23, bold=True)
    f_foot = _load_pil_font(19, bold=False)

    protocolo = str(relato.get("protocolo") or "RUA-0000").strip()
    cat_label = str(relato.get("categoria_label") or relato.get("categoria") or "ZELADORIA").upper()
    status_label = str(relato.get("status") or "PENDENTE").upper()
    bairro = str(relato.get("bairro") or "Bairro não informado").strip()
    endereco = str(relato.get("endereco") or "").strip()
    descricao = str(relato.get("descricao") or "").strip()
    gasto_val = float(relato.get("gasto_relacionado_valor") or 0.0)
    gasto_resumo = str(relato.get("gasto_relacionado_resumo") or "Consulte os contratos da área no S.D.P.").strip()

    draw.text((76, 72), f"S.D.P · VOZ DA RUA · {city_label.upper()}", fill="#DFB460", font=f_eyebrow)
    draw.text((76, 108), f"PROTOCOLO ANÔNIMO: {protocolo}", fill="#9BB3A8", font=f_lbl)

    # Selos de Categoria e Status
    draw.rounded_rectangle([76, 152, 540, 204], radius=10, fill="#1E4638", outline="#DFB460", width=2)
    draw.text((96, 165), cat_label[:28], fill="#F5F1E8", font=f_lbl)

    st_fill = "#204E37" if status_label == "RESOLVIDO" else ("#4E3A18" if status_label == "APROVADO" else "#3C251E")
    draw.rounded_rectangle([560, 152, W - 76, 204], radius=10, fill=st_fill, outline="#DFB460", width=1)
    draw.text((582, 165), f"STATUS: {status_label}", fill="#F6DC97", font=f_lbl)

    y = 236
    for line in _wrap_text(f"Bairro {bairro}", max_chars=32, max_lines=2):
        draw.text((76, y), line, fill="#F5F1E8", font=f_title)
        y += 50
    if endereco:
        for line in _wrap_text(f"Local: {endereco}", max_chars=52, max_lines=2):
            draw.text((76, y + 4), line, fill="#DFB460", font=f_sub)
            y += 34

    y += 22
    draw.rounded_rectangle([76, y, W - 76, y + 320], radius=12, fill="#142B22", outline="#284A3D", width=1)
    draw.text((98, y + 20), "RELATO REGISTRADO PELA COMUNIDADE", fill="#9BB3A8", font=f_lbl)
    dy = y + 58
    for line in _wrap_text(descricao or "Solicitação de zeladoria urbana.", max_chars=60, max_lines=6):
        draw.text((98, dy), line, fill="#F5F1E8", font=f_body)
        dy += 36

    y += 350
    draw.rounded_rectangle([76, y, W - 76, y + 260], radius=12, fill="#163026", outline="#DFB460", width=2)
    draw.text((98, y + 20), "CRUZAMENTO COM O DINHEIRO PÚBLICO", fill="#DFB460", font=f_lbl)
    draw.text((98, y + 56), format_brl(gasto_val) if gasto_val > 0 else "Sem contrato específico localizado", fill="#F6DC97", font=f_val)
    ry = y + 114
    for line in _wrap_text(gasto_resumo, max_chars=62, max_lines=3):
        draw.text((98, ry), line, fill="#C8D6CE", font=f_body_b if ry == y + 114 else f_body)
        ry += 34

    draw.line([(76, H - 108), (W - 76, H - 108)], fill="#2E5647", width=2)
    gen_at = datetime.now().strftime("%d/%m/%Y %H:%M")
    draw.text((76, H - 90), "S.D.P. · Utilidade Pública & Controle Social · Revisado antes da publicação", fill="#AFC2B8", font=f_foot)
    draw.text((76, H - 62), f"Gerado em {gen_at} · Dados anônimos (LGPD) · Fonte: Portal da Transparência", fill="#8DA89C", font=f_foot)

    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
