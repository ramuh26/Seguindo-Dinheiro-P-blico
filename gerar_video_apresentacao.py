# -*- coding: utf-8 -*-
"""
Gerador de Vídeo Vertical 9:16 (1080x1920) — Apresentação do S.D.P ao Cidadão
Cria 6 cenas editoriais em alta definição com legendas grandes, prévia HTML5
interativa e, quando FFmpeg estiver disponível, narração em pt-BR + MP4 final
pronto para WhatsApp, Instagram Reels e TikTok.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

from PIL import Image, ImageDraw

from civic_studio import _load_pil_font, _wrap_text, format_brl

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "fiscal_povo.db"
CONFIG_PATH = BASE_DIR / "config_cidade.json"
OUT_DIR = BASE_DIR / "boletins_civicos" / "apresentacao_9x16"

W, H = 1080, 1920


def _load_city_summary() -> Dict[str, Any]:
    city = {"city_name": "Sua Cidade", "city_uf": "BR"}
    if CONFIG_PATH.exists():
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if data.get("city_name"):
                city["city_name"] = data["city_name"]
            if data.get("city_uf"):
                city["city_uf"] = data["city_uf"]
        except Exception:
            pass

    stats = {"contratos": 0, "valor_total": 0.0, "diarias": 0, "alertas": 0}
    if DB_PATH.exists():
        try:
            conn = sqlite3.connect(str(DB_PATH))
            for tbl, key in (("contracts", "contratos"), ("diarias", "diarias"), ("alerts", "alertas")):
                has = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tbl,)).fetchone()
                if has:
                    stats[key] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0] or 0)
            has_c = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='contracts'").fetchone()
            if has_c:
                stats["valor_total"] = float(conn.execute("SELECT COALESCE(SUM(amount), 0) FROM contracts").fetchone()[0] or 0.0)
            conn.close()
        except Exception:
            pass
    return {"city": city, "stats": stats}


def _draw_base_frame(scene_idx: int, total_scenes: int, city_label: str, eyebrow: str) -> Tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), "#0B1914")
    draw = ImageDraw.Draw(img)

    # Moldura editorial
    draw.rectangle([28, 28, W - 28, H - 28], outline="#DFB460", width=2)
    draw.rectangle([42, 42, W - 42, H - 42], outline="#234437", width=1)

    # Barra de progresso no topo (estilo Stories / Reels)
    seg_w = (W - 152 - (total_scenes - 1) * 12) // total_scenes
    for i in range(total_scenes):
        x0 = 76 + i * (seg_w + 12)
        fill = "#DFB460" if i <= scene_idx else "#234437"
        draw.rounded_rectangle([x0, 62, x0 + seg_w, 72], radius=5, fill=fill)

    f_eye = _load_pil_font(24, bold=True)
    f_brand = _load_pil_font(20, bold=True)
    draw.text((76, 102), f"S.D.P · {city_label.upper()}", fill="#DFB460", font=f_eye)
    draw.text((76, 134), eyebrow.upper(), fill="#9BB3A8", font=f_brand)
    return img, draw


def _draw_subtitle_box(draw: ImageDraw.ImageDraw, subtitle: str) -> None:
    f_sub = _load_pil_font(34, bold=True)
    draw.rounded_rectangle([64, H - 310, W - 64, H - 96], radius=22, fill="#132920", outline="#DFB460", width=2)
    lines = _wrap_text(subtitle, max_chars=42, max_lines=4)
    y = H - 282
    for line in lines:
        draw.text((96, y), line, fill="#F5F1E8", font=f_sub)
        y += 46


def _render_scenes(summary: Dict[str, Any]) -> List[Dict[str, Any]]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    city = summary["city"]
    stats = summary["stats"]
    city_label = f"{city['city_name']}/{city['city_uf']}"

    c_qtd = stats["contratos"]
    c_val = format_brl(stats["valor_total"]) if stats["valor_total"] > 0 else "milhões em contratos"

    scenes_spec = [
        {
            "id": "cena_01_gancho",
            "duration": 8,
            "eyebrow": "1 · O problema que todo cidadão enfrenta",
            "title": "Para onde vai cada R$ 100 do seu imposto?",
            "cards": [
                ("PORTAL DA TRANSPARÊNCIA COMUM", "Tabelas confusas, siglas técnicas e links difíceis de achar."),
                ("COM O S.D.P. (SEGUINDO DINHEIRO PÚBLICO)", f"{c_qtd:,} contratos ({c_val}) traduzidos em segundos.".replace(",", ".")),
                ("SEM CÓDIGO, SEM COMANDO", "Baixe o SDP.exe e abra com 2 cliques no computador."),
            ],
            "subtitle": "Você já tentou descobrir para onde foi o dinheiro do imposto na sua cidade e desistiu?",
            "narration": "Você já tentou descobrir para onde foi o dinheiro dos seus impostos e acabou desistindo porque o portal era confuso? O Seguindo Dinheiro Público resolve isso com dois cliques.",
        },
        {
            "id": "cena_02_cidadao",
            "duration": 10,
            "eyebrow": "2 · Visão do Cidadão",
            "title": "Clareza imediata na primeira tela",
            "cards": [
                ("DE CADA R$ 100 GASTOS NA CIDADE", "Saúde, Educação, Obras e Administração em barras clicáveis."),
                ("EQUIVALÊNCIA NA VIDA REAL", "Veja quantas cestas básicas, consultas ou kits escolares o valor representa."),
                ("MODO AUDIÊNCIA PÚBLICA", "Tela limpa com letra grande para projetar em reuniões e transmissões."),
            ],
            "subtitle": "Na Visão do Cidadão, você entende quanto foi para saúde, educação e obras em segundos.",
            "narration": "Logo na primeira tela, a Visão do Cidadão traduz tudo: de cada cem reais gastos pela prefeitura, você vê quanto foi para saúde, educação e obras, já comparado com cestas básicas e consultas médicas.",
        },
        {
            "id": "cena_03_raiox",
            "duration": 12,
            "eyebrow": "3 · Radar Forense (Ctrl+K)",
            "title": "Raio-X completo de empresas e sócios",
            "cards": [
                ("BUSCA GLOBAL INSTANTÂNEA (CTRL+K)", "Digite o nome da empresa, político ou obra e ache tudo na hora."),
                ("RAIO-X CNPJ & QUADRO SOCIETÁRIO", "Data de abertura, capital social, sócios em comum e alerta de empresa recém-aberta."),
                ("LINHA DO TEMPO FORENSE", "Abertura do CNPJ → Contrato → Aditivos → Pagamentos com link oficial."),
            ],
            "subtitle": "Com 1 clique você vê o Raio-X do CNPJ, quem são os sócios e toda a linha do tempo.",
            "narration": "Quer conferir uma empresa ou contrato? Com um clique você abre o Raio-X do CNPJ, vê quem são os sócios, se existem sócios em comum e acompanha toda a linha do tempo dos pagamentos.",
        },
        {
            "id": "cena_04_mapa",
            "duration": 12,
            "eyebrow": "4 · Mapa de Obras Conectado",
            "title": "Cada obra ligada ao dinheiro e às notícias",
            "cards": [
                ("MAPA INTERATIVO DO BAIRRO", "Creches, postos de saúde, pavimentação e reformas no mapa da cidade."),
                ("QUEM DESTINOU O RECURSO?", "Veja emendas parlamentares, emendas Pix, convênios e empenhos pagos."),
                ("NOTÍCIAS E PORTAL OFICIAL", "Links diretos para conferir notícias da prefeitura e boletins de medição."),
            ],
            "subtitle": "O Mapa de Obras conecta a obra do seu bairro às emendas, pagamentos e notícias oficiais.",
            "narration": "No Mapa de Obras, você clica na obra do seu bairro e vê tudo conectado: quem destinou o recurso, quanto já foi pago e os links para as notícias oficiais.",
        },
        {
            "id": "cena_05_voz_rua",
            "duration": 12,
            "eyebrow": "5 · Voz da Rua & Ação Cidadã",
            "title": "Do buraco na rua ao Instagram revisado",
            "cards": [
                ("RELATO ANÔNIMO (LGPD)", "Envie foto ou vídeo de buraco, mato ou alagamento sem CPF e sem metadados GPS."),
                ("FILA DE MODERAÇÃO HUMANA", "Nada posta sozinho: o dono da página revisa, edita a legenda e aprova."),
                ("CARD WHATSAPP + PEDIDO LAI", "Exporte Card PNG pronto ou gere Pedido de Informação (Lei 12.527/2011) em 1 clique."),
            ],
            "subtitle": "Envie problemas da sua rua de forma anônima, gere Cards para WhatsApp ou Pedidos pela LAI.",
            "narration": "E na aba Voz da Rua, qualquer morador envia foto ou vídeo de forma anônima. Tudo passa pela sua revisão antes de ir para o Instagram, e você ainda gera um pedido oficial pela Lei de Acesso à Informação em um clique.",
        },
        {
            "id": "cena_06_brasil",
            "duration": 10,
            "eyebrow": "6 · Gratuito e Aberto para Todo o Brasil",
            "title": "Funciona em qualquer município",
            "cards": [
                ("BOTÃO 'TROCAR CIDADE'", "Configure sua cidade, UF, código IBGE e portais da Prefeitura e Câmara."),
                ("CÓDIGO ABERTO NO GITHUB", "ramuh26/Seguindo-Dinheiro-P-blico — baixe, use e compartilhe."),
                ("COMECE HOJE MESMO", "Transparência cidadã simples, visual e verificável."),
            ],
            "subtitle": "Clique em Trocar Cidade e fiscalize o seu município também. Gratuito e aberto no GitHub!",
            "narration": "O melhor é que funciona em qualquer cidade do Brasil. Clique em Trocar Cidade, baixe gratuitamente no GitHub e comece a fiscalizar o seu município hoje mesmo.",
        },
    ]

    f_title = _load_pil_font(54, bold=True)
    f_card_k = _load_pil_font(22, bold=True)
    f_card_v = _load_pil_font(30, bold=False)

    rendered = []
    for idx, sc in enumerate(scenes_spec):
        img, draw = _draw_base_frame(idx, len(scenes_spec), city_label, sc["eyebrow"])
        y = 200
        for line in _wrap_text(sc["title"], max_chars=24, max_lines=3):
            draw.text((76, y), line, fill="#F5F1E8", font=f_title)
            y += 64

        y += 34
        for c_title, c_body in sc["cards"]:
            draw.rounded_rectangle([76, y, W - 76, y + 250], radius=18, fill="#152E24", outline="#2E5647", width=2)
            draw.rectangle([76, y + 18, 86, y + 232], fill="#DFB460")
            draw.text((110, y + 24), c_title, fill="#DFB460", font=f_card_k)
            by = y + 70
            for bline in _wrap_text(c_body, max_chars=44, max_lines=4):
                draw.text((110, by), bline, fill="#E8EFEA", font=f_card_v)
                by += 40
            y += 282

        _draw_subtitle_box(draw, sc["subtitle"])
        out_png = OUT_DIR / f"{sc['id']}.png"
        img.save(out_png, format="PNG", optimize=True)
        rendered.append({**sc, "png_path": out_png})

    return rendered


def _write_html_preview(scenes: List[Dict[str, Any]]) -> Path:
    slides_js = json.dumps(
        [{"src": s["png_path"].name, "duration": s["duration"], "title": s["title"]} for s in scenes],
        ensure_ascii=False,
    )
    html_content = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <title>Prévia 9:16 — Apresentação S.D.P</title>
  <style>
    body {{ margin:0; background:#070d0a; color:#f5f1e8; font-family:"Segoe UI",system-ui,sans-serif; display:grid; place-items:center; min-height:100vh; padding:16px; }}
    .wrap {{ display:flex; flex-direction:column; align-items:center; gap:12px; }}
    .phone {{ width:min(420px, 92vw); aspect-ratio:9/16; border-radius:24px; overflow:hidden; border:2px solid #dfb460; box-shadow:0 24px 60px rgba(0,0,0,0.65); background:#0b1914; }}
    .phone img {{ width:100%; height:100%; object-fit:cover; display:block; }}
    .controls {{ display:flex; gap:8px; align-items:center; flex-wrap:wrap; }}
    button {{ background:#173329; color:#f5f1e8; border:1px solid #dfb460; border-radius:8px; padding:8px 14px; cursor:pointer; font-weight:600; }}
    button:hover {{ background:#224b3c; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="phone"><img id="slide" src="{scenes[0]['png_path'].name}" alt="Cena S.D.P"></div>
    <div class="controls">
      <button onclick="prev()">◀ Anterior</button>
      <button onclick="togglePlay()" id="playBtn">⏸ Pausar</button>
      <button onclick="next()">Próxima ▶</button>
      <span id="info" style="font-size:0.85rem;color:#afc2b8;"></span>
    </div>
  </div>
  <script>
    const slides = {slides_js};
    let idx = 0, playing = true, timer = null;
    function show(i) {{
      idx = (i + slides.length) % slides.length;
      document.getElementById("slide").src = slides[idx].src;
      document.getElementById("info").textContent = `Cena ${{idx + 1}}/${{slides.length}} · ${{slides[idx].title}}`;
      clearTimeout(timer);
      if (playing) timer = setTimeout(() => show(idx + 1), slides[idx].duration * 1000);
    }}
    function next() {{ show(idx + 1); }}
    function prev() {{ show(idx - 1); }}
    function togglePlay() {{
      playing = !playing;
      document.getElementById("playBtn").textContent = playing ? "⏸ Pausar" : "▶ Reproduzir";
      show(idx);
    }}
    show(0);
  </script>
</body>
</html>"""
    preview_path = OUT_DIR / "preview_9x16.html"
    preview_path.write_text(html_content, encoding="utf-8")
    return preview_path


def _find_ffmpeg() -> str:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return ""


def _synthesize_edge_tts(text: str, out_mp3: Path, voice: str = "pt-BR-AntonioNeural", rate: str = "+4%") -> bool:
    """Gera narração neural limpa e fluida em pt-BR via edge-tts."""
    try:
        import edge_tts

        async def _run():
            comm = edge_tts.Communicate(text, voice=voice, rate=rate)
            await comm.save(str(out_mp3))

        asyncio.run(_run())
        return out_mp3.exists() and out_mp3.stat().st_size > 1000
    except Exception:
        return False


def _synthesize_windows_tts(text: str, out_wav: Path) -> bool:
    """Usa síntese de voz nativa do Windows (System.Speech) sem custo e offline."""
    if sys.platform != "win32":
        return False
    safe_txt = text.replace("'", "''")
    ps_cmd = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$v = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'pt*' } | Select-Object -First 1; "
        "if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }; "
        "$s.Rate = 1; "
        f"$s.SetOutputToWaveFile('{str(out_wav)}'); "
        f"$s.Speak('{safe_txt}'); "
        "$s.Dispose()"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True)
    return res.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 1000


def _build_mp4(scenes: List[Dict[str, Any]], ffmpeg_exe: str, voice: str = "pt-BR-AntonioNeural") -> Path:
    clips: List[Path] = []
    for sc in scenes:
        mp3_path = OUT_DIR / f"{sc['id']}.mp3"
        wav_path = OUT_DIR / f"{sc['id']}.wav"
        clip_path = OUT_DIR / f"{sc['id']}.mp4"

        audio_path: Path | None = None
        if _synthesize_edge_tts(sc["narration"], mp3_path, voice=voice):
            audio_path = mp3_path
        elif _synthesize_windows_tts(sc["narration"], wav_path):
            audio_path = wav_path

        cmd = [ffmpeg_exe, "-y", "-loop", "1", "-i", str(sc["png_path"])]
        if audio_path:
            cmd += [
                "-i", str(audio_path),
                "-af", "apad=pad_dur=0.6",
                "-c:a", "aac", "-b:a", "160k", "-shortest",
            ]
        else:
            cmd += [
                "-f", "lavfi", "-t", str(sc["duration"]),
                "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-c:a", "aac", "-t", str(sc["duration"]),
            ]

        cmd += [
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30",
            "-vf", "scale=1080:1920", "-movflags", "+faststart",
            str(clip_path),
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        clips.append(clip_path)

    concat_file = OUT_DIR / "concat.txt"
    concat_file.write_text("\n".join(f"file '{c.name}'" for c in clips), encoding="utf-8")
    final_mp4 = OUT_DIR / "apresentacao_sdp_9x16.mp4"
    subprocess.run(
        [ffmpeg_exe, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", "-movflags", "+faststart", str(final_mp4)],
        check=True,
        capture_output=True,
    )
    return final_mp4


def main() -> int:
    parser = argparse.ArgumentParser(description="Gera vídeo vertical 9:16 de apresentação do S.D.P.")
    parser.add_argument("--preview-only", action="store_true", help="Gera apenas as 6 cenas PNG e a prévia HTML5.")
    parser.add_argument("--voice", default="pt-BR-AntonioNeural", help="Voz neural edge-tts (ex: pt-BR-AntonioNeural ou pt-BR-FranciscaNeural).")
    args = parser.parse_args()

    summary = _load_city_summary()
    scenes = _render_scenes(summary)
    preview_path = _write_html_preview(scenes)
    print(f"Cenas 9:16 e prévia geradas em: {preview_path}")

    if args.preview_only:
        return 0

    ffmpeg_exe = _find_ffmpeg()
    if not ffmpeg_exe:
        print("FFmpeg não encontrado. Instale com: python -m pip install imageio-ffmpeg")
        return 1

    final_mp4 = _build_mp4(scenes, ffmpeg_exe, voice=args.voice)
    print(f"Vídeo MP4 pronto para postar: {final_mp4}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
