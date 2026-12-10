# -*- coding: utf-8 -*-
"""
S.D.P — Seguindo Dinheiro Público (Launcher Desktop Unificado / Sala de Guerra Editorial)
Inicia o servidor Flask local em uma porta livre e abre a interface web editorial
em janela nativa Windows via PyWebView (Edge WebView2), com fallback para o navegador.
"""

import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from web_app import app, load_city_info

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


def _find_free_port(start_port: int = 5050) -> int:
    """Encontra uma porta TCP local disponível a partir de start_port."""
    for port in range(start_port, start_port + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return 0


def _start_flask(port: int) -> None:
    """Executa o servidor Flask em thread daemon sem reloader."""
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False, threaded=True)


def _wait_server(url: str, timeout: float = 8.0) -> bool:
    """Aguarda o servidor Flask responder antes de abrir a janela."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status < 500:
                    return True
        except Exception:
            time.sleep(0.15)
    return False


def main() -> None:
    """Ponto de entrada do desktop unificado."""
    port = _find_free_port()
    if not port:
        raise RuntimeError("Nenhuma porta TCP local disponível para iniciar o S.D.P.")

    city = load_city_info()
    city_label = f"{city.get('city_name', 'Pirapora')}/{city.get('city_uf', 'MG')}"
    url = f"http://127.0.0.1:{port}/"

    server_thread = threading.Thread(target=_start_flask, args=(port,), daemon=True)
    server_thread.start()
    _wait_server(f"{url}api/resumo")

    try:
        import webview  # type: ignore

        icon_path = BASE_DIR / "app_icon.ico"
        window_kwargs = {
            "title": f"S.D.P — Seguindo Dinheiro Público ({city_label})",
            "url": url,
            "width": 1360,
            "height": 860,
            "min_size": (1024, 680),
        }
        webview.create_window(**window_kwargs)
        try:
            webview.start(
                gui="edgechromium",
                icon=str(icon_path) if icon_path.exists() else None,
            )
        except Exception:
            webview.start()
        return
    except Exception as exc:
        print(f"Aviso: PyWebView indisponível ({exc}). Abrindo S.D.P no navegador em: {url}")
        webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
