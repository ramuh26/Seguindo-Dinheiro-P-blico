"""
Fiscal do Povo - Ferramenta Local de Monitoramento de Contratações Públicas
Município de Pirapora / MG

Fontes e Recursos Validados:
- Portal de Transparência da Prefeitura Municipal de Pirapora (Contass Consultoria)
- Portal da Transparência da Câmara Municipal de Pirapora (Contass Consultoria)
- Emendas Impositivas / Parlamentares (Contass):
  * /emendasparlamentares/getsearchemendasparlamentares
  * /emendaspix/getsearchemendaspix
  * /emendasparlamentares/moredetails/{id_coluna}
- Portal Nacional de Contratações Públicas (PNCP)
- Diário Oficial dos Municípios Mineiros (AMM-MG - Prefeitura de Pirapora)
- Querido Diário (API pública / fallback)
- Exportação nativa em CSV, Excel (.xlsx) e PDF (.pdf) com filtros opcionais por ano e nome/fornecedor
"""

import csv
import io
import json
import logging
import os
import re
import sqlite3
import sys
import threading
import time
import traceback
import unicodedata
import webbrowser
import zipfile
import zlib
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse, quote_plus
from xml.sax.saxutils import escape as xml_escape

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter import scrolledtext
from tkinter.scrolledtext import ScrolledText
import tkinter.font as tkfont

from PIL import Image, ImageDraw, ImageTk



# ============================================================
# SISTEMA DE CONFIGURAÇÕES E TEMAS VISUAIS (NEUTROS & DESCANSO)
# ============================================================

SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_settings.json")

THEMES = {
    "modo_claro": {
        "name": "Modo Claro (Padrão)",
        "desc": "Visual claro editorial de alto contraste sobre fundo branco (#FFFFFF) harmonizado com Azul Cariano (#0C2539).",
        "flat_corners": True,
        "window_bg": "#FFFFFF",
        "header_bg": "#0C2539",
        "header_fg": "#EEF6F7",
        "header_sub_fg": "#B4D7D8",
        "card_bg": "#FFFFFF",
        "card_border": "#0C2539",
        "card_title": "#355368",
        "card_value": "#0C2539",
        "btn_primary_bg": "#0C2539",
        "btn_primary_fg": "#FFFFFF",
        "btn_cancel_bg": "#4A6678",
        "btn_cancel_fg": "#FFFFFF",
        "badge_bg": "#133147",
        "badge_fg": "#EEF6F7",
        "filter_bar_bg": "#FFFFFF",
        "filter_bar_border": "#0C2539",
        "tab_master_bg": "#0C2539",
        "tab_master_tab_bg": "#133147",
        "tab_master_tab_fg": "#D4E8E9",
        "tab_master_tab_sel_bg": "#FFFFFF",
        "tab_master_tab_sel_fg": "#0C2539",
        "tab_sub_bg": "#F2F7F8",
        "tab_sub_tab_bg": "#FFFFFF",
        "tab_sub_tab_fg": "#0C2539",
        "tab_sub_tab_sel_bg": "#0C2539",
        "tab_sub_tab_sel_fg": "#FFFFFF",
        "banner_bg": "#0C2539",
        "banner_fg": "#EEF6F7",
        "banner_sub_fg": "#B4D7D8",
        "tree_bg": "#FFFFFF",
        "tree_fg": "#0C2539",
        "tree_odd_bg": "#F2F7F8",
        "tree_head_bg": "#0C2539",
        "tree_head_fg": "#FFFFFF",
        "tree_sel_bg": "#0C2539",
        "tree_sel_fg": "#FFFFFF",
        "footer_bg": "#0C2539",
        "footer_fg": "#EEF6F7",
    },
    "azul_cariano": {
        "name": "Azul Cariano (Lua Cheia)",
        "desc": "Tema 1 oficial do Lua Cheia: azul petróleo profundo (#0C2539) com superfícies #133147 e acento água fria (#B4D7D8).",
        "flat_corners": True,
        "window_bg": "#0C2539",
        "header_bg": "#071724",
        "header_fg": "#EEF6F7",
        "header_sub_fg": "#B4D7D8",
        "card_bg": "#133147",
        "card_border": "#B4D7D8",
        "card_title": "#B4D7D8",
        "card_value": "#EEF6F7",
        "btn_primary_bg": "#B4D7D8",
        "btn_primary_fg": "#0C2539",
        "btn_cancel_bg": "#2B5566",
        "btn_cancel_fg": "#EEF6F7",
        "badge_bg": "#133147",
        "badge_fg": "#EEF6F7",
        "filter_bar_bg": "#133147",
        "filter_bar_border": "#2B5566",
        "tab_master_bg": "#071724",
        "tab_master_tab_bg": "#133147",
        "tab_master_tab_fg": "#B4D7D8",
        "tab_master_tab_sel_bg": "#B4D7D8",
        "tab_master_tab_sel_fg": "#0C2539",
        "tab_sub_bg": "#0C2539",
        "tab_sub_tab_bg": "#133147",
        "tab_sub_tab_fg": "#B4D7D8",
        "tab_sub_tab_sel_bg": "#B4D7D8",
        "tab_sub_tab_sel_fg": "#0C2539",
        "banner_bg": "#071724",
        "banner_fg": "#EEF6F7",
        "banner_sub_fg": "#B4D7D8",
        "tree_bg": "#0C2539",
        "tree_fg": "#EEF6F7",
        "tree_odd_bg": "#133147",
        "tree_head_bg": "#2B5566",
        "tree_head_fg": "#EEF6F7",
        "tree_sel_bg": "#B4D7D8",
        "tree_sel_fg": "#0C2539",
        "footer_bg": "#071724",
        "footer_fg": "#B4D7D8",
    },
    "azul_lunar": {
        "name": "Azul Lunar (The Moon)",
        "desc": "Tema 2 oficial do Lua Cheia: índigo lunar noturno (#1B1C30) com superfícies #292A44 e acento lunar (#DCE3EF).",
        "flat_corners": True,
        "window_bg": "#1B1C30",
        "header_bg": "#121322",
        "header_fg": "#F2F4F8",
        "header_sub_fg": "#B8C0CF",
        "card_bg": "#292A44",
        "card_border": "#DCE3EF",
        "card_title": "#B8C0CF",
        "card_value": "#F2F4F8",
        "btn_primary_bg": "#DCE3EF",
        "btn_primary_fg": "#1B1C30",
        "btn_cancel_bg": "#373959",
        "btn_cancel_fg": "#F2F4F8",
        "badge_bg": "#292A44",
        "badge_fg": "#F2F4F8",
        "filter_bar_bg": "#292A44",
        "filter_bar_border": "#434668",
        "tab_master_bg": "#121322",
        "tab_master_tab_bg": "#292A44",
        "tab_master_tab_fg": "#B8C0CF",
        "tab_master_tab_sel_bg": "#DCE3EF",
        "tab_master_tab_sel_fg": "#1B1C30",
        "tab_sub_bg": "#1B1C30",
        "tab_sub_tab_bg": "#292A44",
        "tab_sub_tab_fg": "#B8C0CF",
        "tab_sub_tab_sel_bg": "#DCE3EF",
        "tab_sub_tab_sel_fg": "#1B1C30",
        "banner_bg": "#121322",
        "banner_fg": "#F2F4F8",
        "banner_sub_fg": "#B8C0CF",
        "tree_bg": "#1B1C30",
        "tree_fg": "#F2F4F8",
        "tree_odd_bg": "#292A44",
        "tree_head_bg": "#373959",
        "tree_head_fg": "#F2F4F8",
        "tree_sel_bg": "#DCE3EF",
        "tree_sel_fg": "#1B1C30",
        "footer_bg": "#121322",
        "footer_fg": "#B8C0CF",
    },
    "dark_miami": {
        "name": "Dark Miami (Matte Ceramic)",
        "desc": "Tema 3 oficial do Lua Cheia: bordô/ameixa fosco (#220B14) com superfícies #2D101B, subtons frios (#DCE3EA) e metálico (#C8B6AB).",
        "flat_corners": True,
        "window_bg": "#220B14",
        "header_bg": "#15050B",
        "header_fg": "#F5F2F0",
        "header_sub_fg": "#C8B6AB",
        "card_bg": "#2D101B",
        "card_border": "#DCE3EA",
        "card_title": "#C7B8C0",
        "card_value": "#F5F2F0",
        "btn_primary_bg": "#DCE3EA",
        "btn_primary_fg": "#220B14",
        "btn_cancel_bg": "#3D1726",
        "btn_cancel_fg": "#F5F2F0",
        "badge_bg": "#2D101B",
        "badge_fg": "#F5F2F0",
        "filter_bar_bg": "#2D101B",
        "filter_bar_border": "#4B2031",
        "tab_master_bg": "#15050B",
        "tab_master_tab_bg": "#2D101B",
        "tab_master_tab_fg": "#C7B8C0",
        "tab_master_tab_sel_bg": "#DCE3EA",
        "tab_master_tab_sel_fg": "#220B14",
        "tab_sub_bg": "#220B14",
        "tab_sub_tab_bg": "#2D101B",
        "tab_sub_tab_fg": "#C7B8C0",
        "tab_sub_tab_sel_bg": "#DCE3EA",
        "tab_sub_tab_sel_fg": "#220B14",
        "banner_bg": "#15050B",
        "banner_fg": "#F5F2F0",
        "banner_sub_fg": "#C8B6AB",
        "tree_bg": "#220B14",
        "tree_fg": "#F5F2F0",
        "tree_odd_bg": "#2D101B",
        "tree_head_bg": "#3D1726",
        "tree_head_fg": "#F5F2F0",
        "tree_sel_bg": "#DCE3EA",
        "tree_sel_fg": "#220B14",
        "footer_bg": "#15050B",
        "footer_fg": "#C7B8C0",
    },
}

def load_app_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"theme": "modo_claro"}

def save_app_settings(settings):
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.warning(f"Erro ao salvar configurações: {e}")

# ============================================================
# CONFIGURAÇÕES E CONSTANTES
# ============================================================

# Buffer circular em memória com os últimos eventos da sessão para diagnóstico de erros
_RECENT_LOGS = deque(maxlen=150)


class _MemoryLogHandler(logging.Handler):
    """Guarda em memória os logs recentes da sessão para exibição copiável em caso de falha."""

    def emit(self, record):
        try:
            _RECENT_LOGS.append(self.format(record))
        except Exception:
            pass


def record_session_log(message):
    """Registra uma etapa relevante no histórico recente de diagnóstico da sessão."""
    try:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"{ts} [STATUS] {clean_text(message)}" if "clean_text" in globals() else f"{ts} [STATUS] {message}"
        if not _RECENT_LOGS or _RECENT_LOGS[-1] != line:
            _RECENT_LOGS.append(line)
    except Exception:
        pass


# Logger seguro do sistema
logger = logging.getLogger("FiscalDoPovo")
if not logger.handlers:
    _log_fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    _log_handler = logging.StreamHandler(sys.stdout)
    _log_handler.setFormatter(_log_fmt)
    _mem_handler = _MemoryLogHandler()
    _mem_handler.setFormatter(_log_fmt)
    logger.addHandler(_log_handler)
    logger.addHandler(_mem_handler)
    logger.setLevel(logging.INFO)

def _default_city_config():
    return {
        "city_name": "Pirapora",
        "city_uf": "MG",
        "city_ibge": "3151206",
        "subtitulo_app": "Auditoria cívica independente, folha de servidores, emendas e rastreamento do dinheiro público",
        "portal_type": "contass",
        "prefeitura_nome": "Prefeitura Municipal de Pirapora",
        "prefeitura_cnpj": "23539463000121",
        "portal_prefeitura_base": "https://transparencia.pmpirapora.contassconsultoria.com.br",
        "camara_nome": "Câmara Municipal de Pirapora",
        "camara_cnpj": "25213679000128",
        "portal_camara_base": "https://transparencia.cmpirapora.contassconsultoria.com.br",
        "url_camara_site": "https://www.camarapirapora.mg.gov.br",
        "amm_entidade_prefeitura": "7881",
        "url_amm_pesquisa": "https://www.diariomunicipal.com.br/amm-mg/pesquisar",
        "url_atricon_prefeitura": "https://radardatransparencia.atricon.org.br/painel-6/#uf=MG&q=Prefeitura%20municipal%20de%20Pirapora&mun=Pirapora",
        "url_atricon_camara": "https://radardatransparencia.atricon.org.br/painel-6/#uf=MG&q=Camara%20municipal%20de%20Pirapora&mun=Pirapora&e=9415",
        "emendas_estaduais_csv_url": (
            "https://dados.mg.gov.br/dataset/715a1617-078b-4c07-8657-fe16894b62c2/resource/"
            "d85d9a92-dd8e-473d-bcb4-a4f3d13309b1/download/vw_sg_v2_ep_indic_recursos_tw.csv"
        ),
        "microrregiao": [
            "pirapora", "buritizeiro", "lagoa dos patos", "varzea da palma", "sao francisco",
            "lassance", "ibiai", "ponto chique", "santa fe de minas", "sao goncalo do abaete",
            "jequitai", "francisco dumont",
        ],
        "ad_agencies": ["BRASIL84", "POSITIVA COMUNICA", "POWER SOM", "PEQUI MIDIA"],
        "ad_vehicle_rules": [],
    }


def load_city_config():
    """Carrega config_cidade.json externo (ou empacotado) para permitir uso em qualquer cidade."""
    cfg = _default_city_config()
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "config_cidade.json")
    candidates.append(Path(__file__).resolve().parent / "config_cidade.json")
    try:
        candidates.append(Path(sys._MEIPASS) / "config_cidade.json")
    except Exception:
        pass
    for p in candidates:
        if p.exists():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    for k, v in loaded.items():
                        if not str(k).startswith("_") and v is not None:
                            cfg[k] = v
                    break
            except Exception as exc:
                logger.warning(f"Falha ao ler {p}: {exc}")
    return cfg


CITY_CONFIG = load_city_config()

APP_TITLE = "S.D.P"
CURRENT_YEAR = date.today().year
PNCP_FIRST_YEAR = 2021
CITY_NAME = str(CITY_CONFIG.get("city_name") or "Pirapora").strip()
CITY_UF = str(CITY_CONFIG.get("city_uf") or "MG").strip().upper()
CITY_SUBTITULO = str(CITY_CONFIG.get("subtitulo_app") or "Auditoria cívica independente, folha de servidores e rastreamento do dinheiro público").strip()
# Código IBGE (7 dígitos) / prefixo (6 dígitos)
CITY_IBGE = re.sub(r"\D", "", str(CITY_CONFIG.get("city_ibge") or "3151206"))
CITY_IBGE_PREFIX = CITY_IBGE[:6]

PREFEITURA_NAME = str(CITY_CONFIG.get("prefeitura_nome") or f"Prefeitura Municipal de {CITY_NAME}").strip()
PREFEITURA_CNPJ = re.sub(r"\D", "", str(CITY_CONFIG.get("prefeitura_cnpj") or "23539463000121"))
CAMARA_PIRAPORA_CNPJ = re.sub(r"\D", "", str(CITY_CONFIG.get("camara_cnpj") or "25213679000128"))
def _fmt_cnpj_const(digits):
    return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}" if len(digits) == 14 else digits
PREFEITURA_CNPJ_FORMATTED = _fmt_cnpj_const(PREFEITURA_CNPJ)
CAMARA_PIRAPORA_CNPJ_FORMATTED = _fmt_cnpj_const(CAMARA_PIRAPORA_CNPJ)
CAMARA_PIRAPORA_NAME = str(CITY_CONFIG.get("camara_nome") or f"Câmara Municipal de {CITY_NAME}").strip()
URL_CAMARA_PORTAL = str(CITY_CONFIG.get("url_camara_site") or "").strip()
URL_ATRICON_CAMARA = str(CITY_CONFIG.get("url_atricon_camara") or "https://radardatransparencia.atricon.org.br/").strip()
URL_ATRICON_PREFEITURA = str(CITY_CONFIG.get("url_atricon_prefeitura") or "https://radardatransparencia.atricon.org.br/").strip()

CITY_ORGS = [
    {
        "name": PREFEITURA_NAME,
        "cnpj": PREFEITURA_CNPJ,
        "kind": "Poder Executivo",
    },
    {
        "name": CAMARA_PIRAPORA_NAME,
        "cnpj": CAMARA_PIRAPORA_CNPJ,
        "kind": "Poder Legislativo",
    },
]

# Entidades no Diário Oficial dos Municípios Mineiros (AMM-MG)
AMM_ENTIDADE_PREFEITURA = str(CITY_CONFIG.get("amm_entidade_prefeitura") or "").strip()
URL_AMM_PESQUISA = str(CITY_CONFIG.get("url_amm_pesquisa") or "https://www.diariomunicipal.com.br/amm-mg/pesquisar").strip()
URL_AMM_BASE = "https://www.diariomunicipal.com.br"

# Endpoints do Portal da Transparência da Prefeitura (Contass)
URL_PORTAL_BASE = str(CITY_CONFIG.get("portal_prefeitura_base") or "").strip().rstrip("/")
URL_PORTAL_CONTRATOS = f"{URL_PORTAL_BASE}/contratos/getsearchcontratos" if URL_PORTAL_BASE else ""
URL_PORTAL_DETALHES = f"{URL_PORTAL_BASE}/contratos/moredetails/" if URL_PORTAL_BASE else ""
URL_PORTAL_LICITACOES = f"{URL_PORTAL_BASE}/licitacoes/getsearchlicitacoes" if URL_PORTAL_BASE else ""

# Endpoints Adicionais do Portal de Transparência (Contass)
URL_PORTAL_FOLHA = f"{URL_PORTAL_BASE}/folhadepagamentos/getsearchfolhadepagamentos" if URL_PORTAL_BASE else ""
URL_PORTAL_FOLHA_DETALHES = f"{URL_PORTAL_BASE}/folhadepagamentos/moredetails/" if URL_PORTAL_BASE else ""
URL_PORTAL_DIARIAS = f"{URL_PORTAL_BASE}/diarias/getsearchdiarias" if URL_PORTAL_BASE else ""
URL_PORTAL_OBRAS = f"{URL_PORTAL_BASE}/obras/getsearchobras" if URL_PORTAL_BASE else ""
URL_PORTAL_CONVENIOS_REC = f"{URL_PORTAL_BASE}/conveniosrecebidos/getsearchconveniosrecebidos" if URL_PORTAL_BASE else ""
URL_PORTAL_CONVENIOS_CONC = f"{URL_PORTAL_BASE}/conveniosconcedidos/getsearchconveniosconcedidos" if URL_PORTAL_BASE else ""
URL_PORTAL_VEICULOS = f"{URL_PORTAL_BASE}/veiculos/getsearchveiculos" if URL_PORTAL_BASE else ""
URL_PORTAL_RECEITAS = f"{URL_PORTAL_BASE}/receitas/getsearchreceitas" if URL_PORTAL_BASE else ""


# ------------------------------------------------------------
# Reforma v3: Prefeitura + Câmara (portais Contass), Emendas e Origem do Recurso
# ------------------------------------------------------------
URL_CAMARA_PORTAL_BASE = str(CITY_CONFIG.get("portal_camara_base") or "").strip().rstrip("/")
ORGAO_PREFEITURA = "Prefeitura"
ORGAO_CAMARA = "Câmara"
PORTALS = [
    {
        "orgao": ORGAO_PREFEITURA,
        "base": URL_PORTAL_BASE,
        "label": f"Portal da Transparência da Prefeitura ({CITY_NAME}/{CITY_UF})",
        "prefix": "",
        "organ_name": PREFEITURA_NAME,
        "quem": "Prefeitura Municipal (Poder Executivo)",
    },
    {
        "orgao": ORGAO_CAMARA,
        "base": URL_CAMARA_PORTAL_BASE,
        "label": f"Portal da Transparência da Câmara ({CITY_NAME}/{CITY_UF})",
        "prefix": "CM|",
        "organ_name": CAMARA_PIRAPORA_NAME,
        "quem": "Câmara Municipal (Poder Legislativo)",
    },
]
URL_PORTAL_EMENDAS_LIST = f"{URL_PORTAL_BASE}/emendasparlamentares/getsearchemendasparlamentares" if URL_PORTAL_BASE else ""
URL_PORTAL_EMENDAS_PIX_LIST = f"{URL_PORTAL_BASE}/emendaspix/getsearchemendaspix" if URL_PORTAL_BASE else ""

# Fontes oficiais de Emendas Parlamentares
TRANSFEREGOV_API = "https://api.transferegov.gestao.gov.br"
TRANSFEREGOV_ESPECIAIS_SITE = "https://especiais.transferegov.sistema.gov.br"
MG_EMENDAS_ESTADUAIS_CSV = str(CITY_CONFIG.get("emendas_estaduais_csv_url") or "").strip()
URL_EMENDAS_MG_PORTAL = "https://www.emendas.mg.gov.br/"
URL_TCEMG_EMENDAS = "https://acompanhe-emendas-ia.tce.mg.gov.br"
URL_PORTAL_TRANSP_FEDERAL_EMENDAS = "https://portaldatransparencia.gov.br/emendas"

HEADERS_JSON = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}

HEADERS_HTML = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}


# Recursos de Imagem e Ícones (8-bits Ponte Marechal Hermes e Peixe Saltando de Pirapora)
def resource_path(relative_path):
    """Obtém caminho absoluto para recursos, compatível com PyInstaller --onefile"""
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(os.path.dirname(__file__))
    return os.path.join(base_path, relative_path)

ICO_PATH = resource_path("app_icon.ico")
PNG_PATH = resource_path("app_icon.png")
HEADER_FISH_PNG = resource_path("fish_header.png")

# Endpoints de Despesas e Destinação do Dinheiro Público
URL_PORTAL_DESPESAS = f"{URL_PORTAL_BASE}/despesas/getsearchdespesas"
URL_PORTAL_DESPESA_DETALHE = f"{URL_PORTAL_BASE}/despesas/moredetails/"


# Endpoints do PNCP e Querido Diário
URL_PNCP_CONTRACTS = "https://pncp.gov.br/api/consulta/v1/contratos"
URL_QUERIDO_DIARIO = "https://api.queridodiario.ok.org.br/gazettes"
URL_QUERIDO_PARTNERS = "https://api.queridodiario.ok.org.br/company/partners"

# Fundação Hospitalar Dr. Moisés Magalhães Freire (Hospital de Pirapora e Região)
FUNDACAO_MOISES_CNPJ = "09152345000135"
FUNDACAO_MOISES_CNPJ_FORMATTED = "09.152.345/0001-35"
FUNDACAO_MOISES_NAME = "Fundação Hospitalar Dr. Moisés Magalhães Freire"
URL_AQUI_ACONTECE = "https://aquiacontecepirapora.com.br"

# Municípios da microrregião de Pirapora / Norte de Minas atendidos pelo hospital
PIRAPORA_MICRORREGIAO = [
    "pirapora",
    "buritizeiro",
    "lagoa dos patos",
    "varzea da palma",
    "sao francisco",
    "lassance",
    "ibiai",
    "ponto chique",
    "santa fe de minas",
    "sao goncalo do abaete",
    "jequitai",
    "francisco dumont",
]

# Nomes de agentes públicos do município para cruzamento societário documentado
COUNCILOR_NAMES = [
    "ADEMIR EVANGELISTA DA SILVA",
    "ADRIANA GONÇALVES MENEZES",
    "ALICE SOARES FONSECA",
    "ANA LÚCIA PEREIRA DE SOUZA RODRIGUES",
    "ANTÔNIO MARCELO DE OLIVEIRA",
    "DOMINGOS FONSECA RAMOS",
    "ERIC GABRIEL DE CAMARGO",
    "FABIANO SOARES DA SILVA",
    "ITAMAR ALVES MOTA",
    "JOANDERSON DOS SANTOS FEITOSA",
    "JOSE GINALDO RAMOS NUNES",
    "LEANDRO RICARDO RIOS",
    "MAXIMILIANO ORTIZ DE OLIVEIRA",
    "SHIRLEY FERREIRA DA SILVA ALVES",
    "WALISSON GUIMARAES DA SILVA",
]

# Termos de relevância para monitoramento de contratações
REVIEW_TERMS = [
    "dispensa",
    "inexigibilidade",
    "emergencial",
    "emergência",
    "aditivo",
    "prorrogação",
    "reequilíbrio",
    "rescisão",
    "sobrepreço",
    "homologação",
    "impugnação",
    "desclassificação",
]

MAX_PNCP_PAGES = 10
REQUEST_PAUSE_SECONDS = 0.4
ALL_YEARS = "Todos os anos"


# ============================================================
# BANCO LOCAL SQLITE
# ============================================================

def app_folder():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


DATABASE_PATH = app_folder() / "fiscal_povo.db"
DB_PATH = DATABASE_PATH
ERROR_LOG_PATH = app_folder() / "fiscal_povo_erros.log"


def db_connection():
    connection = sqlite3.connect(str(DATABASE_PATH), timeout=30)
    connection.execute("PRAGMA journal_mode=WAL")
    return connection


def initialize_database():
    conn = db_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS contracts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                year TEXT,
                number TEXT,
                supplier TEXT,
                cnpj TEXT,
                modality TEXT,
                process_number TEXT,
                object_text TEXT,
                date_text TEXT,
                term_text TEXT,
                status TEXT,
                amount REAL,
                additives_summary TEXT,
                payments_summary TEXT,
                source TEXT,
                url TEXT,
                extra TEXT,
                updated_at TEXT
            )
        """)

        # Migração dinâmica de colunas para bancos pré-existentes
        existing_cols = {r[1] for r in conn.execute("PRAGMA table_info(contracts)").fetchall()}
        for col, col_type in [
            ("modality", "TEXT"),
            ("process_number", "TEXT"),
            ("term_text", "TEXT"),
            ("additives_summary", "TEXT"),
            ("payments_summary", "TEXT"),
        ]:
            if col not in existing_cols:
                conn.execute(f"ALTER TABLE contracts ADD COLUMN {col} {col_type}")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS gazettes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                published TEXT,
                title TEXT,
                organ TEXT,
                excerpt TEXT,
                source TEXT,
                url TEXT,
                term TEXT,
                code TEXT,
                edition TEXT,
                updated_at TEXT
            )
        """)

        existing_gazette_cols = {r[1] for r in conn.execute("PRAGMA table_info(gazettes)").fetchall()}
        for col, col_type in [
            ("organ", "TEXT"),
            ("code", "TEXT"),
            ("edition", "TEXT"),
        ]:
            if col not in existing_gazette_cols:
                conn.execute(f"ALTER TABLE gazettes ADD COLUMN {col} {col_type}")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                level TEXT,
                alert_type TEXT,
                entity TEXT,
                rule TEXT,
                reason TEXT,
                evidence TEXT,
                limitations TEXT,
                url TEXT,
                updated_at TEXT
            )
        """)

        existing_alert_cols = {r[1] for r in conn.execute("PRAGMA table_info(alerts)").fetchall()}
        for col, col_type in [
            ("rule", "TEXT"),
            ("limitations", "TEXT"),
        ]:
            if col not in existing_alert_cols:
                conn.execute(f"ALTER TABLE alerts ADD COLUMN {col} {col_type}")

        # Tabela permanente para Destinação de Dinheiro Público (Empenhos, Liquidações e Pagamentos)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS public_expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                id_coluna INTEGER,
                year TEXT,
                number TEXT,
                date_text TEXT,
                creditor TEXT,
                cnpj_cpf TEXT,
                amount_empenhado REAL,
                amount_liquidado REAL,
                amount_pago REAL,
                amount_anulado REAL,
                source TEXT,
                url TEXT,
                updated_at TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_public_expenses_year ON public_expenses(year)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_public_expenses_creditor ON public_expenses(creditor)")

        # Tabelas Adicionais para Reforma Integral do Portal da Transparência
        conn.execute("""
            CREATE TABLE IF NOT EXISTS servants (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                ano TEXT,
                mes TEXT,
                matricula TEXT,
                nome TEXT,
                cargo TEXT,
                lotacao TEXT,
                recisao TEXT,
                cargahoraria TEXT,
                admissao TEXT,
                tipocontrato TEXT,
                salario_base REAL,
                origem TEXT,
                updated_at TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_servants_nome ON servants(nome)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_servants_cargo ON servants(cargo)")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS advertising_expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                year TEXT,
                empenho TEXT,
                data_emiss TEXT,
                credor TEXT,
                cnpj_cpf TEXT,
                destinacao TEXT,
                nota_fiscal TEXT,
                tipo_midia TEXT,
                valor_empenhado REAL,
                valor_liquidado REAL,
                valor_pago REAL,
                historico TEXT,
                subelemento TEXT,
                dotacao TEXT,
                url TEXT,
                updated_at TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_ad_credor ON advertising_expenses(credor)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_ad_dest ON advertising_expenses(destinacao)")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS diarias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                id_coluna INTEGER,
                beneficiario TEXT,
                cargofuncao TEXT,
                dtinicial TEXT,
                dtfinal TEXT,
                periodo TEXT,
                origem TEXT,
                destino TEXT,
                quantidade REAL,
                objetivo TEXT,
                valorpago REAL,
                totalvalorpago REAL,
                updated_at TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_diarias_ben ON diarias(beneficiario)")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS obras (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                id_coluna INTEGER,
                numeroobra TEXT,
                processo TEXT,
                tipoprocesso TEXT,
                objeto TEXT,
                situacao TEXT,
                datainicio TEXT,
                datafim TEXT,
                valor REAL,
                valormedicao REAL,
                percentual TEXT,
                contratado TEXT,
                updated_at TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS convenios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                id_coluna INTEGER,
                tipo TEXT,
                numeroconvenio TEXT,
                dtassinatura TEXT,
                dtvigencia TEXT,
                valor REAL,
                objeto TEXT,
                instit TEXT,
                updated_at TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS veiculos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                id_coluna INTEGER,
                codigo TEXT,
                placa TEXT,
                descricao TEXT,
                marca TEXT,
                modelo TEXT,
                central TEXT,
                updated_at TEXT
            )
        """)


        # Coluna de órgão para separação estrita Prefeitura vs Câmara
        for col_name in ["organ"]:
            if col_name not in existing_cols:
                try:
                    conn.execute(f"ALTER TABLE contracts ADD COLUMN {col_name} TEXT")
                except Exception:
                    pass
            if col_name not in existing_alert_cols:
                try:
                    conn.execute(f"ALTER TABLE alerts ADD COLUMN {col_name} TEXT")
                except Exception:
                    pass

        # === Reforma v3: multi-órgão (Prefeitura + Câmara), origem do recurso, folha real e emendas ===
        def _ensure_cols(table, cols):
            existing = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            for col_name_, ddl_ in cols:
                if col_name_ not in existing:
                    try:
                        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_name_} {ddl_}")
                    except Exception:
                        pass

        for _tbl in ("public_expenses", "servants", "advertising_expenses", "diarias", "obras", "convenios", "veiculos"):
            _ensure_cols(_tbl, [("orgao", "TEXT DEFAULT 'Prefeitura'")])
        _ensure_cols("public_expenses", [
            ("descricao", "TEXT"), ("estrutural", "TEXT"), ("subelemento", "TEXT"), ("historico", "TEXT"),
            ("lancamentos", "TEXT"), ("quem_destinou", "TEXT"), ("autoridade", "TEXT"),
            ("nivel_emenda", "TEXT"), ("emenda_ref", "TEXT"), ("detalhado_em", "TEXT"),
        ])
        _ensure_cols("servants", [
            ("id_coluna", "INTEGER"), ("salario_real", "REAL"), ("total_proventos", "REAL"),
            ("total_descontos", "REAL"), ("liquido", "REAL"), ("rubricas", "TEXT"),
            ("detalhado_em", "TEXT"), ("cpf_mascarado", "TEXT"), ("demissao", "TEXT"), ("local_trabalho", "TEXT"),
        ])
        _ensure_cols("advertising_expenses", [
            ("destino_original", "TEXT"), ("quem_destinou", "TEXT"), ("autoridade", "TEXT"),
            ("origem_recurso", "TEXT"), ("descricao_empenho", "TEXT"), ("campanha", "TEXT"),
            ("id_coluna", "INTEGER"), ("situacao_nf", "TEXT"), ("data_pagamento", "TEXT"), ("valor_anulado", "REAL"),
        ])
        _ensure_cols("convenios", [
            ("beneficiario", "TEXT"),
            ("tipoinstrumento", "TEXT"),
            ("status", "TEXT"),
            ("secretaria_gestora", "TEXT"),
            ("responsavel_assinatura", "TEXT"),
            ("valor_repasse", "REAL"),
            ("valor_contrapartida", "REAL"),
            ("emendas_resumo", "TEXT"),
            ("repasses_resumo", "TEXT"),
            ("documentos_resumo", "TEXT"),
            ("url", "TEXT"),
        ])
        # Recupera o id do portal (usado na página oficial do holerite) a partir da chave antiga dos servidores
        try:
            for (_rk,) in conn.execute("SELECT record_key FROM servants WHERE id_coluna IS NULL").fetchall():
                _parts = str(_rk).split("|")
                if len(_parts) >= 4 and _parts[3].isdigit():
                    conn.execute("UPDATE servants SET id_coluna=? WHERE record_key=?", (int(_parts[3]), _rk))
        except Exception:
            pass
        conn.execute("""
            CREATE TABLE IF NOT EXISTS emendas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                origem TEXT,
                nivel TEXT,
                ano TEXT,
                parlamentar TEXT,
                partido TEXT,
                tipo_emenda TEXT,
                identificacao TEXT,
                forma_repasse TEXT,
                valor REAL,
                recebido REAL,
                empenhado REAL,
                liquidado REAL,
                pago REAL,
                qtd_empenhos INTEGER,
                objeto TEXT,
                executor TEXT,
                beneficiario TEXT,
                localidade TEXT,
                funcao TEXT,
                natureza TEXT,
                situacao TEXT,
                inicio TEXT,
                fim TEXT,
                sinal TEXT,
                vinculos TEXT,
                recebimentos TEXT,
                fonte TEXT,
                url TEXT,
                url2 TEXT,
                updated_at TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_emendas_nivel ON emendas(nivel)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_emendas_parl ON emendas(parlamentar)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_public_expenses_orgao ON public_expenses(orgao)")
        # A coluna antiga de "salário base" da folha guardava o valor de uma rubrica qualquer: anula até que o
        # holerite oficial seja detalhado (salário base real vem da página de detalhes do servidor).
        conn.execute("UPDATE servants SET salario_base = NULL WHERE detalhado_em IS NULL AND salario_base IS NOT NULL")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS source_status (
                source_name TEXT PRIMARY KEY,
                records_count INTEGER,
                state TEXT,
                details TEXT,
                updated_at TEXT
            )
        """)

        # Tabela permanente para Caderno de Anotações e Situação do Fiscal (não é apagada nas coletas)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_audit_notes (
                record_key TEXT PRIMARY KEY,
                target_type TEXT,
                audit_status TEXT,
                notes TEXT,
                updated_at TEXT
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_audit_notes_key ON user_audit_notes(record_key)")
        # Limpeza preventiva estrita: expurga registros homônimos ou de outros municípios (Patrocínio, Divinópolis, Lagoa Santa, etc.)
        conn.execute("""
            DELETE FROM contracts WHERE
            (source LIKE '%AMM-MG%' AND source NOT LIKE '%Pirapora%')
            OR source LIKE '%Patrocínio%'
            OR source LIKE '%Patrocinio%'
            OR source LIKE '%Divinópolis%'
            OR source LIKE '%Divinopolis%'
            OR source LIKE '%Pouso Alegre%'
            OR source LIKE '%Lagoa Santa%'
            OR source LIKE '%Ribeirão das Neves%'
            OR source LIKE '%Ponte Nova%'
            OR source LIKE '%Três Marias%'
            OR source LIKE '%Astolfo Dutra%'
            OR source LIKE '%Bocaiuva%'
            OR source LIKE '%Brazópolis%'
            OR source LIKE '%Caparaó%'
            OR source LIKE '%Cachoeira Dourada%'
            OR source LIKE '%Campanha%'
            OR source LIKE '%Carneirinho%'
            OR source LIKE '%Itanhandu%'
            OR source LIKE '%Itatiaiuçu%'
            OR source LIKE '%Muriaé%'
            OR source LIKE '%Nova Ponte%'
            OR source LIKE '%Santa Barbara%'
            OR source LIKE '%Teófilo Otoni%'
            OR source LIKE '%Ubaí%'
            OR source LIKE '%União de Minas%'
            OR source LIKE '%Varzelândia%'
            OR source LIKE '%Vespasiano%'
            OR source LIKE '%Volta Grande%'
            OR url LIKE '%1F056305%'
        """)
        conn.execute("""
            DELETE FROM gazettes WHERE
            (organ NOT LIKE '%Pirapora%' AND organ NOT LIKE '%SECRETARIA%' AND organ NOT LIKE '%DIRETORIA%' AND organ NOT LIKE '%Comissão%')
            OR organ LIKE '%Patrocínio%'
            OR organ LIKE '%Patrocinio%'
            OR organ LIKE '%Divinópolis%'
            OR organ LIKE '%Divinopolis%'
            OR organ LIKE '%Pouso Alegre%'
            OR organ LIKE '%Lagoa Santa%'
            OR organ LIKE '%Ribeirão das Neves%'
            OR organ LIKE '%Ponte Nova%'
            OR organ LIKE '%Três Marias%'
            OR url LIKE '%1F056305%'
        """)
        conn.execute("""
            DELETE FROM alerts WHERE
            url LIKE '%1F056305%'
            OR evidence LIKE '%Patrocínio%'
            OR evidence LIKE '%Patrocinio%'
            OR evidence LIKE '%Divinópolis%'
            OR evidence LIKE '%1F056305%'
        """)
        conn.commit()
        # Inicializa índices SQLite FTS5 (BM25) e tabelas de cache/inteligência de APIs brasileiras
        try:
            import intel_br_apis as _intel_br
            _intel_br.ensure_fts5_and_intel_schema(conn)
        except Exception as _fts_exc:
            logging.warning("Aviso ao inicializar módulo intel_br_apis/FTS5: %s", _fts_exc)
        try:
            import auditoria_shows as _aud_shows
            _aud_shows.init_peer_shows_table(str(DATABASE_PATH))
        except Exception as _sh_exc:
            logging.warning("Aviso ao inicializar módulo auditoria_shows: %s", _sh_exc)
    finally:
        conn.close()


def contract_key(item):
    return "|".join([
        str(item.get("year", "")).strip(),
        re.sub(r"\D", "", str(item.get("number", ""))),
        re.sub(r"\D", "", str(item.get("cnpj", ""))),
        normalize(item.get("supplier", "")),
        normalize(item.get("object_text", ""))[:80],
    ])


def save_contracts(records):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        for item in records:
            key = item.get("record_key") or contract_key(item)
            conn.execute("""
                INSERT INTO contracts (
                    record_key, year, number, supplier, cnpj, modality,
                    process_number, object_text, date_text, term_text,
                    status, amount, additives_summary, payments_summary,
                    source, url, extra, updated_at, organ
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(record_key) DO UPDATE SET
                    year=COALESCE(NULLIF(excluded.year, ''), contracts.year),
                    number=COALESCE(NULLIF(excluded.number, ''), contracts.number),
                    supplier=COALESCE(NULLIF(excluded.supplier, ''), contracts.supplier),
                    cnpj=COALESCE(NULLIF(excluded.cnpj, ''), contracts.cnpj),
                    modality=COALESCE(NULLIF(excluded.modality, ''), contracts.modality),
                    process_number=COALESCE(NULLIF(excluded.process_number, ''), contracts.process_number),
                    object_text=COALESCE(NULLIF(excluded.object_text, ''), contracts.object_text),
                    date_text=COALESCE(NULLIF(excluded.date_text, ''), contracts.date_text),
                    term_text=COALESCE(NULLIF(excluded.term_text, ''), contracts.term_text),
                    status=COALESCE(NULLIF(excluded.status, ''), contracts.status),
                    amount=COALESCE(excluded.amount, contracts.amount),
                    additives_summary=COALESCE(NULLIF(excluded.additives_summary, ''), contracts.additives_summary),
                    payments_summary=COALESCE(NULLIF(excluded.payments_summary, ''), contracts.payments_summary),
                    source=COALESCE(NULLIF(excluded.source, ''), contracts.source),
                    url=COALESCE(NULLIF(excluded.url, ''), contracts.url),
                    extra=COALESCE(NULLIF(excluded.extra, ''), contracts.extra),
                    organ=COALESCE(NULLIF(excluded.organ, ''), contracts.organ),
                    updated_at=excluded.updated_at
            """, (
                key,
                str(item.get("year", "")),
                clean_text(item.get("number", "")),
                clean_text(item.get("supplier", "")),
                re.sub(r"\D", "", str(item.get("cnpj", ""))),
                clean_text(item.get("modality", "")),
                clean_text(item.get("process_number", "")),
                clean_text(item.get("object_text", "")),
                clean_text(item.get("date_text", "")),
                clean_text(item.get("term_text", "")),
                clean_text(item.get("status", "")),
                item.get("amount"),
                clean_text(item.get("additives_summary", "")),
                clean_text(item.get("payments_summary", "")),
                clean_text(item.get("source", "")),
                clean_text(item.get("url", "")),
                str(item.get("extra", "")),
                now,
                clean_text(item.get("organ", "")),
            ))
        conn.commit()
    finally:
        conn.close()



def portal_info(orgao):
    for p in PORTALS:
        if p["orgao"] == orgao:
            return p
    return PORTALS[0]


def portal_base_for(orgao):
    return portal_info(orgao)["base"]


def portal_prefix_for(orgao):
    return portal_info(orgao)["prefix"]


def save_expenses(records):
    """Persiste no SQLite a destinação do dinheiro público (empenhos/despesas) de Prefeitura e Câmara."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        data = [
            (
                item.get("record_key"),
                item.get("id_coluna"),
                item.get("year"),
                item.get("number"),
                item.get("date_text"),
                item.get("creditor"),
                item.get("cnpj_cpf"),
                item.get("amount_empenhado"),
                item.get("amount_liquidado"),
                item.get("amount_pago"),
                item.get("amount_anulado"),
                item.get("source"),
                item.get("url"),
                item.get("orgao") or ORGAO_PREFEITURA,
                now,
            )
            for item in records
        ]
        with conn:
            conn.executemany("""
                INSERT INTO public_expenses (
                    record_key, id_coluna, year, number, date_text,
                    creditor, cnpj_cpf, amount_empenhado, amount_liquidado,
                    amount_pago, amount_anulado, source, url, orgao, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(record_key) DO UPDATE SET
                    id_coluna=COALESCE(excluded.id_coluna, public_expenses.id_coluna),
                    amount_empenhado=COALESCE(excluded.amount_empenhado, public_expenses.amount_empenhado),
                    amount_liquidado=COALESCE(excluded.amount_liquidado, public_expenses.amount_liquidado),
                    amount_pago=COALESCE(excluded.amount_pago, public_expenses.amount_pago),
                    amount_anulado=COALESCE(excluded.amount_anulado, public_expenses.amount_anulado),
                    url=COALESCE(NULLIF(excluded.url, ''), public_expenses.url),
                    orgao=excluded.orgao,
                    updated_at=excluded.updated_at
            """, data)
    finally:
        conn.close()


def load_expenses_from_db(selected_year=None):
    """Carrega despesas e empenhos do banco SQLite."""
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        if selected_year and selected_year != ALL_YEARS:
            cursor.execute(
                "SELECT * FROM public_expenses WHERE year = ? ORDER BY date_text DESC, id_coluna DESC",
                (str(selected_year),)
            )
        else:
            cursor.execute("SELECT * FROM public_expenses ORDER BY year DESC, date_text DESC, id_coluna DESC")
        rows = cursor.fetchall()
        result = []
        for row in rows:
            d = dict(row)
            if not d.get("orgao"):
                d["orgao"] = ORGAO_PREFEITURA
            result.append(d)
        return result
    finally:
        conn.close()


def collect_municipal_expenses(selected_year, update_status, is_cancelled=None, portal=None):
    """
    Coleta dados oficiais de destinação de recursos públicos (empenhos, liquidações e pagamentos)
    diretamente do Portal da Transparência (Contass) da Prefeitura ou da Câmara.
    """
    portal = portal or PORTALS[0]
    orgao = portal["orgao"]
    prefix = portal["prefix"]
    base = portal["base"]
    records = []
    source_name = portal["label"]

    if is_cancelled and is_cancelled():
        return [], {"source_name": source_name, "records_count": 0, "state": "consulta cancelada", "details": "Cancelado pelo usuário."}

    update_status(f"{orgao}: consultando destinação de recursos (despesas e empenhos)...")

    years = (
        [str(y) for y in range(CURRENT_YEAR, max(PNCP_FIRST_YEAR - 1, CURRENT_YEAR - 4), -1)]
        if selected_year == ALL_YEARS
        else [str(selected_year)]
    )

    errors = []
    for yr in years:
        if is_cancelled and is_cancelled():
            break
        try:
            time.sleep(REQUEST_PAUSE_SECONDS)
            resp = SESSION.get(f"{base}/despesas/getsearchdespesas", params={"ano": str(yr)}, timeout=90)
            if resp.status_code == 200 and resp.text.strip().startswith("["):
                items = resp.json()
                for it in items:
                    id_col = it.get("id_coluna")
                    num_emp = clean_text(it.get("numeroempenho"))
                    credor = clean_text(it.get("credor"))
                    dt_emiss = clean_text(it.get("dataemiss"))
                    ano_emp = str(it.get("anoempenho") or yr)

                    cnpj_match = re.search(r"(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}|\d{3}\.\d{3}\.\d{3}-\d{2})", credor)
                    cnpj_cpf = cnpj_match.group(1) if cnpj_match else ""

                    v_emp = parse_amount(it.get("valorEmpenhado") or it.get("valorempenhado"))
                    v_liq = parse_amount(it.get("valorLiquidado") or it.get("valorliquidado"))
                    v_pago = parse_amount(it.get("valorPago") or it.get("valorpago"))
                    v_anul = parse_amount(it.get("valorAnulado") or it.get("valoranulado"))

                    rec_key = f"{prefix}{ano_emp}|{id_col}|{num_emp}"
                    detail_url = f"{base}/despesas/moredetails/{id_col}" if id_col else ""

                    records.append({
                        "record_key": rec_key,
                        "id_coluna": id_col,
                        "year": ano_emp,
                        "number": num_emp,
                        "date_text": dt_emiss,
                        "creditor": credor,
                        "cnpj_cpf": cnpj_cpf,
                        "amount_empenhado": v_emp,
                        "amount_liquidado": v_liq,
                        "amount_pago": v_pago,
                        "amount_anulado": v_anul,
                        "source": source_name,
                        "url": detail_url,
                        "orgao": orgao,
                    })
        except Exception as exc:
            errors.append(f"Despesas {yr}: {exc}")

    state = "dados coletados" if records else ("com falhas" if errors else "sem registros")
    details = f"{len(records)} empenhos e despesas coletados." if records else ("; ".join(errors) or "Nenhum empenho encontrado.")
    return records, {"source_name": f"{source_name} (Destinação de Recursos)", "records_count": len(records), "state": state, "details": details}


def load_contracts_from_db(selected_year=None):
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        if selected_year and selected_year != ALL_YEARS:
            cursor.execute(
                "SELECT * FROM contracts WHERE year = ? ORDER BY date_text DESC, id DESC",
                (str(selected_year),)
            )
        else:
            cursor.execute("SELECT * FROM contracts ORDER BY year DESC, date_text DESC, id DESC")
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def save_gazettes(records):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        for item in records:
            key = "|".join([
                clean_text(item.get("published", "")),
                clean_text(item.get("code", "")),
                clean_text(item.get("url", "")),
                clean_text(item.get("term", "")),
            ])

            conn.execute("""
                INSERT INTO gazettes (
                    record_key, published, title, organ, excerpt,
                    source, url, term, code, edition, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(record_key) DO UPDATE SET
                    title=excluded.title,
                    organ=excluded.organ,
                    excerpt=excluded.excerpt,
                    edition=excluded.edition,
                    updated_at=excluded.updated_at
            """, (
                key,
                clean_text(item.get("published", "")),
                clean_text(item.get("title", "")),
                clean_text(item.get("organ", "")),
                clean_text(item.get("excerpt", "")),
                clean_text(item.get("source", "")),
                clean_text(item.get("url", "")),
                clean_text(item.get("term", "")),
                clean_text(item.get("code", "")),
                clean_text(item.get("edition", "")),
                now,
            ))
        conn.commit()
    finally:
        conn.close()


def load_gazettes_from_db(selected_year=None):
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        if selected_year and selected_year != ALL_YEARS:
            cursor.execute(
                "SELECT * FROM gazettes WHERE published LIKE ? ORDER BY published DESC, id DESC",
                (f"%{selected_year}%",)
            )
        else:
            cursor.execute("SELECT * FROM gazettes ORDER BY published DESC, id DESC")
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def replace_alerts(records):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        conn.execute("DELETE FROM alerts")
        for item in records:
            key = "|".join([
                clean_text(item.get("alert_type", "")),
                clean_text(item.get("entity", "")),
                clean_text(item.get("rule", "")),
                clean_text(item.get("url", ""))[:120],
            ])

            conn.execute("""
                INSERT OR REPLACE INTO alerts (
                    record_key, level, alert_type, entity,
                    rule, reason, evidence, limitations, url, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                key,
                clean_text(item.get("level", "")),
                clean_text(item.get("alert_type", "")),
                clean_text(item.get("entity", "")),
                clean_text(item.get("rule", "")),
                clean_text(item.get("reason", "")),
                clean_text(item.get("evidence", "")),
                clean_text(item.get("limitations", "")),
                clean_text(item.get("url", "")),
                now,
            ))
        conn.commit()
    finally:
        conn.close()


def save_user_audit_note(record_key, target_type, audit_status, notes):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        conn.execute("""
            INSERT OR REPLACE INTO user_audit_notes (
                record_key, target_type, audit_status, notes, updated_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (record_key, target_type, audit_status, notes, now))
        conn.commit()
    finally:
        conn.close()


def load_alerts_from_db():
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        query = """
            SELECT a.*,
                   COALESCE(n.audit_status, 'Pendente de Conferência') AS user_status,
                   COALESCE(n.notes, '') AS user_notes,
                   n.updated_at AS user_updated_at
            FROM alerts a
            LEFT JOIN user_audit_notes n ON a.record_key = n.record_key
            ORDER BY a.id ASC
        """
        cursor.execute(query)
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()



def _orgao_or_default(value):
    return value or ORGAO_PREFEITURA


def save_servants(records):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        for s in records:
            orgao = _orgao_or_default(s.get("orgao"))
            key = f"{portal_prefix_for(orgao)}{s.get('ano')}|{s.get('mes')}|{s.get('matricula')}"
            conn.execute("""
                INSERT INTO servants (
                    record_key, ano, mes, matricula, nome, cargo, lotacao,
                    recisao, cargahoraria, admissao, tipocontrato, salario_base, origem, updated_at,
                    orgao, id_coluna
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?)
                ON CONFLICT(record_key) DO UPDATE SET
                    nome=excluded.nome,
                    cargo=excluded.cargo,
                    lotacao=excluded.lotacao,
                    recisao=excluded.recisao,
                    tipocontrato=excluded.tipocontrato,
                    id_coluna=excluded.id_coluna,
                    orgao=excluded.orgao,
                    updated_at=excluded.updated_at
            """, (
                key, str(s.get("ano", "")), str(s.get("mes", "")), str(s.get("matricula", "")),
                clean_text(s.get("nome", "")), clean_text(s.get("cargo", "")), clean_text(s.get("lotacao", "")),
                clean_text(s.get("recisao", "")), str(s.get("cargahoraria", "")), clean_text(s.get("admissao", "")),
                clean_text(s.get("tipocontrato", "")), s.get("origem", ""), now,
                orgao, s.get("id_coluna"),
            ))
        conn.commit()
    finally:
        conn.close()


def load_servants_from_db():
    """Carrega a folha na competência (ano/mês) mais recente de cada órgão."""
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("""
            SELECT s.* FROM servants s
            JOIN (
                SELECT COALESCE(orgao, 'Prefeitura') AS o,
                       MAX(CAST(ano AS INTEGER) * 100 + CAST(mes AS INTEGER)) AS comp
                FROM servants GROUP BY COALESCE(orgao, 'Prefeitura')
            ) m
              ON COALESCE(s.orgao, 'Prefeitura') = m.o
             AND (CAST(s.ano AS INTEGER) * 100 + CAST(s.mes AS INTEGER)) = m.comp
            ORDER BY s.nome ASC
        """)
        rows = []
        for r in cursor.fetchall():
            d = dict(r)
            d["orgao"] = _orgao_or_default(d.get("orgao"))
            d["nome"] = clean_text(d.get("nome"))
            rows.append(d)
        return rows
    finally:
        conn.close()


def save_advertising_expenses(records, replace=True):
    """Grava o rastro de publicidade. Com replace=True, refaz por completo os anos coletados
    (evita sobras de classificações antigas e de NFs anuladas)."""
    if not records:
        return
    conn = db_connection()
    try:
        if replace:
            years = sorted({str(r.get("year")) for r in records if r.get("year")})
            if years:
                conn.execute(
                    f"DELETE FROM advertising_expenses WHERE year IN ({', '.join('?' for _ in years)})", years
                )
        for r in records:
            row = dict(r)
            for k in ("destino_original", "quem_destinou", "autoridade", "origem_recurso", "descricao_empenho",
                      "campanha", "id_coluna", "orgao", "situacao_nf", "data_pagamento", "valor_anulado"):
                row.setdefault(k, None)
            row["orgao"] = row["orgao"] or ORGAO_PREFEITURA
            conn.execute("""
                INSERT OR REPLACE INTO advertising_expenses (
                    record_key, year, empenho, data_emiss, credor, cnpj_cpf,
                    destinacao, nota_fiscal, tipo_midia, valor_empenhado, valor_liquidado, valor_pago,
                    historico, subelemento, dotacao, url, updated_at,
                    destino_original, quem_destinou, autoridade, origem_recurso, descricao_empenho, campanha,
                    id_coluna, orgao, situacao_nf, data_pagamento, valor_anulado
                )
                VALUES (:record_key, :year, :empenho, :data_emiss, :credor, :cnpj_cpf,
                        :destinacao, :nota_fiscal, :tipo_midia, :valor_empenhado, :valor_liquidado, :valor_pago,
                        :historico, :subelemento, :dotacao, :url, :updated_at,
                        :destino_original, :quem_destinou, :autoridade, :origem_recurso, :descricao_empenho, :campanha,
                        :id_coluna, :orgao, :situacao_nf, :data_pagamento, :valor_anulado)
            """, row)
        conn.commit()
    finally:
        conn.close()


def load_advertising_expenses_from_db(selected_year=None):
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        if selected_year and selected_year != ALL_YEARS:
            cursor.execute("SELECT * FROM advertising_expenses WHERE year = ? ORDER BY data_emiss DESC, id DESC", (str(selected_year),))
        else:
            cursor.execute("SELECT * FROM advertising_expenses ORDER BY year DESC, data_emiss DESC, id DESC")
        rows = []
        for r in cursor.fetchall():
            d = dict(r)
            d["orgao"] = _orgao_or_default(d.get("orgao"))
            rows.append(d)
        return rows
    finally:
        conn.close()


def save_diarias(records):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        for d in records:
            orgao = _orgao_or_default(d.get("orgao"))
            key = f"{portal_prefix_for(orgao)}{d.get('id_coluna')}|{d.get('beneficiario')}|{d.get('dtinicial')}"
            v_pago = parse_amount(d.get("totalvalorpago")) or parse_amount(d.get("valorpago")) or 0.0
            conn.execute("""
                INSERT INTO diarias (
                    record_key, id_coluna, beneficiario, cargofuncao, dtinicial, dtfinal,
                    periodo, origem, destino, quantidade, objetivo, valorpago, totalvalorpago, updated_at, orgao
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(record_key) DO UPDATE SET
                    beneficiario=excluded.beneficiario,
                    cargofuncao=excluded.cargofuncao,
                    objetivo=excluded.objetivo,
                    valorpago=excluded.valorpago,
                    totalvalorpago=excluded.totalvalorpago,
                    orgao=excluded.orgao,
                    updated_at=excluded.updated_at
            """, (
                key, d.get("id_coluna"), clean_text(d.get("beneficiario", "")), clean_text(d.get("cargofuncao", "")),
                d.get("dtinicial", ""), d.get("dtfinal", ""), d.get("periodo", ""),
                d.get("origem", ""), d.get("destino", ""), float(parse_amount(d.get("quantidade")) or 1),
                clean_text(d.get("objetivo", "")), v_pago, v_pago, now, orgao
            ))
        conn.commit()
    finally:
        conn.close()


def load_diarias_from_db():
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM diarias ORDER BY dtinicial DESC, id DESC")
        rows = []
        for r in cursor.fetchall():
            d = dict(r)
            d["orgao"] = _orgao_or_default(d.get("orgao"))
            rows.append(d)
        return rows
    finally:
        conn.close()


def save_obras(records):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        for o in records:
            orgao = _orgao_or_default(o.get("orgao"))
            key = f"{portal_prefix_for(orgao)}{o.get('id_coluna')}|{o.get('numeroobra')}|{o.get('processolicitatario')}"
            v_tot = parse_amount(o.get("valortotal")) or 0.0
            v_med = parse_amount(o.get("valormedicaototal")) or 0.0
            conn.execute("""
                INSERT INTO obras (
                    record_key, id_coluna, numeroobra, processo, tipoprocesso, objeto,
                    situacao, datainicio, datafim, valor, valormedicao, percentual, contratado, updated_at, orgao
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(record_key) DO UPDATE SET
                    objeto=excluded.objeto,
                    situacao=excluded.situacao,
                    valor=excluded.valor,
                    valormedicao=excluded.valormedicao,
                    percentual=excluded.percentual,
                    orgao=excluded.orgao,
                    updated_at=excluded.updated_at
            """, (
                key, o.get("id_coluna"), str(o.get("numeroobra", "")), str(o.get("processolicitatario", "")),
                o.get("tipoprocesso", ""), clean_text(o.get("objeto", "")), o.get("situacao", ""),
                o.get("datainicio", ""), o.get("datafim", ""), v_tot, v_med,
                o.get("percentual", ""), o.get("contratado", ""), now, orgao
            ))
        conn.commit()
    finally:
        conn.close()


def load_obras_from_db():
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM obras ORDER BY id DESC")
        rows = []
        for r in cursor.fetchall():
            d = dict(r)
            d["orgao"] = _orgao_or_default(d.get("orgao"))
            rows.append(d)
        return rows
    finally:
        conn.close()


def save_convenios(records):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        for c in records:
            orgao = _orgao_or_default(c.get("orgao_sdp") or c.get("orgao"))
            key = f"{portal_prefix_for(orgao)}{c.get('tipo_convenio') or c.get('tipo')}|{c.get('id_coluna')}|{c.get('numeroconvenio')}"
            v_tot = (
                parse_amount(c.get("valortotal"))
                or parse_amount(c.get("valor"))
                or parse_amount(c.get("valorconvenio"))
                or parse_amount(c.get("valorrepasse"))
                or parse_amount(c.get("valorconcedido"))
                or 0.0
            )
            v_rep = parse_amount(c.get("valor_repasse") if c.get("valor_repasse") is not None else c.get("valorrepasse")) or 0.0
            v_contra = parse_amount(c.get("valor_contrapartida") if c.get("valor_contrapartida") is not None else c.get("valorcontrapartida")) or 0.0
            raw_ben_field = c.get("beneficiario")
            raw_ben_name = (
                c.get("nome_beneficiario")
                or c.get("beneficiario_nome")
                or c.get("concedente")
                or c.get("convenente")
                or (raw_ben_field if isinstance(raw_ben_field, str) and not str(raw_ben_field).strip().isdigit() else "")
                or c.get("instit")
                or ""
            )
            beneficiario = _fix_mojibake(raw_ben_name)
            dt_ini = clean_text(c.get("dtinivigencia") or c.get("dtinicialvigencia") or "")
            dt_fim = clean_text(c.get("dtfimvigencia") or c.get("dtfinalvigencia") or "")
            dt_vig = clean_text(c.get("dtvigencia") or (" até ".join(x for x in (dt_ini, dt_fim) if x)))
            instit_val = clean_text(c.get("instit") or beneficiario or "")
            conn.execute("""
                INSERT INTO convenios (
                    record_key, id_coluna, tipo, numeroconvenio, dtassinatura, dtvigencia,
                    valor, objeto, instit, beneficiario, tipoinstrumento, status,
                    secretaria_gestora, responsavel_assinatura, valor_repasse, valor_contrapartida,
                    emendas_resumo, repasses_resumo, documentos_resumo, url, updated_at, orgao
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(record_key) DO UPDATE SET
                    dtassinatura=COALESCE(NULLIF(excluded.dtassinatura, ''), convenios.dtassinatura),
                    dtvigencia=COALESCE(NULLIF(excluded.dtvigencia, ''), convenios.dtvigencia),
                    valor=CASE WHEN excluded.valor > 0 THEN excluded.valor ELSE convenios.valor END,
                    objeto=COALESCE(NULLIF(excluded.objeto, ''), convenios.objeto),
                    instit=COALESCE(NULLIF(excluded.instit, ''), convenios.instit),
                    beneficiario=COALESCE(NULLIF(excluded.beneficiario, ''), convenios.beneficiario),
                    tipoinstrumento=COALESCE(NULLIF(excluded.tipoinstrumento, ''), convenios.tipoinstrumento),
                    status=COALESCE(NULLIF(excluded.status, ''), convenios.status),
                    secretaria_gestora=COALESCE(NULLIF(excluded.secretaria_gestora, ''), convenios.secretaria_gestora),
                    responsavel_assinatura=COALESCE(NULLIF(excluded.responsavel_assinatura, ''), convenios.responsavel_assinatura),
                    valor_repasse=CASE WHEN excluded.valor_repasse > 0 THEN excluded.valor_repasse ELSE convenios.valor_repasse END,
                    valor_contrapartida=excluded.valor_contrapartida,
                    emendas_resumo=COALESCE(NULLIF(excluded.emendas_resumo, ''), convenios.emendas_resumo),
                    repasses_resumo=COALESCE(NULLIF(excluded.repasses_resumo, ''), convenios.repasses_resumo),
                    documentos_resumo=COALESCE(NULLIF(excluded.documentos_resumo, ''), convenios.documentos_resumo),
                    url=COALESCE(NULLIF(excluded.url, ''), convenios.url),
                    orgao=excluded.orgao,
                    updated_at=excluded.updated_at
            """, (
                key,
                c.get("id_coluna"),
                clean_text(c.get("tipo_convenio") or c.get("tipo") or ""),
                clean_text(c.get("numeroconvenio", "")),
                clean_text(c.get("dtassinatura", "")),
                dt_vig,
                v_tot,
                _fix_mojibake(c.get("objeto", "")),
                instit_val,
                beneficiario,
                _fix_mojibake(c.get("tipoinstrumento", "")),
                clean_text(c.get("status", "")),
                _fix_mojibake(c.get("secretaria_gestora", "")),
                _fix_mojibake(c.get("responsavel_assinatura") or c.get("nome_responsassinatura") or ""),
                v_rep,
                v_contra,
                _fix_mojibake(c.get("emendas_resumo", "")),
                _fix_mojibake(c.get("repasses_resumo", "")),
                _fix_mojibake(c.get("documentos_resumo", "")),
                clean_text(c.get("url", "")),
                now,
                orgao,
            ))
        conn.commit()
    finally:
        conn.close()


def load_convenios_from_db():
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM convenios ORDER BY id DESC")
        rows = []
        for r in cursor.fetchall():
            d = dict(r)
            d["orgao"] = _orgao_or_default(d.get("orgao"))
            rows.append(d)
        return rows
    finally:
        conn.close()


def save_veiculos(records):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        for v in records:
            orgao = _orgao_or_default(v.get("orgao"))
            key = f"{portal_prefix_for(orgao)}{v.get('id_coluna')}|{v.get('placa')}"
            conn.execute("""
                INSERT INTO veiculos (
                    record_key, id_coluna, codigo, placa, descricao, marca, modelo, central, updated_at, orgao
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(record_key) DO UPDATE SET
                    descricao=excluded.descricao,
                    marca=excluded.marca,
                    modelo=excluded.modelo,
                    central=excluded.central,
                    orgao=excluded.orgao,
                    updated_at=excluded.updated_at
            """, (
                key, v.get("id_coluna"), str(v.get("codigo", "")), v.get("placa", ""),
                v.get("descricao", ""), v.get("marca", ""), v.get("modelo", ""),
                v.get("central", ""), now, orgao
            ))
        conn.commit()
    finally:
        conn.close()


def load_veiculos_from_db():
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM veiculos ORDER BY central ASC, placa ASC")
        rows = []
        for r in cursor.fetchall():
            d = dict(r)
            d["orgao"] = _orgao_or_default(d.get("orgao"))
            rows.append(d)
        return rows
    finally:
        conn.close()


EMENDA_COLS = [
    "record_key", "origem", "nivel", "ano", "parlamentar", "partido", "tipo_emenda", "identificacao",
    "forma_repasse", "valor", "recebido", "empenhado", "liquidado", "pago", "qtd_empenhos", "objeto",
    "executor", "beneficiario", "localidade", "funcao", "natureza", "situacao", "inicio", "fim", "sinal",
    "vinculos", "recebimentos", "fonte", "url", "url2",
]


def save_emendas(records, origins=None):
    """Substitui as emendas das origens informadas (cada coleta traz o retrato completo da fonte)."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        with conn:
            for origem in (origins or sorted({r.get("origem") for r in records})):
                if origem:
                    conn.execute("DELETE FROM emendas WHERE origem = ?", (origem,))
            for r in records:
                vals = [r.get(c) for c in EMENDA_COLS]
                conn.execute(
                    f"INSERT OR REPLACE INTO emendas ({', '.join(EMENDA_COLS)}, updated_at) "
                    f"VALUES ({', '.join('?' for _ in EMENDA_COLS)}, ?)",
                    vals + [now],
                )
    finally:
        conn.close()


def load_emendas_from_db():
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM emendas ORDER BY ano DESC, valor DESC")
        return [dict(r) for r in cursor.fetchall()]
    finally:
        conn.close()


def save_source_status(statuses):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = db_connection()
    try:
        for s in statuses:
            conn.execute("""
                INSERT OR REPLACE INTO source_status (
                    source_name, records_count, state, details, updated_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                s.get("source_name", ""),
                int(s.get("records_count", 0)),
                s.get("state", ""),
                s.get("details", ""),
                now,
            ))
        conn.commit()
    finally:
        conn.close()


def load_source_status():
    conn = db_connection()
    try:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM source_status ORDER BY source_name ASC")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


# ============================================================
# HTTP E NORMALIZAÇÃO
# ============================================================

def create_session():
    session = requests.Session()
    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0 Safari/537.36"
        ),
        "Accept": "application/json,text/html,application/xhtml+xml,*/*",
    })

    retry = Retry(
        total=2,
        connect=2,
        read=1,
        backoff_factor=0.6,
        status_forcelist=[500, 502, 503, 504],
        allowed_methods=["GET"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


SESSION = create_session()


def clean_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _fix_mojibake(value):
    """Corrige strings UTF-8 decodificadas por engano como Latin-1/Windows-1252 no portal Contass."""
    raw = str(value or "")
    if not raw.strip():
        return ""
    if "Ã" in raw or "Â" in raw:
        for enc in ("latin-1", "cp1252"):
            try:
                fixed = raw.encode(enc).decode("utf-8")
                if fixed:
                    return clean_text(fixed)
            except (UnicodeEncodeError, UnicodeDecodeError):
                pass
        # Fallback: corrige palavra por palavra caso parte da string já esteja em UTF-8 misto
        def _fix_seq(m):
            seg = m.group(0)
            for enc in ("latin-1", "cp1252"):
                try:
                    return seg.encode(enc).decode("utf-8")
                except (UnicodeEncodeError, UnicodeDecodeError):
                    pass
            return seg
        raw = re.sub(r"[ÃÂ][^\sA-Za-z0-9]?", _fix_seq, raw)
    return clean_text(raw)


def normalize(value):
    text = unicodedata.normalize("NFKD", clean_text(value))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).casefold().strip()


def year_from_text(value):
    match = re.search(r"\b(?:19|20)\d{2}\b", clean_text(value))
    return match.group(0) if match else ""


def parse_amount(value):
    if value is None:
        return None
    text = re.sub(r"[^\d,.\-]", "", str(value))
    if not text:
        return None
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def format_amount(value):
    if value is None:
        return "Não informado"
    try:
        return (
            f"R$ {float(value):,.2f}"
            .replace(",", "X")
            .replace(".", ",")
            .replace("X", ".")
        )
    except (ValueError, TypeError):
        return "Não informado"


def format_cnpj(digits):
    d = re.sub(r"\D", "", str(digits or ""))
    if len(d) == 14:
        return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"
    elif len(d) == 11:
        return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}"
    return d if d else "Não informado"


# ============================================================
# COLETOR 1: PORTAL DA TRANSPARÊNCIA MUNICIPAL (CONTASS)
# ============================================================


# ============================================================
# TABELAS DE REFERÊNCIA ORÇAMENTÁRIA (para decodificar a dotação do empenho)
# ============================================================

BUDGET_SUBFUNCTIONS = {
    "031": "Ação Legislativa", "032": "Controle Externo", "061": "Ação Judiciária",
    "122": "Administração Geral", "123": "Administração Financeira", "124": "Controle Interno",
    "125": "Normatização e Fiscalização", "126": "Tecnologia da Informação", "127": "Ordenamento Territorial",
    "128": "Formação de Recursos Humanos", "129": "Administração de Receitas", "130": "Administração de Concessões",
    "131": "Comunicação Social", "181": "Policiamento", "182": "Defesa Civil", "183": "Informação e Inteligência",
    "241": "Assistência ao Idoso", "242": "Assistência ao Portador de Deficiência",
    "243": "Assistência à Criança e ao Adolescente", "244": "Assistência Comunitária",
    "271": "Previdência Básica", "272": "Previdência do Regime Estatutário", "301": "Atenção Básica",
    "302": "Assistência Hospitalar e Ambulatorial", "303": "Suporte Profilático e Terapêutico",
    "304": "Vigilância Sanitária", "305": "Vigilância Epidemiológica", "306": "Alimentação e Nutrição",
    "361": "Ensino Fundamental", "362": "Ensino Médio", "363": "Ensino Profissional", "364": "Ensino Superior",
    "365": "Educação Infantil", "366": "Educação de Jovens e Adultos", "367": "Educação Especial",
    "368": "Educação Básica", "391": "Patrimônio Histórico e Artístico", "392": "Difusão Cultural",
    "451": "Infraestrutura Urbana", "452": "Serviços Urbanos", "453": "Transportes Coletivos Urbanos",
    "482": "Habitação Urbana", "511": "Saneamento Básico Rural", "512": "Saneamento Básico Urbano",
    "541": "Preservação e Conservação Ambiental", "542": "Controle Ambiental", "606": "Extensão Rural",
    "608": "Promoção da Produção Agropecuária", "661": "Promoção Industrial", "691": "Promoção Comercial",
    "695": "Turismo", "782": "Transporte Rodoviário", "812": "Desporto Comunitário", "813": "Lazer",
    "845": "Transferências", "846": "Outros Encargos Especiais",
}

NATUREZA_DESPESA = {
    "319001": "Aposentadorias", "319004": "Contratação por tempo determinado",
    "319011": "Vencimentos e vantagens fixas (pessoal civil)", "319013": "Obrigações patronais",
    "319016": "Outras despesas variáveis (pessoal civil)", "319113": "Obrigações patronais (intra-orçamentárias)",
    "319092": "Despesas de exercícios anteriores", "339014": "Diárias (civil)", "339030": "Material de consumo",
    "339032": "Material de distribuição gratuita", "339033": "Passagens e despesas com locomoção",
    "339036": "Outros serviços de terceiros (pessoa física)", "339039": "Outros serviços de terceiros (pessoa jurídica)",
    "339040": "Serviços de tecnologia da informação (PJ)", "339046": "Auxílio-alimentação",
    "339047": "Obrigações tributárias e contributivas", "339048": "Outros auxílios financeiros a pessoas físicas",
    "339092": "Despesas de exercícios anteriores", "339093": "Indenizações e restituições",
    "334041": "Contribuições", "334043": "Subvenções sociais", "444051": "Obras e instalações",
    "449051": "Obras e instalações", "449052": "Equipamentos e material permanente",
    "449039": "Outros serviços de terceiros — PJ (investimento)", "449061": "Aquisição de imóveis",
}

FONTE_RECURSO_HINTS = {
    "1500": "recursos não vinculados de impostos — orçamento ordinário do município",
    "1501": "impostos e transferências de impostos — Educação (MDE)",
    "1502": "transferência do FUNDEB (impostos)",
}

TITULO_NIVEL = {
    "Municipal": "Vereador(a)",
    "Estadual": "Deputado(a) Estadual",
    "Federal": "Parlamentar Federal (Deputado/Senador)",
}
EMENDA_RE = re.compile(r"\bEMENDAS?\b|TRANSFER[EÊ]NCIAS?\s+ESPECIA(?:L|IS)|\bPIX\b|IMPOSITIV", re.IGNORECASE)
EVENTO_RE = re.compile(
    r"\bSHOW\b|\bSHOWS\b|CACH[EÊ]|FESTA|FESTIVIDADE|ANIVERS[AÁ]RIO\s+DA\s+CIDADE|ARTIST|BANDA|CARNAVAL|"
    r"SONORIZA|PALCO|LOCA[CÇ][AÃ]O\s+DE\s+ESTRUTURA|EVENTO|APRESENTA[CÇ][AÃ]O\s+MUSICAL|RODEIO|EXPOSI[CÇ][AÃ]O",
    re.IGNORECASE,
)
_NAME_STOP = {"da", "de", "do", "dos", "das", "e"}


def smart_title(name):
    text = clean_text(name)
    if not text:
        return ""
    small = {"da", "de", "do", "dos", "das", "e"}
    out = []
    for i, w in enumerate(text.lower().split(" ")):
        out.append(w if (w in small and i > 0) else w.capitalize())
    return " ".join(out)


def decode_dotacao(estrutural):
    """Decodifica a dotação orçamentária (ex.: 11.04.04.131.2011.2009.339039000000.1500000)."""
    est = clean_text(estrutural)
    info = {"estrutural": est, "unidade": "", "subfuncao": "", "subfuncao_nome": "", "natureza": "",
            "natureza_nome": "", "fonte": "", "fonte_nome": "", "legivel": ""}
    parts = est.split(".")
    if len(parts) >= 8:
        org, uni, sub, subf, prog, acao, nat, fonte = parts[:8]
        nat6 = nat[:6]
        nat_fmt = f"{nat6[0]}.{nat6[1]}.{nat6[2:4]}.{nat6[4:6]}" if len(nat6) == 6 else nat
        info.update(
            unidade=f"{org}.{uni}.{sub}", subfuncao=subf, subfuncao_nome=BUDGET_SUBFUNCTIONS.get(subf, ""),
            natureza=nat_fmt, natureza_nome=NATUREZA_DESPESA.get(nat6, ""), fonte=fonte,
            fonte_nome=FONTE_RECURSO_HINTS.get(fonte[:4], ""),
        )
        linhas = [f"Unidade orçamentária (órgão.unidade.subunidade): {info['unidade']}"]
        linhas.append(f"Área de aplicação (subfunção {subf}): {info['subfuncao_nome'] or 'código sem descrição local'}")
        linhas.append(f"Programa {prog} • Ação {acao}")
        linhas.append(f"Natureza da despesa {nat_fmt}: {info['natureza_nome'] or 'código sem descrição local'}")
        linhas.append(f"Fonte de recursos {fonte}" + (f" — {info['fonte_nome']}" if info["fonte_nome"] else ""))
        info["legivel"] = "\n".join(linhas)
    elif est:
        info["legivel"] = est
    return info


def match_parlamentar(text, parlamentares):
    """Procura no texto o nome de algum parlamentar conhecido (vereador/deputado)."""
    nt = " " + normalize(text) + " "
    best = None
    for p in parlamentares or []:
        name = normalize(p.get("nome", ""))
        if not name or name.startswith(("bancada", "bloco", "comissao")):
            continue
        toks = [t for t in name.split() if t not in _NAME_STOP and len(t) > 1]
        if not toks:
            continue
        if len(toks) == 1:
            ok = len(toks[0]) >= 5 and f" {toks[0]} " in nt
        else:
            ok = all(f" {t} " in nt for t in toks[:2]) or (f" {toks[0]} " in nt and f" {toks[-1]} " in nt)
        if ok and (best is None or len(toks) > best[0]):
            best = (len(toks), p)
    return best[1] if best else None


def derive_origin(orgao, texts, estrutural="", emenda_link=None, parlamentares=None):
    """Define QUEM destinou o recurso: Prefeitura, Câmara ou qual parlamentar (via emenda)."""
    unit = ""
    if estrutural:
        unit = decode_dotacao(estrutural).get("unidade", "")
    if emenda_link:
        nivel = emenda_link.get("nivel") or ""
        parl = clean_text(emenda_link.get("parlamentar"))
        tipo = emenda_link.get("tipo_emenda") or ""
        if not parl or normalize(parl).startswith(("bancada", "bloco")) or "bancada" in normalize(tipo):
            quem = f"Emenda de bancada {nivel.lower()} — {parl or 'bancada'}"
        else:
            quem = f"{TITULO_NIVEL.get(nivel, 'Parlamentar')} {parl} — emenda {nivel.lower()}"
        return {"quem": quem, "autoridade": parl, "nivel": nivel, "emenda_ref": emenda_link.get("ref", ""), "tipo": "emenda"}
    text = " ".join(t for t in (texts or []) if t)
    if text and EMENDA_RE.search(text):
        p = match_parlamentar(text, parlamentares)
        if p:
            nivel = p.get("nivel") or ""
            quem = f"{TITULO_NIVEL.get(nivel, 'Parlamentar')} {p.get('nome')} — emenda mencionada no empenho"
            return {"quem": quem, "autoridade": p.get("nome", ""), "nivel": nivel, "emenda_ref": "", "tipo": "emenda-texto"}
        return {"quem": "Emenda parlamentar citada no empenho (parlamentar não identificado — conferir no documento)",
                "autoridade": "", "nivel": "", "emenda_ref": "", "tipo": "emenda-texto"}
    if orgao == ORGAO_CAMARA:
        return {"quem": "Câmara Municipal (Poder Legislativo) — orçamento próprio da Câmara",
                "autoridade": "", "nivel": "", "emenda_ref": "", "tipo": "camara"}
    quem = "Prefeitura Municipal (Poder Executivo) — orçamento municipal"
    if unit:
        quem += f" • unid. orçamentária {unit}"
    return {"quem": quem, "autoridade": "", "nivel": "", "emenda_ref": "", "tipo": "orcamento"}


def fetch_inertia_props(url, timeout=25):
    """Lê as 'props' (dados) de uma página de detalhes do portal Contass."""
    r = SESSION.get(url, headers=HEADERS_HTML, timeout=timeout)
    if r.status_code != 200:
        return {}
    soup = BeautifulSoup(r.text, "html.parser")
    app_div = soup.find(id="app")
    if not app_div or not app_div.has_attr("data-page"):
        return {}
    try:
        return json.loads(app_div["data-page"]).get("props", {}) or {}
    except Exception:
        return {}


def fetch_json_list(base, endpoint, params=None, timeout=90):
    r = SESSION.get(f"{base}/{endpoint}", params=params or {}, headers=HEADERS_JSON, timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code} em {endpoint}")
    data = r.json()
    return data if isinstance(data, list) else []


# ============================================================
# EMENDAS → mapa de empenhos e parlamentares conhecidos
# ============================================================

def build_emenda_links():
    """Mapa 'numero/ano|ano' do empenho → emenda que o financiou (vínculo oficial no portal)."""
    links = {}
    try:
        for e in load_emendas_from_db():
            if e.get("origem") != "portal":
                continue
            try:
                vincs = json.loads(e.get("vinculos") or "[]")
            except Exception:
                vincs = []
            for v in vincs:
                num = clean_text(v.get("numero"))
                ano = str(v.get("ano") or "")
                if not num:
                    continue
                key = f"{num}|{ano}"
                ref = f"{e.get('nivel', '')} {e.get('ano', '')} nº {e.get('identificacao', '')}"
                if key in links:
                    old = links[key]
                    if e.get("parlamentar") and e.get("parlamentar") not in old["parlamentar"]:
                        old["parlamentar"] += f" + {e.get('parlamentar')}"
                else:
                    links[key] = {
                        "nivel": e.get("nivel"), "parlamentar": e.get("parlamentar") or "",
                        "tipo_emenda": e.get("tipo_emenda") or "", "ref": ref,
                    }
    except Exception as exc:
        logger.warning(f"Falha ao montar vínculos de emendas: {exc}")
    return links


def known_parlamentares():
    names = {}
    for n in COUNCILOR_NAMES:
        names[normalize(n)] = {"nome": smart_title(n), "nivel": "Municipal"}
    try:
        for e in load_emendas_from_db():
            p = clean_text(e.get("parlamentar"))
            if p and normalize(p) not in names and not normalize(p).startswith(("bancada", "bloco", "comissao")):
                names[normalize(p)] = {"nome": p, "nivel": e.get("nivel") or ""}
    except Exception:
        pass
    return list(names.values())


# ============================================================
# DETALHAMENTO DE EMPENHOS (descrição, dotação, quem destinou)
# ============================================================

def fetch_expense_detail(orgao, id_coluna):
    props = fetch_inertia_props(f"{portal_base_for(orgao)}/despesas/moredetails/{id_coluna}")
    if not props:
        return None
    emp = props.get("empenho") or {}
    est = (props.get("estruturalDotacao") or {}).get("estrutural") or ""
    lancs = props.get("lancamentosContabeis") or []
    hist = []
    out_l = []
    for lc in lancs:
        h = clean_text(lc.get("historico_lancamento"))
        if h and h != "-" and lc.get("tipo_lancamento") == "LIQUIDAÇÃO" and h not in hist:
            hist.append(h)
        out_l.append({
            "data": lc.get("data_lancamento"), "tipo": lc.get("tipo_lancamento"),
            "valor": lc.get("valor_lancamento"), "nf": lc.get("nota_fiscal"), "liq": lc.get("nro_liquidacao"),
            "historico": h[:160],
        })
    return {
        "descricao": clean_text(emp.get("descr_empenho")),
        "estrutural": est,
        "subelemento": clean_text(emp.get("subelemento")),
        "historico": " | ".join(hist[:4]),
        "lancamentos": json.dumps(out_l[:80], ensure_ascii=False),
        "convenio": clean_text(emp.get("nroconvenio")),
    }


def enrich_expenses(selected_year=None, update_status=None, is_cancelled=None, workers=8, max_items=None, progress_callback=None):
    """Baixa em paralelo a descrição/dotação dos empenhos ainda não detalhados e define 'quem destinou'."""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    update_status = update_status or progress_callback or (lambda _msg: None)
    if selected_year is None or isinstance(selected_year, Path) or ".db" in str(selected_year).lower():
        year = str(CURRENT_YEAR)
    else:
        year = str(selected_year) if selected_year != ALL_YEARS else str(CURRENT_YEAR)
    conn = db_connection()
    try:
        rows = conn.execute(
            "SELECT record_key, id_coluna, orgao, number, year FROM public_expenses "
            "WHERE detalhado_em IS NULL AND id_coluna IS NOT NULL AND year = ? ORDER BY id_coluna DESC",
            (year,),
        ).fetchall()
    finally:
        conn.close()
    if max_items:
        rows = rows[:max_items]
    total = len(rows)
    if not total:
        return 0
    links = build_emenda_links()
    parls = known_parlamentares()
    done = 0
    batch = []

    def work(row):
        key, id_col, orgao, number, yr = row
        try:
            return row, fetch_expense_detail(orgao or ORGAO_PREFEITURA, id_col)
        except Exception:
            return row, None

    def flush(b):
        if not b:
            return
        c = db_connection()
        try:
            with c:
                for row, det in b:
                    key, id_col, orgao, number, yr = row
                    org = derive_origin(
                        orgao or ORGAO_PREFEITURA, [det["descricao"], det["historico"]], det["estrutural"],
                        links.get(f"{number}|{yr}") if (orgao or ORGAO_PREFEITURA) == ORGAO_PREFEITURA else None, parls,
                    )
                    c.execute(
                        "UPDATE public_expenses SET descricao=?, estrutural=?, subelemento=?, historico=?, lancamentos=?, "
                        "quem_destinou=?, autoridade=?, nivel_emenda=?, emenda_ref=?, detalhado_em=? WHERE record_key=?",
                        (det["descricao"], det["estrutural"], det["subelemento"], det["historico"], det["lancamentos"],
                         org["quem"], org["autoridade"], org["nivel"], org["emenda_ref"],
                         datetime.now().strftime("%Y-%m-%d %H:%M:%S"), key),
                    )
        finally:
            c.close()

    ex = ThreadPoolExecutor(max_workers=workers)
    try:
        futs = [ex.submit(work, r) for r in rows]
        for fut in as_completed(futs):
            if is_cancelled and is_cancelled():
                break
            row, det = fut.result()
            done += 1
            if det:
                batch.append((row, det))
            if len(batch) >= 100:
                flush(batch)
                batch = []
            if done % 50 == 0:
                update_status(f"Detalhando empenhos (quem destinou e finalidade): {done}/{total}...")
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
        flush(batch)
    return done


def rederive_expense_origins():
    """Reaplica a regra de 'quem destinou' (usa vínculos oficiais de emendas) a todos os empenhos."""
    links = build_emenda_links()
    parls = known_parlamentares()
    conn = db_connection()
    changed = 0
    try:
        rows = conn.execute(
            "SELECT record_key, number, year, orgao, descricao, historico, estrutural, quem_destinou, emenda_ref FROM public_expenses"
        ).fetchall()
        with conn:
            for key, number, yr, orgao, desc, hist, est, quem_old, ref_old in rows:
                orgao = orgao or ORGAO_PREFEITURA
                link = links.get(f"{number}|{yr}") if orgao == ORGAO_PREFEITURA else None
                org = derive_origin(orgao, [desc, hist], est or "", link, parls)
                if org["quem"] != quem_old or (org["emenda_ref"] or "") != (ref_old or ""):
                    conn.execute(
                        "UPDATE public_expenses SET quem_destinou=?, autoridade=?, nivel_emenda=?, emenda_ref=? WHERE record_key=?",
                        (org["quem"], org["autoridade"], org["nivel"], org["emenda_ref"], key),
                    )
                    changed += 1
    finally:
        conn.close()
    return changed


# ============================================================
# FOLHA DE PAGAMENTO (Prefeitura + Câmara) com HOLERITE REAL
# ============================================================

def collect_servants_payroll(selected_year, update_status=None, is_cancelled=None, portal=None):
    portal = portal or PORTALS[0]
    orgao = portal["orgao"]
    source = f"{portal['label']} (Folha de Pagamentos)"
    if update_status:
        update_status(f"{orgao}: consultando Folha de Pagamento e Remuneração de Servidores...")
    try:
        ano = int(selected_year) if selected_year and selected_year != ALL_YEARS else CURRENT_YEAR
        start_month = datetime.now().month if ano == CURRENT_YEAR else 12
        for mes in range(start_month, 0, -1):
            if is_cancelled and is_cancelled():
                break
            data = fetch_json_list(portal["base"], "folhadepagamentos/getsearchfolhadepagamentos", {"ano": ano, "mes": mes}, timeout=120)
            if data:
                for row in data:
                    row["orgao"] = orgao
                return data, {"source_name": source, "records_count": len(data), "state": "dados coletados",
                              "details": f"{len(data)} servidores da competência {mes:02d}/{ano}."}
        return [], {"source_name": source, "records_count": 0, "state": "sem registros", "details": f"Nenhuma competência encontrada em {ano}."}
    except Exception as e:
        logger.error(f"Erro ao coletar servidores ({orgao}): {e}")
    return [], {"source_name": source, "records_count": 0, "state": "erro", "details": "Falha na requisição."}


def fetch_servant_detail(orgao, id_coluna):
    """Holerite oficial: salário base real, proventos, descontos e rubricas."""
    props = fetch_inertia_props(f"{portal_base_for(orgao)}/folhadepagamentos/moredetails/{id_coluna}")
    if not props:
        return None
    sv = props.get("servidor") or {}
    dets = props.get("detalhes") or []
    prov = desc = 0.0
    rub = []
    for d in dets:
        valor = parse_amount(d.get("nuvalor")) or 0.0
        tipo = clean_text(d.get("dmtipoevento"))
        if tipo.lower().startswith("provento"):
            prov += valor
        elif tipo.lower().startswith("desconto"):
            desc += valor
        rub.append({"evento": clean_text(d.get("dsevento")), "tipo": tipo, "ref": d.get("nureferencia"), "valor": valor})
    return {
        "salario_real": parse_amount(sv.get("salariobase")),
        "total_proventos": prov, "total_descontos": desc, "liquido": prov - desc,
        "rubricas": json.dumps(rub, ensure_ascii=False),
        "cpf": clean_text(sv.get("cpf")), "demissao": clean_text(sv.get("demissao")),
        "local_trabalho": clean_text(sv.get("localtrabalho")), "admissao": clean_text(sv.get("admissao")),
    }


def enrich_servants(update_status, is_cancelled=None, workers=8):
    from concurrent.futures import ThreadPoolExecutor, as_completed
    conn = db_connection()
    try:
        rows = conn.execute("""
            SELECT s.record_key, s.id_coluna, COALESCE(s.orgao, 'Prefeitura') FROM servants s
            JOIN (SELECT COALESCE(orgao, 'Prefeitura') AS o,
                         MAX(CAST(ano AS INTEGER) * 100 + CAST(mes AS INTEGER)) AS comp
                  FROM servants GROUP BY COALESCE(orgao, 'Prefeitura')) m
              ON COALESCE(s.orgao, 'Prefeitura') = m.o
             AND (CAST(s.ano AS INTEGER) * 100 + CAST(s.mes AS INTEGER)) = m.comp
            WHERE s.detalhado_em IS NULL AND s.id_coluna IS NOT NULL
        """).fetchall()
    finally:
        conn.close()
    total = len(rows)
    if not total:
        return 0
    done = 0
    batch = []

    def work(row):
        try:
            return row, fetch_servant_detail(row[2], row[1])
        except Exception:
            return row, None

    def flush(b):
        if not b:
            return
        c = db_connection()
        try:
            with c:
                for row, det in b:
                    c.execute(
                        "UPDATE servants SET salario_real=?, salario_base=?, total_proventos=?, total_descontos=?, liquido=?, "
                        "rubricas=?, cpf_mascarado=?, demissao=?, local_trabalho=?, admissao=COALESCE(NULLIF(?, ''), admissao), "
                        "detalhado_em=? WHERE record_key=?",
                        (det["salario_real"], det["salario_real"], det["total_proventos"], det["total_descontos"], det["liquido"],
                         det["rubricas"], det["cpf"], det["demissao"], det["local_trabalho"], det["admissao"],
                         datetime.now().strftime("%Y-%m-%d %H:%M:%S"), row[0]),
                    )
        finally:
            c.close()

    ex = ThreadPoolExecutor(max_workers=workers)
    try:
        futs = [ex.submit(work, r) for r in rows]
        for fut in as_completed(futs):
            if is_cancelled and is_cancelled():
                break
            row, det = fut.result()
            done += 1
            if det:
                batch.append((row, det))
            if len(batch) >= 100:
                flush(batch)
                batch = []
            if done % 100 == 0:
                update_status(f"Lendo holerites oficiais dos servidores: {done}/{total}...")
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
        flush(batch)
    return done


# ============================================================
# RASTRO DE PUBLICIDADE (com destinatário normalizado e quem destinou)
# ============================================================

AD_VEHICLE_RULES = [
    (r"aqui\s+(?:pirapora\s+)?acontece", "Portal Aqui Pirapora Acontece", "Portal de Notícias Local"),
    (r"peixe\s+piraporense", "Portal Peixe Piraporense", "Portal de Notícias Local"),
    (r"radio\s+clube", "Rádio Clube FM", "Radiodifusão"),
    (r"radio\s+cidade|cidade\s+fm", "Rádio Cidade FM", "Radiodifusão"),
    (r"belrio|bel\s+rio", "Rádio Belrio FM", "Radiodifusão"),
    (r"rede\s+mais", "Rede Mais (TV)", "Televisão"),
    (r"jornal\s+a\s+semana", "Jornal A Semana", "Mídia Impressa"),
    (r"pequi", "Pequi Mídia (painel de LED)", "Mídia Exterior"),
    (r"ivan\s+rodrigues", "Ivan Rodrigues (cobertura fotográfica)", "Produção de Conteúdo / Imagem"),
    (r"infocus", "Infocus (cobertura fotográfica)", "Produção de Conteúdo / Imagem"),
    (r"fotograf", "Cobertura fotográfica (prestador não citado na NF)", "Produção de Conteúdo / Imagem"),
    (r"redes\s+sociais", "Redes sociais / campanhas digitais", "Mídia Digital / Influencer"),
    (r"painel\s+de\s+led|\bled\b", "Painel de LED", "Mídia Exterior"),
    (r"faixa|banner|lona|midia\s+off|outdoor|adesiv", "Material gráfico / mídia exterior", "Mídia Exterior"),
    (r"filme|video|producao|audiovisual", "Produção audiovisual", "Produção de Conteúdo / Imagem"),
]
AD_CAMPAIGN_RULES = [
    (r"dengue", "Dengue"), (r"iptu", "IPTU"), (r"carnaval|pirafolia", "Carnaval / Pirafolia"),
    (r"saude\s+bucal", "Saúde Bucal"), (r"faca\s+bonito", "Projeto Faça Bonito"), (r"natal", "Natal"),
    (r"vacin", "Vacinação"), (r"aniversario", "Aniversário da cidade"),
]
_AD_MONTH_RE = re.compile(
    r"\b(?:jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)[a-z]*\b[^-]*?\d{4}|\b(?:jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)[a-z]*/\d{2,4}",
)


def split_ad_history(hist):
    """Retira o texto contratual padrão e devolve só o que a NF/agência escreveu sobre o veículo."""
    h = clean_text(hist)
    ms = list(re.finditer(r"PREFEITURA\s+MUNICIPAL\s+DE\s+PIRAPORA(?:\s*/\s*MG)?", h, re.IGNORECASE))
    seg = h[ms[-1].end():] if ms else h
    seg = re.sub(r"^[\s\-–.:,/]+", "", seg)
    return re.sub(r"\s+", " ", seg).strip(" -–.")


def classify_ad_history(hist):
    seg = split_ad_history(hist)
    n = normalize(seg)
    dest, tipo = None, None
    for pat, label, mtype in AD_VEHICLE_RULES:
        if re.search(pat, n):
            dest, tipo = label, mtype
            break
    if not dest:
        dest, tipo = "Sem veículo/prestador discriminado na NF (pago à agência)", "Agência — serviço não detalhado"
    camp = [label for pat, label in AD_CAMPAIGN_RULES if re.search(pat, n)]
    m = _AD_MONTH_RE.search(n)
    if m:
        camp.append("ref. " + m.group(0).strip().upper())
    return {
        "destino": dest, "tipo_midia": tipo,
        "destino_original": seg or "(a NF não traz texto além do padrão contratual)",
        "campanha": " • ".join(camp),
    }


def collect_advertising_trail(despesas_list, update_status=None, is_cancelled=None, emenda_links=None, parlamentares=None):
    if update_status:
        update_status("Rastreando destinação de Publicidade, Mídia e Influencers (liquidações, anulações e pagamentos)...")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ad_keywords = ['publicidad', 'propaganda', 'comunicacao social', 'comunicação social', 'marketing', 'midia digital', 'mídia digital', 'influenc', 'veiculacao', 'veiculação', 'publieditorial', 'portal aqui', 'peixe piraporense', 'radio clube', 'rádio clube', 'radio cidade', 'rádio cidade', 'pequi midia', 'pequi mídia', 'ivan rodrigues', 'painel de led', 'agencia de publicidade', 'agência de publicidade']
    exclude_keywords = ['carne', 'alimento', 'alimenta', 'hortifruti', 'biscoito', 'refeic', 'combustivel', 'medicamento', 'farmac', 'limpeza', 'material de constru']
    agencias = ["BRASIL84", "POSITIVA COMUNICA", "POWER SOM", "PEQUI MIDIA"]

    ad_despesas = []
    for d in despesas_list:
        credor = (d.get("credor") or d.get("creditor") or "").lower()
        if any(ex in credor for ex in exclude_keywords):
            continue
        if any(ag in credor.upper() for ag in agencias) or any(k in credor for k in ad_keywords):
            ad_despesas.append(d)

    rastro = []
    for d in ad_despesas:
        if is_cancelled and is_cancelled():
            break
        orgao = d.get("orgao") or ORGAO_PREFEITURA
        base = portal_base_for(orgao)
        prefix = portal_prefix_for(orgao)
        credor = d.get("credor") or d.get("creditor") or ""
        num_emp = d.get("numeroempenho") or d.get("number") or ""
        id_col = d.get("id_coluna")
        ano_emp = str(d.get("anoempenho") or d.get("year") or CURRENT_YEAR)
        dt_emiss = d.get("dataemiss") or d.get("date_text") or ""
        ve = parse_amount(d.get("valorEmpenhado") or d.get("amount_empenhado")) or 0.0
        vp_total = parse_amount(d.get("valorPago") or d.get("amount_pago")) or 0.0
        cnpj = ""
        m_cnpj = re.search(r"(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}|\d{3}\.\d{3}\.\d{3}-\d{2})", credor)
        if m_cnpj:
            cnpj = m_cnpj.group(1)
        url = f"{base}/despesas/moredetails/{id_col}"
        try:
            props = fetch_inertia_props(url, timeout=30)
        except Exception as e:
            logger.error(f"Erro ao detalhar empenho de publicidade {num_emp}: {e}")
            props = {}
        emp_obj = props.get("empenho") or {}
        est = (props.get("estruturalDotacao") or {}).get("estrutural") or ""
        descr = clean_text(emp_obj.get("descr_empenho"))
        subelem = clean_text(emp_obj.get("subelemento"))
        link = (emenda_links or {}).get(f"{num_emp}|{ano_emp}") if orgao == ORGAO_PREFEITURA else None
        lancs = props.get("lancamentosContabeis") or []

        liq = {}
        for lc in lancs:
            tipo_l = lc.get("tipo_lancamento") or ""
            nro = lc.get("nro_liquidacao")
            valor = parse_amount(lc.get("valor_lancamento")) or 0.0
            if tipo_l == "LIQUIDAÇÃO":
                item = liq.setdefault(nro, {"nf": lc.get("nota_fiscal") or "-", "data": lc.get("data_lancamento"),
                                            "hist": "", "liq": 0.0, "anul": 0.0, "pago": 0.0, "data_pag": ""})
                item["liq"] += valor
                item["hist"] = clean_text(lc.get("historico_lancamento")) or item["hist"]
                item["nf"] = lc.get("nota_fiscal") or item["nf"]
        for lc in lancs:
            tipo_l = lc.get("tipo_lancamento") or ""
            nro = lc.get("nro_liquidacao")
            valor = parse_amount(lc.get("valor_lancamento")) or 0.0
            if nro in liq:
                if tipo_l == "ANULAÇÃO DE LIQUIDAÇÃO":
                    liq[nro]["anul"] += valor
                elif tipo_l == "PAGAMENTO":
                    liq[nro]["pago"] += valor
                    dt = lc.get("data_lancamento") or ""
                    liq[nro]["data_pag"] = dt

        origem = derive_origin(orgao, [descr] + [i["hist"] for i in liq.values()], est, link, parlamentares)
        dot_txt = decode_dotacao(est).get("legivel", "")
        if liq:
            for nro, it in sorted(liq.items(), key=lambda kv: (kv[0] is None, kv[0])):
                cls = classify_ad_history(it["hist"])
                liq_liquida = it["liq"] - it["anul"]
                if liq_liquida <= 0.009:
                    situacao = "Anulada (não paga)"
                elif it["pago"] >= liq_liquida - 0.01:
                    situacao = "Paga"
                elif it["pago"] > 0:
                    situacao = "Paga parcialmente"
                else:
                    situacao = "Liquidada — pagamento pendente"
                rastro.append({
                    "record_key": f"{prefix}{ano_emp}|{num_emp}|NF{it['nf']}|L{nro}", "year": ano_emp, "empenho": num_emp,
                    "data_emiss": it["data"] or dt_emiss, "credor": credor, "cnpj_cpf": cnpj,
                    "destinacao": cls["destino"], "nota_fiscal": f"NF {it['nf']}", "tipo_midia": cls["tipo_midia"],
                    "valor_empenhado": ve, "valor_liquidado": max(liq_liquida, 0.0),
                    "valor_pago": it["pago"] if situacao != "Anulada (não paga)" else 0.0,
                    "historico": it["hist"], "subelemento": subelem, "dotacao": est, "url": url, "updated_at": now,
                    "destino_original": cls["destino_original"], "quem_destinou": origem["quem"],
                    "autoridade": origem["autoridade"], "origem_recurso": dot_txt, "descricao_empenho": descr,
                    "campanha": cls["campanha"], "id_coluna": id_col, "orgao": orgao,
                    "situacao_nf": situacao, "data_pagamento": it["data_pag"], "valor_anulado": it["anul"],
                })
        else:
            cls = classify_ad_history(descr or credor)
            rastro.append({
                "record_key": f"{prefix}{ano_emp}|{num_emp}|DIRETO", "year": ano_emp, "empenho": num_emp,
                "data_emiss": dt_emiss, "credor": credor, "cnpj_cpf": cnpj,
                "destinacao": cls["destino"] if cls["destino"].startswith("Sem veículo") is False else "Contratação direta / evento / divulgação (sem NF detalhada)",
                "nota_fiscal": "-", "tipo_midia": cls["tipo_midia"], "valor_empenhado": ve,
                "valor_liquidado": parse_amount(d.get("valorLiquidado") or d.get("amount_liquidado")) or 0.0,
                "valor_pago": vp_total, "historico": descr or credor, "subelemento": subelem, "dotacao": est, "url": url,
                "updated_at": now, "destino_original": cls["destino_original"], "quem_destinou": origem["quem"],
                "autoridade": origem["autoridade"], "origem_recurso": dot_txt, "descricao_empenho": descr,
                "campanha": cls["campanha"], "id_coluna": id_col, "orgao": orgao,
                "situacao_nf": "Sem NF detalhada no portal", "data_pagamento": "", "valor_anulado": 0.0,
            })
    return rastro


# ============================================================
# DIÁRIAS, OBRAS, CONVÊNIOS E VEÍCULOS (Prefeitura + Câmara)
# ============================================================

def collect_official_per_diem(selected_year=None, update_status=None, is_cancelled=None, portal=None):
    portal = portal or PORTALS[0]
    orgao = portal["orgao"]
    source = f"{portal['label']} (Diárias e Viagens)"
    if update_status:
        update_status(f"{orgao}: consultando Diárias e Viagens Oficiais...")
    try:
        data = fetch_json_list(portal["base"], "diarias/getsearchdiarias", timeout=90)
        for row in data:
            row["orgao"] = orgao
        return data, {"source_name": source, "records_count": len(data), "state": "dados coletados", "details": f"{len(data)} diárias carregadas."}
    except Exception as e:
        logger.error(f"Erro ao coletar diárias ({orgao}): {e}")
    return [], {"source_name": source, "records_count": 0, "state": "erro", "details": "Falha na requisição."}


def enrich_convenio_concedido(portal_base, item):
    """Enriquece convênio concedido (APAC, OSCs, etc.) com valores, datas, emendas e documentos oficiais."""
    enriched = dict(item)
    enriched["tipo_convenio"] = "Concedido"
    enriched["orgao_sdp"] = _orgao_or_default(enriched.get("orgao"))
    id_col = enriched.get("id_coluna")
    base = str(portal_base or "").rstrip("/")
    detail_url = f"{base}/conveniosconcedidos/moredetails/{id_col}" if id_col else ""
    if detail_url:
        enriched["url"] = detail_url
    if not detail_url:
        return enriched

    try:
        props = fetch_inertia_props(detail_url) or {}
    except Exception as exc:
        logger.warning(f"Falha ao detalhar convênio concedido {id_col}: {exc}")
        return enriched

    det = props.get("convenios")
    if isinstance(det, dict):
        if det.get("dtassinatura"):
            enriched["dtassinatura"] = det.get("dtassinatura")
        dt_ini = clean_text(det.get("dtinivigencia") or "")
        dt_fim = clean_text(det.get("dtfimvigencia") or "")
        dt_vig = clean_text(det.get("dtvigencia") or (" até ".join(x for x in (dt_ini, dt_fim) if x)))
        if dt_vig:
            enriched["dtvigencia"] = dt_vig
        if det.get("valortotal") is not None:
            enriched["valortotal"] = det.get("valortotal")
        if det.get("valorrepasse") is not None:
            enriched["valor_repasse"] = det.get("valorrepasse")
        if det.get("valorcontrapartida") is not None:
            enriched["valor_contrapartida"] = det.get("valorcontrapartida")
        if det.get("tipoinstrumento"):
            enriched["tipoinstrumento"] = det.get("tipoinstrumento")
        if det.get("status"):
            enriched["status"] = det.get("status")
        if det.get("nome_beneficiario"):
            enriched["nome_beneficiario"] = det.get("nome_beneficiario")
        if det.get("nome_responsassinatura"):
            enriched["responsavel_assinatura"] = det.get("nome_responsassinatura")
        if det.get("orgao") or det.get("unidade"):
            enriched["secretaria_gestora"] = clean_text(det.get("orgao") or det.get("unidade"))
        if det.get("objeto"):
            enriched["objeto"] = det.get("objeto")

    emendas = props.get("vinculacoesEmendas") or []
    if isinstance(emendas, list) and emendas:
        em_parts = []
        em_sum = 0.0
        for em in emendas[:10]:
            if not isinstance(em, dict):
                continue
            parl = _fix_mojibake(em.get("c04_parlamentarproponente") or "")
            ano = clean_text(em.get("c04_anoemenda") or "")
            tipo_em = _fix_mojibake(em.get("c04_tipoemenda") or "")
            v_em = parse_amount(em.get("c04_valoralocado")) or 0.0
            em_sum += v_em
            meta = ", ".join(x for x in (ano, tipo_em) if x)
            label = f"{parl} ({meta})" if meta else parl
            if v_em > 0:
                label = f"{label} — {format_amount(v_em)}"
            if label:
                em_parts.append(label)
        if em_parts:
            enriched["emendas_resumo"] = " | ".join(em_parts)
        if not (parse_amount(enriched.get("valortotal")) or parse_amount(enriched.get("valor_repasse"))) and em_sum > 0:
            enriched["valortotal"] = em_sum

    repasses = props.get("repasses") or []
    prest = props.get("prestacaocontas") or []
    rep_bits = []
    if isinstance(repasses, list) and repasses:
        rep_total = sum(
            parse_amount(r.get("valor") or r.get("valorrepasse") or r.get("c08_valor") or r.get("vlrepasse")) or 0.0
            for r in repasses if isinstance(r, dict)
        )
        rep_msg = f"{len(repasses)} repasse(s)"
        if rep_total > 0:
            rep_msg += f" ({format_amount(rep_total)})"
        rep_bits.append(rep_msg)
    if isinstance(prest, list) and prest:
        rep_bits.append(f"{len(prest)} prestação(ões) de contas")
    if rep_bits:
        enriched["repasses_resumo"] = " | ".join(rep_bits)

    docs = props.get("documentos") or []
    if isinstance(docs, list) and docs:
        doc_names = []
        for doc in docs[:10]:
            if not isinstance(doc, dict):
                continue
            name = _fix_mojibake(doc.get("c15_nomearquivo") or doc.get("c15_descricao") or "")
            if name:
                doc_names.append(name)
        if doc_names:
            enriched["documentos_resumo"] = " | ".join(doc_names)

    return enriched


def collect_public_works_and_agreements(update_status=None, is_cancelled=None, portal=None):
    portal = portal or PORTALS[0]
    orgao = portal["orgao"]
    source = f"{portal['label']} (Obras e Convênios)"
    if update_status:
        update_status(f"{orgao}: consultando Obras Públicas e Convênios...")
    obras, convenios = [], []
    try:
        obras = fetch_json_list(portal["base"], "obras/getsearchobras")
        for it in obras:
            it["orgao"] = orgao
        try:
            for it in fetch_json_list(portal["base"], "conveniosrecebidos/getsearchconveniosrecebidos"):
                it["tipo_convenio"] = "Recebido"
                it["orgao"] = orgao
                it["orgao_sdp"] = orgao
                it["beneficiario_nome"] = it.get("concedente") or it.get("convenente") or ""
                if it.get("id_coluna"):
                    it["url"] = f"{portal['base'].rstrip('/')}/conveniosrecebidos/moredetails/{it.get('id_coluna')}"
                convenios.append(it)
        except Exception as exc:
            logger.warning(f"Convênios Recebido ({orgao}): {exc}")

        try:
            concedidos_raw = fetch_json_list(portal["base"], "conveniosconcedidos/getsearchconveniosconcedidos")
            for it in concedidos_raw:
                it["tipo_convenio"] = "Concedido"
                it["orgao"] = orgao
                it["orgao_sdp"] = orgao
                if it.get("id_coluna"):
                    it["url"] = f"{portal['base'].rstrip('/')}/conveniosconcedidos/moredetails/{it.get('id_coluna')}"
            if concedidos_raw:
                if update_status:
                    update_status(f"{orgao}: detalhando {len(concedidos_raw)} convênio(s) concedido(s) a entidades...")
                with ThreadPoolExecutor(max_workers=6) as pool:
                    futures = [pool.submit(enrich_convenio_concedido, portal["base"], it) for it in concedidos_raw]
                    for idx_f, fut in enumerate(futures):
                        if is_cancelled and is_cancelled():
                            convenios.extend(concedidos_raw[idx_f:])
                            break
                        try:
                            convenios.append(fut.result())
                        except Exception as exc_item:
                            logger.warning(f"Erro ao enriquecer convênio concedido ({orgao}): {exc_item}")
                            convenios.append(concedidos_raw[idx_f])
        except Exception as exc:
            logger.warning(f"Convênios Concedido ({orgao}): {exc}")

        return obras, convenios, {"source_name": source, "records_count": len(obras) + len(convenios), "state": "dados coletados",
                                  "details": f"{len(obras)} obras e {len(convenios)} convênios."}
    except Exception as e:
        logger.error(f"Erro ao coletar obras e convênios ({orgao}): {e}")
    return [], [], {"source_name": source, "records_count": 0, "state": "erro", "details": "Falha na requisição."}


def collect_fleet_vehicles(update_status=None, is_cancelled=None, portal=None):
    portal = portal or PORTALS[0]
    orgao = portal["orgao"]
    source = f"{portal['label']} (Frota de Veículos)"
    if update_status:
        update_status(f"{orgao}: consultando Frota Oficial de Veículos...")
    try:
        data = fetch_json_list(portal["base"], "veiculos/getsearchveiculos")
        for row in data:
            row["orgao"] = orgao
        return data, {"source_name": source, "records_count": len(data), "state": "dados coletados", "details": f"{len(data)} veículos carregados."}
    except Exception as e:
        logger.error(f"Erro ao coletar veículos ({orgao}): {e}")
    return [], {"source_name": source, "records_count": 0, "state": "erro", "details": "Falha na requisição."}


# ============================================================
# EMENDAS PARLAMENTARES (Municipais, Estaduais e Federais)
# ============================================================

def _sum_amounts(items, key):
    return sum(parse_amount(i.get(key)) or 0.0 for i in items)


def format_emenda_situacao(em, props=None, recebido=0.0, empenhado=0.0, liquidado=0.0, pago=0.0):
    """Consolida situação oficial, despacho/impedimento, convênio e estágio de pagamento da emenda."""
    props = props or {}
    situacao_map = {
        "aprovada": "Aprovada",
        "aguardando_analise_secretaria": "Aguardando Análise da Secretaria",
        "aguardando_analise": "Aguardando Análise",
        "exequivel": "Exequível",
        "inexequivel": "Inexequível",
    }
    raw_sit = clean_text(em.get("c04_situacaoemenda"))
    sit_base = situacao_map.get(raw_sit.lower(), raw_sit.replace("_", " ").capitalize() if raw_sit else "")

    despacho = clean_text(em.get("c04_despachos"))
    if despacho:
        desp_norm = normalize(despacho)
        if "impedimento" in desp_norm or "inexequ" in desp_norm:
            resumo_desp = despacho[:110].rstrip(" .") + ("..." if len(despacho) > 110 else "")
            if not sit_base:
                sit_base = f"Impedimento Técnico ({resumo_desp})"
            elif "impedimento" not in normalize(sit_base):
                sit_base = f"{sit_base} • {resumo_desp}"
        elif not sit_base:
            resumo_desp = despacho[:90].rstrip(" .") + ("..." if len(despacho) > 90 else "")
            sit_base = resumo_desp

    conv = props.get("conveniosconcedidos")
    conv_part = ""
    if isinstance(conv, dict) and (conv.get("c10_numero") or conv.get("c10_status")):
        inst_raw = clean_text(conv.get("c10_tipoinstrumento"))
        inst = re.sub(r"^\d+\s*-\s*", "", inst_raw).strip() or "Convênio"
        num_c = clean_text(conv.get("c10_numero"))
        st_c = clean_text(conv.get("c10_status")).capitalize()
        conv_lbl = f"{inst} {num_c}".strip()
        if st_c:
            conv_lbl += f" ({st_c})"
        conv_part = conv_lbl

    if pago > 0:
        if empenhado > 0 and pago < (empenhado - 0.01):
            exec_part = "Pago parcialmente"
        else:
            exec_part = "Pago"
    elif liquidado > 0:
        exec_part = "Liquidado (Aguardando Pagamento)"
    elif empenhado > 0:
        exec_part = "Empenhado"
    elif recebido > 0:
        exec_part = "Recurso Recebido"
    else:
        exec_part = ""

    partes = []
    for p in (sit_base, conv_part, exec_part):
        if p and p not in partes:
            partes.append(p)
    return " • ".join(partes) if partes else "Cadastrada / Em Tramitação"


def _clean_recebedores_text(recebedores, vincs, executor):
    """Formata o nome/CNPJ do beneficiário ou fornecedor sem máscaras vazias."""
    parts = []
    for r in recebedores or []:
        nome = clean_text(r.get("recebedor_nome"))
        cnpj_raw = clean_text(r.get("recebedor_cnpj"))
        cnpj_digits = re.sub(r"\D", "", cnpj_raw)
        if cnpj_digits and nome:
            parts.append(f"{cnpj_raw} - {nome}")
        elif nome:
            parts.append(nome)
    if parts:
        return "; ".join(dict.fromkeys(parts))
    credores = [clean_text(v.get("credor")) for v in (vincs or []) if clean_text(v.get("credor"))]
    if credores:
        return "; ".join(dict.fromkeys(credores))
    return clean_text(executor)


def collect_emendas_portal(update_status, is_cancelled=None, workers=6):
    """Emendas registradas no portal da Prefeitura (todas as esferas, incluindo 2025/2026) + empenhos vinculados."""
    from concurrent.futures import ThreadPoolExecutor
    source = "Portal da Transparência da Prefeitura (Emendas Parlamentares)"
    update_status("Emendas: lendo o cadastro de emendas parlamentares do portal da Prefeitura...")
    try:
        lst = fetch_json_list(URL_PORTAL_BASE, "emendasparlamentares/getsearchemendasparlamentares")
    except Exception as exc:
        return [], {"source_name": source, "records_count": 0, "state": "erro", "details": f"Falha: {exc}"}

    # Mesclar eventuais registros exclusivos do endpoint de Emendas PIX
    try:
        pix_lst = fetch_json_list(URL_PORTAL_BASE, "emendaspix/getsearchemendaspix")
        seen_ids = {str(x.get("id_coluna") or x.get("c04_codigo")) for x in lst if (x.get("id_coluna") or x.get("c04_codigo")) is not None}
        for px in pix_lst:
            pid = str(px.get("id_coluna") or px.get("c04_codigo"))
            if pid not in seen_ids:
                lst.append(px)
                seen_ids.add(pid)
    except Exception:
        pass

    def detail(it):
        if is_cancelled and is_cancelled():
            return it, {}
        try:
            return it, fetch_inertia_props(f"{URL_PORTAL_BASE}/emendasparlamentares/moredetails/{it.get('id_coluna')}")
        except Exception:
            return it, {}

    records = []
    ex = ThreadPoolExecutor(max_workers=workers)
    try:
        results = list(ex.map(detail, lst))
    finally:
        ex.shutdown(wait=False)
    for it, props in results:
        if is_cancelled and is_cancelled():
            break
        em = props.get("emendas") or it
        rec_list = props.get("emendasrecebimentos") or []
        vinc = props.get("empenhosvinculados") or []
        recebedores = props.get("recebedores") or []
        conv = props.get("conveniosconcedidos") if isinstance(props.get("conveniosconcedidos"), dict) else {}
        funcao = (props.get("funcao") or [{}])[0].get("funcao", "") if props.get("funcao") else ""
        subf = (props.get("subfuncao") or [{}])[0].get("subfuncao", "") if props.get("subfuncao") else ""
        nat = (props.get("gruponatdespesa") or [{}])[0].get("gruponatdespesa", "") if props.get("gruponatdespesa") else ""
        objeto = clean_text(em.get("c04_objetodespesa")) or clean_text(conv.get("c10_objeto"))
        executor = clean_text(em.get("c04_orgaoentidadeexecutora"))
        vincs = [{
            "numero": clean_text(v.get("numeroempenho")), "ano": v.get("anoempenho"), "id_coluna": v.get("id_coluna"),
            "credor": clean_text(v.get("credor")), "data": v.get("dataemiss"),
            "empenhado": parse_amount(v.get("valorempenhado")) or 0.0, "liquidado": parse_amount(v.get("valorliquidado")) or 0.0,
            "pago": parse_amount(v.get("valorpago")) or 0.0, "anulado": parse_amount(v.get("valoranulado")) or 0.0,
        } for v in vinc]
        benef = _clean_recebedores_text(recebedores, vincs, executor)
        recs = [{"data": r.get("c05_datadisponibilizacao"), "valor": parse_amount(r.get("c05_valortotal") or r.get("c05_valorrecebido")) or 0.0} for r in rec_list]
        recebido_tot = sum(r["valor"] for r in recs)
        empenhado_tot = sum(v["empenhado"] for v in vincs)
        liquidado_tot = sum(v["liquidado"] for v in vincs)
        pago_tot = sum(v["pago"] for v in vincs)
        texto_aplicacao = " ".join([objeto] + [v["credor"] for v in vincs])
        sinal = ""
        if EVENTO_RE.search(texto_aplicacao):
            sinal = "⚠ Possível evento/show/festa — conferir a aplicação"
        nivel_raw = clean_text(em.get("c04_esfera")) or "Municipal"
        nivel = nivel_raw.capitalize() if nivel_raw.islower() else nivel_raw
        eid = em.get("c04_codigo") or it.get("id_coluna")
        situacao_fmt = format_emenda_situacao(
            em, props, recebido=recebido_tot, empenhado=empenhado_tot, liquidado=liquidado_tot, pago=pago_tot
        )
        records.append({
            "record_key": f"PORTAL|{eid}", "origem": "portal", "nivel": nivel, "ano": str(em.get("c04_anoemenda") or ""),
            "parlamentar": smart_title(em.get("c04_parlamentarproponente")), "partido": clean_text(em.get("c04_partido")),
            "tipo_emenda": clean_text(em.get("c04_tipoemenda")).capitalize() if clean_text(em.get("c04_tipoemenda")).islower() else clean_text(em.get("c04_tipoemenda")),
            "identificacao": clean_text(em.get("c04_identificacaoemenda")),
            "forma_repasse": clean_text(em.get("c04_formarepasse")),
            "valor": parse_amount(em.get("c04_valoralocado")) or 0.0, "recebido": recebido_tot,
            "empenhado": empenhado_tot, "liquidado": liquidado_tot,
            "pago": pago_tot, "qtd_empenhos": len(vincs), "objeto": objeto, "executor": executor,
            "beneficiario": benef, "localidade": clean_text(em.get("c04_localidadebeneficiada")),
            "funcao": " / ".join(x for x in (funcao, subf) if x), "natureza": nat,
            "situacao": situacao_fmt, "inicio": clean_text(em.get("c04_cronograma_inicio")),
            "fim": clean_text(em.get("c04_cronograma_fim")), "sinal": sinal,
            "vinculos": json.dumps(vincs, ensure_ascii=False), "recebimentos": json.dumps(recs, ensure_ascii=False),
            "fonte": source, "url": f"{URL_PORTAL_BASE}/emendasparlamentares/moredetails/{it.get('id_coluna')}",
            "url2": f"{URL_PORTAL_BASE}/emendasparlamentares",
        })
    return records, {"source_name": source, "records_count": len(records), "state": "dados coletados" if records else "sem registros",
                     "details": f"{len(records)} emendas (municipais, estaduais e federais) com empenhos vinculados."}


def collect_transferegov_especiais(update_status, is_cancelled=None):
    """TransfereGov — Transferências Especiais (emenda Pix) destinadas ao CNPJ da Prefeitura de Pirapora."""
    source = "TransfereGov — Transferências Especiais (Emenda Pix)"
    update_status("Emendas: consultando o TransfereGov (Transferências Especiais / emenda Pix)...")
    H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    base = f"{TRANSFEREGOV_API}/transferenciasespeciais"
    try:
        def get(path, params):
            r = SESSION.get(f"{base}/{path}", params=params, headers=H, timeout=90)
            r.raise_for_status()
            return r.json()

        planos = get("plano_acao_especial", {"cnpj_beneficiario_plano_acao": f"eq.{PREFEITURA_CNPJ}", "limit": 2000})
        if not planos:
            return [], {"source_name": source, "records_count": 0, "state": "sem registros", "details": "Nenhum plano de ação encontrado."}
        ids = ",".join(str(p["id_plano_acao"]) for p in planos)
        execs = get("executor_especial", {"id_plano_acao": f"in.({ids})", "limit": 2000})
        emps = get("empenho_especial", {"id_plano_acao": f"in.({ids})", "limit": 2000})
        pts = get("plano_trabalho_especial", {"id_plano_acao": f"in.({ids})", "limit": 2000})
        dhs, obs = [], []
        if emps:
            eids = ",".join(str(e["id_empenho"]) for e in emps)
            dhs = get("documento_habil_especial", {"id_empenho": f"in.({eids})", "limit": 4000})
            if dhs:
                dids = ",".join(str(x["id_dh"]) for x in dhs)
                obs = get("ordem_pagamento_ordem_bancaria_especial", {"id_dh": f"in.({dids})", "limit": 4000})
    except Exception as exc:
        return [], {"source_name": source, "records_count": 0, "state": "erro", "details": f"Falha ao consultar o TransfereGov: {exc}"}

    ex_by = {}
    for e in execs:
        ex_by.setdefault(e["id_plano_acao"], []).append(e)
    pt_by = {p["id_plano_acao"]: p for p in pts}
    emp_by = {}
    for e in emps:
        emp_by.setdefault(e["id_plano_acao"], []).append(e)
    dh_by_emp = {}
    for d in dhs:
        dh_by_emp.setdefault(d["id_empenho"], []).append(d)
    ob_by_dh = {}
    for o in obs:
        ob_by_dh.setdefault(o["id_dh"], []).append(o)

    records = []
    for p in planos:
        pid = p["id_plano_acao"]
        executores = ex_by.get(pid, [])
        objeto = " | ".join(clean_text(e.get("objeto_executor")) for e in executores if e.get("objeto_executor"))
        executor = "; ".join(sorted({clean_text(e.get("nome_executor")) for e in executores if e.get("nome_executor")}))
        vincs, recs = [], []
        total_emp = total_pago = 0.0
        for e in emp_by.get(pid, []):
            total_emp += float(e.get("valor_empenho") or 0)
            for d in dh_by_emp.get(e["id_empenho"], []):
                for o in ob_by_dh.get(d["id_dh"], []):
                    if o.get("data_emissao_ob"):
                        v = float(d.get("valor_dh") or 0)
                        total_pago += v
                        recs.append({"data": o.get("data_emissao_ob"), "valor": v, "ob": o.get("numero_ordem_bancaria"),
                                     "situacao": o.get("descricao_situacao_op")})
            vincs.append({"numero": e.get("numero_empenho"), "ano": (e.get("data_emissao_empenho") or "")[:4],
                          "credor": "UNIÃO (Tesouro Nacional) → " + clean_text(e.get("nome_beneficiario_empenho")),
                          "data": e.get("data_emissao_empenho"), "empenhado": float(e.get("valor_empenho") or 0),
                          "liquidado": 0.0, "pago": 0.0, "anulado": 0.0})
        pt = pt_by.get(pid, {})
        sinal = "⚠ Possível evento/show/festa — conferir a aplicação" if EVENTO_RE.search(objeto or "") else ""
        records.append({
            "record_key": f"TG|{pid}", "origem": "transferegov", "nivel": "Federal", "ano": str(p.get("ano_plano_acao") or ""),
            "parlamentar": clean_text(p.get("nome_parlamentar_emenda_plano_acao")), "partido": "",
            "tipo_emenda": "Transferência Especial (Emenda Pix)", "identificacao": clean_text(p.get("codigo_plano_acao")),
            "forma_repasse": "Transferência Especial", "valor": float(p.get("valor_custeio_plano_acao") or 0) + float(p.get("valor_investimento_plano_acao") or 0),
            "recebido": total_pago, "empenhado": total_emp, "liquidado": total_pago, "pago": total_pago, "qtd_empenhos": len(vincs),
            "objeto": objeto, "executor": executor, "beneficiario": clean_text(p.get("nome_beneficiario_plano_acao")),
            "localidade": "PIRAPORA/MG", "funcao": clean_text(p.get("codigo_descricao_areas_politicas_publicas_plano_acao")),
            "natureza": "Custeio" if float(p.get("valor_custeio_plano_acao") or 0) > 0 else "Investimento",
            "situacao": f"Plano: {p.get('situacao_plano_acao', '')} • Trabalho: {pt.get('situacao_plano_trabalho', '-')}",
            "inicio": (pt.get("data_inicio_execucao_plano_trabalho") or "")[:10], "fim": (pt.get("data_fim_execucao_plano_trabalho") or "")[:10],
            "sinal": sinal, "vinculos": json.dumps(vincs, ensure_ascii=False), "recebimentos": json.dumps(recs, ensure_ascii=False),
            "fonte": source, "url": f"{base}/plano_acao_especial?id_plano_acao=eq.{pid}",
            "url2": TRANSFEREGOV_ESPECIAIS_SITE,
        })
    return records, {"source_name": source, "records_count": len(records), "state": "dados coletados",
                     "details": f"{len(records)} planos de ação de transferência especial para a Prefeitura de Pirapora."}


def collect_emendas_estaduais_mg(update_status, is_cancelled=None):
    """Indicações de emendas estaduais (ALMG) destinadas a Pirapora — Dados Abertos de Minas Gerais."""
    import csv as _csv
    source = "Dados Abertos MG — Emendas Parlamentares Estaduais"
    update_status("Emendas: baixando a base estadual de emendas (dados.mg.gov.br)...")
    try:
        records = []
        with SESSION.get(MG_EMENDAS_ESTADUAIS_CSV, stream=True, timeout=180, headers={"User-Agent": "Mozilla/5.0"}) as r:
            r.raise_for_status()
            for raw in r.iter_lines(decode_unicode=False):
                if is_cancelled and is_cancelled():
                    break
                line = raw.decode("utf-8-sig", errors="replace")
                if "3151206" not in line and "PIRAPORA" not in line.upper():
                    continue
                row = next(_csv.reader([line], delimiter=";"))
                if len(row) < 36 or normalize(row[14]) != "pirapora":
                    continue
                late = [c.strip() for c in row[36:] if c.strip()]
                descr = max([c for c in late if re.search(r"[A-Za-zÀ-ú]{4}", c) and len(c) > 25] or [""], key=len)
                status_exec = next((c for c in late if re.search(r"PAGO|SIAFI|CADASTRADO|VIGENTE|ANDAMENTO|CANCEL|CONCLU", c, re.I)), "")
                tipo = clean_text(row[10])
                valor = parse_amount(row[35]) or 0.0
                parl = smart_title(row[8])
                texto = " ".join([descr, clean_text(row[21]), clean_text(row[17])])
                records.append({
                    "record_key": f"MG|{row[0]}|{row[3]}", "origem": "mg_estadual", "nivel": "Estadual", "ano": clean_text(row[3]),
                    "parlamentar": parl, "partido": "", "tipo_emenda": f"Indicação — {tipo}", "identificacao": clean_text(row[0]),
                    "forma_repasse": tipo, "valor": valor, "recebido": 0.0, "empenhado": 0.0, "liquidado": 0.0, "pago": 0.0,
                    "qtd_empenhos": 0, "objeto": clean_text(descr) or clean_text(row[21]), "executor": clean_text(row[7]),
                    "beneficiario": clean_text(row[17]), "localidade": "PIRAPORA/MG",
                    "funcao": clean_text(row[25]), "natureza": clean_text(row[23]),
                    "situacao": f"{clean_text(row[13])} • {status_exec}".strip(" •"), "inicio": "", "fim": "",
                    "sinal": "⚠ Possível evento/show/festa — conferir a aplicação" if EVENTO_RE.search(texto) else "",
                    "vinculos": "[]", "recebimentos": "[]", "fonte": source,
                    "url": "https://dados.mg.gov.br/dataset/portal_emendas_estaduais", "url2": URL_EMENDAS_MG_PORTAL,
                })
        return records, {"source_name": source, "records_count": len(records), "state": "dados coletados" if records else "sem registros",
                         "details": f"{len(records)} indicações de deputados estaduais para Pirapora."}
    except Exception as exc:
        return [], {"source_name": source, "records_count": 0, "state": "erro", "details": f"Falha: {exc}"}


def collect_municipal_contracts(selected_year, update_status, is_cancelled=None, max_detail_fetches=25, portal=None):
    portal = portal or PORTALS[0]
    base = portal["base"]
    records = []
    source_name = portal["label"]
    
    if is_cancelled and is_cancelled():
        return [], {"source_name": source_name, "records_count": 0, "state": "consulta cancelada", "details": "Cancelado pelo usuário."}

    update_status("Portal Municipal: consultando relação de contratações...")
    
    # 1. Carregar mapeamento de licitações para enriquecer modalidade
    licitacoes_map = {}
    try:
        lic_params = {} if selected_year == ALL_YEARS else {"ano": str(selected_year)}
        r_lic = SESSION.get(f"{base}/licitacoes/getsearchlicitacoes", params=lic_params, timeout=40)
        if r_lic.status_code == 200 and r_lic.text.strip().startswith("["):
            lic_data = r_lic.json()
            for lic in lic_data:
                num_proc = clean_text(lic.get("numerodoprocesso"))
                if num_proc:
                    licitacoes_map[num_proc] = {
                        "modalidade": clean_text(lic.get("modalidade")),
                        "situacao": clean_text(lic.get("situacao")),
                        "valorestimado": parse_amount(lic.get("valorestimado")),
                        "valorhomologado": parse_amount(lic.get("valorhomologado")),
                    }
    except Exception as exc:
        update_status(f"Portal Municipal: aviso ao consultar licitações ({exc}). Continuando com contratos...")

    # 2. Consultar listagem de contratos
    params = {} if selected_year == ALL_YEARS else {"ano": str(selected_year)}
    try:
        resp = SESSION.get(f"{base}/contratos/getsearchcontratos", params=params, timeout=60)
    except requests.RequestException as exc:
        return [], {
            "source_name": source_name,
            "records_count": 0,
            "state": "fonte indisponível",
            "details": f"Falha de conexão com o portal: {exc}",
        }

    if resp.status_code != 200:
        return [], {
            "source_name": source_name,
            "records_count": 0,
            "state": "fonte indisponível",
            "details": f"Portal da Prefeitura retornou código HTTP {resp.status_code}.",
        }

    try:
        data = resp.json()
        if not isinstance(data, list):
            return [], {
                "source_name": source_name,
                "records_count": 0,
                "state": "erro ao interpretar a fonte",
                "details": "A resposta do portal municipal não veio em formato de lista JSON.",
            }
    except Exception as exc:
        return [], {
            "source_name": source_name,
            "records_count": 0,
            "state": "erro ao interpretar a fonte",
            "details": f"Erro ao decodificar JSON do portal municipal: {exc}",
        }

    total_found = len(data)
    if total_found == 0:
        return [], {
            "source_name": source_name,
            "records_count": 0,
            "state": "consulta concluída sem registros",
            "details": f"Nenhum contrato retornado para o filtro '{selected_year}'.",
        }

    update_status(f"Portal Municipal: {total_found} contratos localizados. Enriquecendo detalhes...")

    # Carregar do banco contratos já enriquecidos para evitar requisições redundantes
    cached_details = {}
    conn = None
    try:
        conn = db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT record_key, cnpj, modality, process_number, additives_summary, payments_summary FROM contracts WHERE cnpj != ''")
        for r in cursor.fetchall():
            cached_details[r[0]] = {
                "cnpj": r[1],
                "modality": r[2],
                "process_number": r[3],
                "additives_summary": r[4],
                "payments_summary": r[5],
            }
    except Exception:
        pass
    finally:
        if conn:
            conn.close()

    detail_fetches_done = 0

    for idx, item in enumerate(data):
        if is_cancelled and is_cancelled():
            break

        cid = item.get("id_coluna")
        num_ano = clean_text(item.get("numeroano"))
        year = year_from_text(num_ano) or year_from_text(item.get("dtassinatura")) or str(selected_year)
        supplier = clean_text(item.get("contratado"))
        obj_text = clean_text(item.get("objeto"))
        amount = parse_amount(item.get("valortotal") or item.get("valor"))
        dt_sign = clean_text(item.get("dtassinatura"))
        dt_term = clean_text(item.get("dtvigencia") or f"{item.get('dtiniciovigencia', '')} até {item.get('dtfimvigencia', '')}")
        status = clean_text(item.get("situacao"))
        detail_url = f"{base}/contratos/moredetails/{cid}" if cid else f"{base}/contratos"

        rec_key = portal["prefix"] + contract_key({
            "year": year,
            "number": num_ano,
            "cnpj": "",
            "supplier": supplier,
            "object_text": obj_text,
        })

        cnpj = ""
        modality = ""
        proc_num = ""
        additives_summary = ""
        payments_summary = ""

        # Verificar se já temos em cache
        if rec_key in cached_details:
            cached = cached_details[rec_key]
            cnpj = cached.get("cnpj", "")
            modality = cached.get("modality", "")
            proc_num = cached.get("process_number", "")
            additives_summary = cached.get("additives_summary", "")
            payments_summary = cached.get("payments_summary", "")
        elif cid and detail_fetches_done < max_detail_fetches:
            # Enriquecer buscando página de detalhes
            try:
                detail_fetches_done += 1
                if detail_fetches_done % 5 == 0:
                    update_status(f"Portal Municipal: obtendo detalhes ({detail_fetches_done}/{min(total_found, max_detail_fetches)})...")
                
                r_det = SESSION.get(detail_url, timeout=12)
                if r_det.status_code == 200:
                    soup = BeautifulSoup(r_det.text, "html.parser")
                    app_div = soup.find(id="app")
                    if app_div and app_div.has_attr("data-page"):
                        props = json.loads(app_div["data-page"]).get("props", {})
                        c_info = props.get("contrato") or {}
                        cnpj = clean_text(c_info.get("cpfcnpjcontratado"))
                        modality = clean_text(c_info.get("tipoprocesso"))
                        proc_num = clean_text(c_info.get("numeroprocesso") or c_info.get("processolicitatorio"))
                        
                        full_obj = clean_text(c_info.get("objetocompleto"))
                        if full_obj:
                            obj_text = full_obj

                        aditamentos = props.get("aditamentos") or []
                        if aditamentos:
                            adit_desc = []
                            for a in aditamentos:
                                adit_desc.append(f"{a.get('tipo', 'Aditivo')} {a.get('numero', '')}: {a.get('tipoalteracao', '')} (R$ {a.get('valor', '0')})")
                            additives_summary = " | ".join(adit_desc)

                        detalhes = props.get("detalhes") or []
                        if detalhes:
                            payments_summary = f"{len(detalhes)} itens/posições contratuais registradas"

                time.sleep(0.05)
            except Exception:
                pass

        # Se a modalidade ainda estiver vazia, tentar casar com licitações
        if not modality and proc_num in licitacoes_map:
            modality = licitacoes_map[proc_num].get("modalidade", "")

        records.append({
            "record_key": rec_key,
            "year": year,
            "number": num_ano,
            "supplier": supplier,
            "cnpj": re.sub(r"\D", "", cnpj),
            "modality": modality,
            "process_number": proc_num,
            "object_text": obj_text,
            "date_text": dt_sign,
            "term_text": dt_term,
            "status": status,
            "amount": amount,
            "additives_summary": additives_summary,
            "payments_summary": payments_summary,
            "source": source_name,
            "url": detail_url,
            "extra": json.dumps(item, ensure_ascii=False),
            "organ": portal["organ_name"],
        })

    state = "dados coletados"
    details = f"{len(records)} contratos coletados com sucesso."
    if detail_fetches_done < total_found:
        details += f" ({detail_fetches_done} detalhados nesta etapa; demais sob demanda)."

    return records, {
        "source_name": source_name,
        "records_count": len(records),
        "state": state,
        "details": details,
    }


# ============================================================
# COLETOR 2: PORTAL NACIONAL DE CONTRATAÇÕES PÚBLICAS (PNCP)
# ============================================================

def supplier_cnpj_pncp(item):
    for field in ("niFornecedor", "cnpjFornecedor", "cpfCnpjFornecedor", "numeroDocumentoFornecedor"):
        digits = re.sub(r"\D", "", str(item.get(field) or ""))
        if len(digits) in (11, 14):
            return digits
    return ""


def collect_pncp_contracts(selected_year, update_status, is_cancelled=None):
    records = []
    source_name = "Portal Nacional de Contratações Públicas (PNCP)"

    if is_cancelled and is_cancelled():
        return [], {"source_name": source_name, "records_count": 0, "state": "consulta cancelada", "details": "Cancelado pelo usuário."}

    years = (
        list(range(PNCP_FIRST_YEAR, CURRENT_YEAR + 1))
        if selected_year == ALL_YEARS
        else [int(selected_year)]
    )

    if years and years[0] < PNCP_FIRST_YEAR:
        return [], {
            "source_name": source_name,
            "records_count": 0,
            "state": "consulta concluída sem registros",
            "details": f"A base de dados do PNCP cobre contratações a partir de {PNCP_FIRST_YEAR}.",
        }

    errors = []
    total_found_pncp = 0

    for org in CITY_ORGS:
        for year in years:
            if is_cancelled and is_cancelled():
                break

            start = date(year, 1, 1)
            end = min(date(year, 12, 31), date.today())
            if start > date.today():
                continue

            page_number = 1
            total_pages = 1

            while page_number <= min(total_pages, MAX_PNCP_PAGES):
                if is_cancelled and is_cancelled():
                    break

                update_status(f"PNCP: consultando ano {year}, página {page_number}...")

                params = {
                    "dataInicial": start.strftime("%Y%m%d"),
                    "dataFinal": end.strftime("%Y%m%d"),
                    "cnpjOrgao": org["cnpj"],
                    "pagina": page_number,
                    "tamanhoPagina": 100,
                }

                try:
                    time.sleep(REQUEST_PAUSE_SECONDS)
                    resp = SESSION.get(URL_PNCP_CONTRACTS, params=params, timeout=30)
                    
                    if resp.status_code == 204:
                        # 204 No Content é normal quando não há contratos no período
                        break
                    
                    if resp.status_code == 429:
                        errors.append("Limite de requisições do PNCP (HTTP 429). Aguarde alguns instantes.")
                        break

                    resp.raise_for_status()
                    payload = resp.json()
                    items = payload.get("data") or []
                    total_pages = int(payload.get("totalPaginas") or 1)
                    total_found_pncp += len(items)

                    for item in items:
                        unit = item.get("unidadeOrgao") or {}
                        ibge = clean_text(unit.get("codigoIbge") or unit.get("codigoIbgeMunicipio"))
                        city = clean_text(unit.get("municipioNome") or unit.get("nomeMunicipio"))

                        # Aceitar se for o código de Pirapora ou tiver o prefixo IBGE 315120
                        if ibge and not ibge.startswith(CITY_IBGE_PREFIX):
                            continue
                        if city and normalize(city) != normalize(CITY_NAME):
                            continue

                        published = clean_text(item.get("dataPublicacaoPncp") or item.get("dataPublicacaoPNCP"))
                        rec_year = year_from_text(published) or str(year)
                        num_contract = clean_text(item.get("numeroContratoEmpenho") or item.get("numeroControlePNCP"))
                        control = clean_text(item.get("numeroControlePNCP"))
                        supplier_name = clean_text(item.get("nomeRazaoSocialFornecedor") or item.get("nomeFornecedor"))
                        cnpj = supplier_cnpj_pncp(item)
                        obj_text = clean_text(item.get("objetoContrato") or item.get("objeto"))
                        amount = parse_amount(item.get("valorGlobal") or item.get("valorTotal") or item.get("valorInicial"))
                        dt_sign = clean_text(item.get("dataAssinatura"))
                        dt_term = f"{clean_text(item.get('dataVigenciaInicio'))} até {clean_text(item.get('dataVigenciaFim'))}".strip(" até ")
                        status = clean_text(item.get("situacaoContrato"))
                        tipo_contrato = item.get("tipoContrato") or {}
                        modality = clean_text(tipo_contrato.get("nome") if isinstance(tipo_contrato, dict) else tipo_contrato)
                        proc_num = clean_text(item.get("processo"))

                        detail_url = (
                            f"https://pncp.gov.br/app/contratos/{control}"
                            if control else "https://pncp.gov.br/"
                        )

                        rec_key = contract_key({
                            "year": rec_year,
                            "number": num_contract,
                            "cnpj": cnpj,
                            "supplier": supplier_name,
                            "object_text": obj_text,
                        })

                        records.append({
                            "record_key": rec_key,
                            "year": rec_year,
                            "number": num_contract,
                            "supplier": supplier_name,
                            "cnpj": cnpj,
                            "modality": modality,
                            "process_number": proc_num,
                            "object_text": obj_text,
                            "date_text": dt_sign or published,
                            "term_text": dt_term,
                            "status": status,
                            "amount": amount,
                            "additives_summary": "",
                            "payments_summary": "",
                            "source": f"PNCP ({org['name']})",
                            "url": detail_url,
                            "extra": json.dumps(item, ensure_ascii=False)[:2500],
                        })

                    if not items or page_number >= total_pages:
                        break

                    page_number += 1

                except requests.RequestException as exc:
                    errors.append(f"PNCP {year}: {exc}")
                    break
                except Exception as exc:
                    errors.append(f"PNCP {year}: {exc}")
                    break

    state = "dados coletados" if records else ("consulta concluída sem registros" if not errors else "fonte indisponível")
    details = f"{len(records)} registros capturados do PNCP."
    if errors:
        details += f" Alertas/Erros: {' | '.join(dict.fromkeys(errors))}"

    return records, {
        "source_name": source_name,
        "records_count": len(records),
        "state": state,
        "details": details,
    }


# ============================================================
# COLETOR 3: DIÁRIO OFICIAL DOS MUNICÍPIOS MINEIROS (AMM-MG)
# ============================================================

def collect_amm_gazettes(selected_year, update_status, is_cancelled=None):
    records = []
    source_name = "Diário Oficial dos Municípios Mineiros (AMM-MG - Pirapora)"

    if is_cancelled and is_cancelled():
        return [], {"source_name": source_name, "records_count": 0, "state": "consulta cancelada", "details": "Cancelado pelo usuário."}

    if selected_year == ALL_YEARS:
        start_date = f"{max(PNCP_FIRST_YEAR, CURRENT_YEAR - 2)}-01-01"
        end_date = date.today().strftime("%Y-%m-%d")
    else:
        y = int(selected_year)
        start_date = f"{y}-01-01"
        end_date = min(date(y, 12, 31), date.today()).strftime("%Y-%m-%d")

    terms_to_search = ["dispensa", "inexigibilidade", "aditivo contrato", "homologação", "Câmara Municipal", "Câmara de Pirapora"]
    errors = []

    for term in terms_to_search:
        if is_cancelled and is_cancelled():
            break

        update_status(f"Diário Oficial AMM-MG: buscando “{term}”...")
        params = {
            "busca_avancada[entidade]": AMM_ENTIDADE_PREFEITURA,
            "busca_avancada[texto]": term,
            "busca_avancada[dataInicio]": start_date,
            "busca_avancada[dataFim]": end_date,
            "busca_avancada[pagina]": "1",
        }

        try:
            time.sleep(REQUEST_PAUSE_SECONDS)
            resp = SESSION.get(URL_AMM_PESQUISA, params=params, timeout=25)
            if resp.status_code != 200:
                errors.append(f"AMM retornou HTTP {resp.status_code} para '{term}'.")
                continue

            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.find_all("li", class_="materia-card")

            for card in cards:
                title_elem = card.find("h2", class_="materia-card__titulo")
                link_elem = title_elem.find("a", href=True) if title_elem else None
                title = clean_text(link_elem.get_text() if link_elem else (title_elem.get_text() if title_elem else ""))
                url = urljoin(URL_AMM_BASE, link_elem["href"]) if link_elem else URL_AMM_PESQUISA

                organ_elem = card.find("span", class_="materia-card__orgao")
                organ = clean_text(organ_elem.get_text()) if organ_elem else "Prefeitura de Pirapora"

                excerpt_elem = card.find("p", class_="materia-card__trecho")
                excerpt = clean_text(excerpt_elem.get_text()) if excerpt_elem else ""

                date_val = ""
                edition_val = ""
                code_val = ""

                dl_elem = card.find("dl", class_="materia-card__dados")
                if dl_elem:
                    dts = dl_elem.find_all("dt")
                    dds = dl_elem.find_all("dd")
                    for dt, dd in zip(dts, dds):
                        label = normalize(dt.get_text())
                        val = clean_text(dd.get_text())
                        if "circulacao" in label or "data" in label:
                            date_val = val
                        elif "edicao" in label:
                            edition_val = val
                        elif "codigo" in label:
                            code_val = val

                records.append({
                    "published": date_val,
                    "title": title or "Publicação Oficial",
                    "organ": organ,
                    "excerpt": excerpt,
                    "source": source_name,
                    "url": url,
                    "term": term,
                    "code": code_val,
                    "edition": edition_val,
                })

        except requests.RequestException as exc:
            errors.append(f"AMM-MG '{term}': {exc}")
        except Exception as exc:
            errors.append(f"AMM-MG '{term}': falha ao processar ({exc})")

    # Deduplicar por URL e código
    unique = {}
    for r in records:
        key = (r.get("url"), r.get("code"), r.get("term"))
        unique[key] = r
    deduped = list(unique.values())

    state = "dados coletados" if deduped else ("consulta concluída sem registros" if not errors else "fonte indisponível")
    details = f"{len(deduped)} matérias do Diário Oficial coletadas."
    if errors:
        details += f" Ocorrências: {' | '.join(dict.fromkeys(errors))}"

    return deduped, {
        "source_name": source_name,
        "records_count": len(deduped),
        "state": state,
        "details": details,
    }


# ============================================================
# COLETOR ESPECIAL: FUNDAÇÃO HOSPITALAR DR. MOISÉS MAGALHÃES FREIRE
# ============================================================

def collect_fundacao_moises_agreements(selected_year, update_status, is_cancelled=None):
    """
    Coleta todos os convênios, aditivos, contratos e termos de parceria
    da Fundação Hospitalar Dr. Moisés Magalhães Freire (CNPJ 09.152.345/0001-35)
    firmados com a Prefeitura de Pirapora e municípios da microrregião (AMM-MG).
    """
    source_name = "Convênios e Contratos da Fundação Dr. Moisés Magalhães (Pirapora e Região)"
    records = []
    gazettes = []

    if is_cancelled and is_cancelled():
        return [], [], {"source_name": source_name, "records_count": 0, "state": "consulta cancelada", "details": "Cancelado pelo usuário."}

    update_status("Fundação Dr. Moisés Magalhães: mapeando convênios, repasses e aditivos na região...")

    if selected_year == ALL_YEARS:
        start_date = f"{max(PNCP_FIRST_YEAR, CURRENT_YEAR - 2)}-01-01"
        end_date = date.today().strftime("%Y-%m-%d")
    else:
        y = int(selected_year)
        start_date = f"{y}-01-01"
        end_date = min(date(y, 12, 31), date.today()).strftime("%Y-%m-%d")

    queries = [FUNDACAO_MOISES_CNPJ_FORMATTED, "Moisés Magalhães Freire"]
    errors = []

    for q in queries:
        if is_cancelled and is_cancelled():
            break

        for page in (1, 2, 3):
            if is_cancelled and is_cancelled():
                break

            params = {
                "busca_avancada[entidade]": AMM_ENTIDADE_PREFEITURA,
                "busca_avancada[texto]": q,
                "busca_avancada[dataInicio]": start_date,
                "busca_avancada[dataFim]": end_date,
                "busca_avancada[pagina]": str(page),
            }

            try:
                time.sleep(REQUEST_PAUSE_SECONDS)
                resp = SESSION.get(URL_AMM_PESQUISA, params=params, timeout=25)
                if resp.status_code != 200:
                    break

                soup = BeautifulSoup(resp.text, "html.parser")
                cards = soup.find_all("li", class_="materia-card")
                if not cards:
                    break

                for card in cards:
                    t_elem = card.find("h2", class_="materia-card__titulo")
                    link_elem = t_elem.find("a", href=True) if t_elem else None
                    title = clean_text(link_elem.get_text() if link_elem else (t_elem.get_text() if t_elem else ""))
                    url = urljoin(URL_AMM_BASE, link_elem["href"]) if link_elem else URL_AMM_PESQUISA

                    organ_elem = card.find("span", class_="materia-card__orgao") or card.find("p", class_="materia-card__origem")
                    organ = clean_text(organ_elem.get_text()) if organ_elem else "Prefeitura de Pirapora"

                    excerpt_elem = card.find("p", class_="materia-card__trecho")
                    excerpt = clean_text(excerpt_elem.get_text()) if excerpt_elem else ""

                    date_val = ""
                    edition_val = ""
                    code_val = ""
                    dl_elem = card.find("dl", class_="materia-card__dados")
                    if dl_elem:
                        dts = dl_elem.find_all("dt")
                        dds = dl_elem.find_all("dd")
                        for dt, dd in zip(dts, dds):
                            lbl = normalize(dt.get_text())
                            val = clean_text(dd.get_text())
                            if "circulacao" in lbl or "data" in lbl:
                                date_val = val
                            elif "edicao" in lbl:
                                edition_val = val
                            elif "codigo" in lbl:
                                code_val = val

                    norm_org = normalize(organ)
                    norm_combined = normalize(f"{title} {excerpt}")

                    # Descarte absoluto de municípios fora de Pirapora (como Patrocínio, Divinópolis, Lagoa Santa, etc.)
                    foreign_cities = ["patrocinio", "divinopolis", "lagoa santa", "pouso alegre", "belo horizonte", "ponte nova", "tres marias", "ribeirao das neves", "muriae", "campanha", "itanhandu"]
                    if any(bad in norm_org for bad in foreign_cities) or any(bad in norm_combined for bad in ["prefeitura municipal de patrocinio", "prefeitura de divinopolis"]):
                        continue

                    # Pertinência restrita e comprovada a Pirapora e à Fundação Hospitalar
                    is_pira = ("pirapora" in norm_org or "pirapora" in norm_combined)
                    has_institution = (
                        "09.152.345" in norm_combined or
                        "09152345" in norm_combined or
                        "moises magalhaes freire" in norm_combined or
                        ("fundacao" in norm_combined and "moises" in norm_combined) or
                        ("hospital" in norm_combined and "moises" in norm_combined)
                    )

                    if is_pira and has_institution:
                        c_year = year_from_text(date_val) or year_from_text(title) or str(selected_year)
                        num_match = re.search(r"(?:conv[êe]nio|contrato|aditivo|dispensa|comodato)[^\.\,\;]{0,35}\d+[\/\-]\d+", title + " " + excerpt, re.I)
                        c_num = num_match.group(0).strip() if num_match else title[:40]

                        is_adit = "aditivo" in normalize(title) or "aditamento" in normalize(title)
                        mod = "Termo Aditivo de Convênio SUS" if is_adit else "Convênio / Parceria SUS (Saúde)"
                        if "dispensa" in normalize(title):
                            mod = "Dispensa de Licitação (Saúde)"

                        rec_key = contract_key({
                            "year": c_year,
                            "number": c_num,
                            "cnpj": FUNDACAO_MOISES_CNPJ,
                            "supplier": FUNDACAO_MOISES_NAME,
                            "object_text": excerpt[:80],
                        })

                        records.append({
                            "record_key": rec_key,
                            "year": c_year,
                            "number": c_num,
                            "supplier": FUNDACAO_MOISES_NAME,
                            "cnpj": FUNDACAO_MOISES_CNPJ,
                            "modality": mod,
                            "process_number": f"AMM Edição {edition_val} - Cód {code_val}",
                            "object_text": f"[{organ}] {title}. {excerpt}",
                            "date_text": date_val,
                            "term_text": "Vigência conforme termo oficial",
                            "status": "Vigente / Publicado",
                            "amount": None,
                            "additives_summary": title if is_adit else "",
                            "payments_summary": "Repasse / Custeio de saúde e atenção hospitalar SUS",
                            "source": f"Diário Oficial AMM-MG ({organ})",
                            "url": url,
                            "extra": f"Publicação AMM-MG: {code_val}",
                        })

                        gazettes.append({
                            "published": date_val,
                            "title": title or "Publicação Oficial",
                            "organ": organ,
                            "excerpt": excerpt,
                            "source": f"Diário Oficial AMM-MG ({organ})",
                            "url": url,
                            "term": "Fundação Dr. Moisés Magalhães",
                            "code": code_val,
                            "edition": edition_val,
                        })

            except requests.RequestException as exc:
                errors.append(f"AMM-MG: {exc}")
                break
            except Exception as exc:
                errors.append(str(exc))
                break

    uniq_c = {}
    for r in records:
        uniq_c[r["record_key"]] = r
    dedup_c = list(uniq_c.values())

    uniq_g = {}
    for g in gazettes:
        k = (g.get("url"), g.get("code"))
        uniq_g[k] = g
    dedup_g = list(uniq_g.values())

    state = "dados coletados" if dedup_c else "consulta concluída sem registros"
    details = f"{len(dedup_c)} convênios e termos da Fundação Dr. Moisés Magalhães mapeados na região."
    if errors:
        details += f" Ocorrências: {' | '.join(dict.fromkeys(errors))}"

    return dedup_c, dedup_g, {
        "source_name": source_name,
        "records_count": len(dedup_c),
        "state": state,
        "details": details,
    }


# ============================================================
# COLETOR 4: QUERIDO DIÁRIO (COMPLEMENTAR)
# ============================================================

def collect_querido_diario_gazettes(selected_year, update_status, is_cancelled=None):
    records = []
    source_name = "Querido Diário (API Nacional)"

    if is_cancelled and is_cancelled():
        return [], {"source_name": source_name, "records_count": 0, "state": "consulta cancelada", "details": "Cancelado pelo usuário."}

    update_status("Querido Diário: verificando disponibilidade do serviço...")
    terms = ["dispensa", "inexigibilidade"]
    
    if selected_year == ALL_YEARS:
        start_date = f"{max(PNCP_FIRST_YEAR, CURRENT_YEAR - 2)}-01-01"
        end_date = date.today().strftime("%Y-%m-%d")
    else:
        y = int(selected_year)
        start_date = f"{y}-01-01"
        end_date = min(date(y, 12, 31), date.today()).strftime("%Y-%m-%d")

    errors = []

    for term in terms[:2]:
        if is_cancelled and is_cancelled():
            break

        params = {
            "territory_ids": CITY_IBGE,
            "querystring": term,
            "size": 20,
            "date_start": start_date,
            "date_end": end_date,
        }

        try:
            resp = SESSION.get(URL_QUERIDO_DIARIO, params=params, timeout=15)
            if resp.status_code == 200:
                payload = resp.json()
                for item in payload.get("gazettes") or []:
                    excerpts = item.get("excerpts") or []
                    excerpt_text = (
                        " | ".join(clean_text(v) for v in excerpts)
                        if isinstance(excerpts, list)
                        else clean_text(excerpts)
                    )
                    records.append({
                        "published": clean_text(item.get("date") or item.get("published_at")),
                        "title": clean_text(item.get("territory_name") or item.get("edition") or "Diário de Pirapora"),
                        "organ": "Pirapora/MG",
                        "excerpt": excerpt_text[:4000],
                        "source": source_name,
                        "url": clean_text(item.get("url") or item.get("file_url") or item.get("source_url") or "https://queridodiario.ok.org.br/"),
                        "term": term,
                        "code": "",
                        "edition": clean_text(item.get("edition")),
                    })
            else:
                errors.append(f"HTTP {resp.status_code}")
                break
        except requests.RequestException as exc:
            errors.append(f"Falha de conexão / TLS: {exc}")
            break
        except Exception as exc:
            errors.append(str(exc))
            break

    state = "dados coletados" if records else "fonte indisponível"
    details = (
        f"{len(records)} publicações encontradas."
        if records
        else f"Serviço temporariamente indisponível ({' | '.join(dict.fromkeys(errors))}). Os dados das demais fontes foram mantidos."
    )

    return records, {
        "source_name": source_name,
        "records_count": len(records),
        "state": state,
        "details": details,
    }


# ============================================================
# CRUZAMENTOS E GERAÇÃO DE ALERTAS EXPLICÁVEIS
# ============================================================



def summarize_contract_object(text):
    """
    Resume o objeto da contratação de forma compreensível e direta para o cidadão,
    eliminando jargões burocráticos, frases em caixa alta e fórmulas padrão repetitivas.
    O texto oficial completo permanece 100% preservado nos detalhes (ao dar duplo clique).
    """
    if not text:
        return "Objeto não informado"

    clean = re.sub(r"\s+", " ", str(text)).strip()

    # 1. Shows, Bandas, Artistas e Apresentações Musicais
    show_match = re.search(r"CONTRATA[ÇC][ÃA]O\s+(?:DA|DO|DE)?\s*(BANDA|CANTOR|CANTORA|GRUPO|ARTISTA)?\s*([^,]+?)(?:\s+(?:PARA|COM VISTAS|VISANDO)\s+(?:APRESENTA[ÇC][ÃA]O|REALIZA[ÇC][ÃA]O|SHOW).*)?$", clean, re.IGNORECASE)
    if show_match and any(w in clean.upper() for w in ["BANDA", "CANTOR", "CANTORA", "SHOW", "MUSICAL"]):
        tipo = show_match.group(1) or "Artista"
        nome = show_match.group(2).strip()
        nome = re.sub(r"(?i)\s*(?:lxpara|para|com|visando|atender|apresentação|musical|show).*$", "", nome).strip()
        if "NETO" in clean.upper():
            nome = "Neto LX"
        if nome:
            return f"Show / Apresentação: {tipo.title()} {nome}".strip()

    # 2. Locação de Imóvel
    if re.search(r"(?i)LOCA[ÇC][ÃA]O\s+DE\s+.*IM[ÓO]VEL", clean):
        sec_match = re.search(r"(?i)(SECRETARIA\s+[A-Z\s]+|SA[ÚU]DE|EDUCA[ÇC][ÃA]O|ASSIST[ÊE]NCIA\s+SOCIAL|ADMINISTRA[ÇC][ÃA]O)", clean)
        sec = f" ({sec_match.group(1).title()})" if sec_match else ""
        return f"Locação de Imóvel{sec}"

    res = clean

    # 3. Adesões a Atas de Registro de Preços
    res = re.sub(r"(?i)^ADES[ÃA]O\s+[ÀAÁ]\s+ATA\s+DE\s+REGISTRO\s+DE\s+PRE[ÇC]OS?\s*(?:N[°º]?[^\s,]+)?\s*(?:VINCULADA\s+(?:AO|À))?\s*(?:FORNECIMENTO\s+DE|AQUISI[ÇC][ÃA]O\s+DE)?\s*", "", res).strip()

    # 4. Remover prefixos burocráticos padronizados
    prefixes = [
        r"(?i)^REGISTRO\s+DE\s+PRE[ÇC]OS?\s+PARA\s+(?:FUTURA\s+E\s+EVENTUAL|EVENTUAL\s+E\s+FUTURA|EVENTUAL|FUTURA)?\s*(?:AQUISI[ÇC][ÃA]O|CONTRATA[ÇC][ÃA]O|LOCA[ÇC][ÃA]O|PRESTA[ÇC][ÃA]O\s+DE\s+SERVI[ÇC]OS?|FORNECIMENTO)?\s*(?:DE)?\s*",
        r"(?i)^CONTRATO\s+ADMINISTRATIVO\s+(?:PARA\s+)?(?:AQUISI[ÇC][ÃA]O\s+DE|CONTRATA[ÇC][ÃA]O\s+DE|FORNECIMENTO\s+DE)?\s*",
        r"(?i)^CONTRATA[ÇC][ÃA]O\s+(?:EMERGENCIAL\s+)?(?:DE\s+EMPRESA\s+)?(?:ESPECIALIZADA\s+)?(?:E\s+LICENCIADA\s+)?(?:DE\s+ENGENHARIA\s+)?(?:NA\s+|PARA\s+)?(?:A\s+)?(?:EXECU[ÇC][ÃA]O\s+DE\s+|PRESTA[ÇC][ÃA]O\s+DE\s+SERVI[ÇC]OS?\s+(?:CONTINUADOS\s+)?(?:DE\s+)?|FORNECIMENTO\s+DE\s+)?(?:OBRAS\s+E\s+SERVI[ÇC]OS\s+DE\s+ENGENHARIA\s+(?:PARA\s+)?)?",
        r"(?i)^EXECU[ÇC][ÃA]O\s+DE\s+OBRAS\s+E\s+SERVI[ÇC]OS\s+DE\s+ENGENHARIA\s+(?:PARA\s+)?",
        r"(?i)^PRESTA[ÇC][ÃA]O\s+DE\s+SERVI[ÇC]OS?\s+(?:CONTINUADOS\s+)?(?:DE\s+)?",
        r"(?i)^FORNECIMENTO\s+(?:PARCELADO\s+)?(?:E\s+INSTALA[ÇC][ÃA]O\s+)?(?:DE\s+)?",
        r"(?i)^AQUISI[ÇC][ÃA]O\s+(?:PARCELADA\s+)?(?:DE\s+)?",
        r"(?i)^LOCA[ÇC][ÃA]O\s+DE\s+(?:0?[1-9]\s+)?(?:\([^\)]+\)\s+)?(?:UM|DOIS|TR[ÊE]S|[0-9]+)?\s*(?:VE[ÍI]CULOS?|ESTRUTURA)?\s*(?:PARA\s+)?",
    ]
    for pat in prefixes:
        res = re.sub(pat, "", res).strip()

    # 5. Remover sufixos de destinação e justificativa institucional
    suffixes = [
        r"(?i)[,;]?\s*(?:DESTINADOS?A?|DESTINADA)\s*(?:A\s+)?ATENDER\s+.*$",
        r"(?i)[,;]?\s*PARA\s+ATENDER\s+(?:[ÀAÁ]S?|AOS?)\s+.*$",
        r"(?i)[,;]?\s*EM\s+ATENDIMENTO\s+(?:[ÀAÁ]S?|AOS?)\s+.*$",
        r"(?i)[,;]?\s*VISANDO\s+ATENDER\s+.*$",
        r"(?i)[,;]?\s*CONFORME\s+(?:ESPECIFICA[ÇC][ÕO]ES|TERMO\s+DE\s+REFER[ÊE]NCIA|EDITAL|ANEXO).*$",
        r"(?i)[,;]?\s*ATRAV[ÉE]S\s+D[OA]\s+SECRETARIA.*$",
    ]
    for pat in suffixes:
        res = re.sub(pat, "", res).strip()

    # Destaque de Agricultura Familiar
    agri_fam = bool(re.search(r"AGRICULTURA\s+FAMILIAR", clean, re.IGNORECASE))
    res = re.sub(r"(?i)[,;]?\s*ATRAV[ÉE]S\s+DA\s+AGRICULTURA\s+FAMILIAR.*$", "", res).strip()

    # Limpeza final de pontuações e conectivos soltos no final
    res = re.sub(r"^[\s,;:\-\.]+|[\s,;:\-\.]+$", "", res).strip()
    res = re.sub(r"(?i)\s+(?:para|com|de|em|visando|através|conforme|[a-z])$", "", res).strip()
    res = re.sub(r"^[\s,;:\-\.]+|[\s,;:\-\.]+$", "", res).strip()

    if len(res) < 5:
        res = clean[:70]

    # Formatar com capitalização legível (Title case com preposições minúsculas)
    res_words = res.split(" ")
    formatted_words = []
    lower_words = {"de", "da", "do", "das", "dos", "e", "em", "para", "com", "por", "a", "o", "as", "os", "na", "no", "nas", "nos"}
    for i, w in enumerate(res_words):
        w_lower = w.lower()
        if i > 0 and w_lower in lower_words:
            formatted_words.append(w_lower)
        else:
            formatted_words.append(w.capitalize())

    final_res = " ".join(formatted_words)
    if agri_fam and "Agricultura Familiar" not in final_res:
        final_res += " (Agricultura Familiar)"

    if len(final_res) > 80:
        final_res = final_res[:77].rsplit(" ", 1)[0] + "..."

    return final_res

def is_camara_contract(c):
    """Verifica se um contrato pertence à Câmara Municipal de Pirapora."""
    organ = str(c.get("organ", "")).lower()
    cnpj = re.sub(r"\D", "", str(c.get("cnpj", "")))
    source = str(c.get("source", "")).lower()
    supplier = str(c.get("supplier", "")).lower()
    obj = str(c.get("object_text", "")).lower()
    
    if "câmara" in organ or "camara" in organ:
        return True
    if cnpj == "25213679000128":
        return True
    if "câmara municipal" in source or "camara municipal" in source:
        return True
    if "câmara municipal" in obj or "camara municipal" in obj:
        return True
    return False

def is_camara_alert(a):
    """Verifica se um alerta de auditoria pertence à Câmara Municipal."""
    organ = str(a.get("organ", "")).lower()
    evidence = str(a.get("evidence", "")).lower()
    rule = str(a.get("rule", "")).lower()
    entity = str(a.get("entity", "")).lower()
    
    if "câmara" in organ or "camara" in organ:
        return True
    if "câmara" in evidence or "camara" in evidence:
        return True
    if "25.213.679" in evidence or "25213679000128" in evidence:
        return True
    return False

def is_camara_gazette(g):
    """Verifica se uma matéria de diário oficial pertence à Câmara Municipal."""
    organ = str(g.get("organ", "")).lower()
    title = str(g.get("title", "")).lower()
    excerpt = str(g.get("excerpt", "")).lower()
    return "câmara" in organ or "camara" in organ or "câmara municipal de pirapora" in excerpt

def deduplicate_contracts(records):
    unique = {}
    for item in records:
        key = contract_key(item)
        if key not in unique:
            unique[key] = item
        else:
            # Fundir dados preservando campos mais completos
            existing = unique[key]
            if not existing.get("cnpj") and item.get("cnpj"):
                existing["cnpj"] = item["cnpj"]
            if not existing.get("modality") and item.get("modality"):
                existing["modality"] = item["modality"]
            if not existing.get("additives_summary") and item.get("additives_summary"):
                existing["additives_summary"] = item["additives_summary"]
            if existing.get("amount") is None and item.get("amount") is not None:
                existing["amount"] = item["amount"]
    return list(unique.values())


def generate_explainable_alerts(contracts, gazettes):
    """
    Gera sinais objetivos, descritivos e explicáveis para orientar
    a conferência manual de documentos. Não gera acusações jurídicas.
    """
    alerts = []

    # 1. Agrupamento por Fornecedor
    by_supplier = defaultdict(list)
    for c in contracts:
        sup = clean_text(c.get("supplier")) or "Fornecedor não informado"
        by_supplier[sup].append(c)

    total_known_value = sum(
        c.get("amount") or 0
        for c in contracts
        if c.get("amount") is not None
    )

    # 2. Análise de Fornecedores Recorrentes e Concentração na Amostra
    for supplier, items in by_supplier.items():
        if supplier == "Fornecedor não informado":
            continue

        sup_value = sum(c.get("amount") or 0 for c in items if c.get("amount") is not None)
        share = (sup_value / total_known_value) if total_known_value > 0 else 0

        # Regra A: Fornecedor recorrente (3 ou mais contratos no conjunto)
        if len(items) >= 3:
            evidence_lines = [
                f"Contrato {c.get('number', 'S/N')} ({c.get('year', '')}) | "
                f"Modalidade: {c.get('modality') or 'Não informada'} | "
                f"Valor: {format_amount(c.get('amount'))} | "
                f"Objeto: {c.get('object_text', '')[:100]} | "
                f"Link: {c.get('url', '')}"
                for c in items[:8]
            ]
            alerts.append({
                "level": "Revisar",
                "alert_type": "Fornecedor recorrente",
                "entity": supplier,
                "rule": "Fornecedor registrado em 3 ou mais contratações na amostra consultada.",
                "reason": (
                    f"A empresa ou pessoa física aparece em {len(items)} contratos no período analisado. "
                    "Recomenda-se conferir a competitividade das licitações, prazos e justificativas de escolha."
                ),
                "evidence": "\n".join(evidence_lines),
                "limitations": "Sinal descritivo restrito à amostra coletada. Não implica irregularidade.",
                "url": items[0].get("url", ""),
            })

        # Regra B: Concentração de valor na amostra (>= 25% do valor total apurado)
        if len(items) >= 2 and share >= 0.25 and total_known_value > 0:
            evidence_lines = [
                f"Valor total do fornecedor na amostra: {format_amount(sup_value)}",
                f"Total financeiro conhecido da amostra: {format_amount(total_known_value)}",
                f"Participação percentual: {share:.1%}",
                f"Contratos: {', '.join(str(c.get('number')) for c in items[:6])}",
            ]
            alerts.append({
                "level": "Revisar",
                "alert_type": "Concentração financeira na amostra",
                "entity": supplier,
                "rule": "Fornecedor responde por 25% ou mais do montante financeiro da amostra consultada.",
                "reason": (
                    f"O fornecedor concentra {share:.1%} do valor total registrado nos contratos coletados. "
                    "Verificar se a concentração decorre de contrato de grande porte, serviço contínuo ou licitação deserta."
                ),
                "evidence": "\n".join(evidence_lines),
                "limitations": (
                    "A porcentagem reflete estritamente o conjunto de contratos carregados nesta consulta, "
                    "e não a totalidade dos gastos do orçamento municipal."
                ),
                "url": items[0].get("url", ""),
            })

    # 3. Análise de Contratações Diretas (Dispensa / Inexigibilidade)
    for c in contracts:
        mod = normalize(c.get("modality", ""))
        obj = normalize(c.get("object_text", ""))
        
        is_direct = any(t in mod for t in ("dispensa", "inexigibilidade")) or any(t in obj for t in ("dispensa de licitacao", "inexigibilidade"))
        if is_direct:
            mod_title = "Inexigibilidade" if "inexigibilidade" in mod or "inexigibilidade" in obj else "Dispensa"
            alerts.append({
                "level": "Conferência",
                "alert_type": f"Contratação direta ({mod_title})",
                "entity": c.get("supplier") or "Fornecedor não identificado",
                "rule": f"Contrato firmado sob a modalidade {mod_title} de licitação.",
                "reason": (
                    f"Contrato firmado diretamente sem disputa convencional sob modalidade {mod_title}. "
                    "A legislação exige processo formal com justificativa de preço, razão da escolha do fornecedor e enquadramento legal."
                ),
                "evidence": (
                    f"Contrato: {c.get('number', '')} ({c.get('year', '')})\n"
                    f"Fornecedor: {c.get('supplier', '')} (CNPJ: {format_cnpj(c.get('cnpj'))})\n"
                    f"Valor: {format_amount(c.get('amount'))}\n"
                    f"Objeto: {c.get('object_text', '')}\n"
                    f"Processo: {c.get('process_number', 'Não informado')}"
                ),
                "limitations": "Contratações diretas são expressamente legais nas hipóteses dos arts. 74 e 75 da Lei 14.133/21. O sinal orienta conferir a documentação comprobatória.",
                "url": c.get("url", ""),
            })

    # 4. Análise de Termos Aditivos e Acréscimos
    for c in contracts:
        adit = clean_text(c.get("additives_summary", ""))
        if adit:
            alerts.append({
                "level": "Revisar",
                "alert_type": "Aditivo contratual registrado",
                "entity": c.get("supplier") or "Contrato",
                "rule": "Identificada a existência de termos aditivos ou alterações contratuais.",
                "reason": (
                    "O contrato possui termos aditivos registrados (prorrogação, acréscimo de valor ou modificação de quantitativos). "
                    "Conferir se o aditamento observou os limites percentuais legais (art. 125 da Lei 14.133/21)."
                ),
                "evidence": (
                    f"Contrato: {c.get('number', '')} ({c.get('year', '')})\n"
                    f"Fornecedor: {c.get('supplier', '')}\n"
                    f"Valor base: {format_amount(c.get('amount'))}\n"
                    f"Aditivos relatados: {adit}"
                ),
                "limitations": "Aditivos contratuais são regulares quando devidamente motivados. Verificar o teor do ato e publicação.",
                "url": c.get("url", ""),
            })

    # 5. Análise de Menções Críticas em Diários Oficiais
    for g in gazettes:
        norm_exc = normalize(g.get("excerpt", ""))
        norm_tit = normalize(g.get("title", ""))
        hits = [term for term in REVIEW_TERMS if term in norm_exc or term in norm_tit]

        if hits:
            alerts.append({
                "level": "Menção para conferir",
                "alert_type": "Termo em diário oficial",
                "entity": ", ".join(dict.fromkeys(hits)),
                "rule": f"Publicação no Diário Oficial contendo termo(s) relevante(s): {', '.join(hits)}.",
                "reason": (
                    "O extrato oficial faz menção a atos sensíveis de contratação, dispensa, termo aditivo ou procedimento licitatório. "
                    "Consulte o documento original para contextualizar."
                ),
                "evidence": (
                    f"Data: {g.get('published', '')}\n"
                    f"Título: {g.get('title', '')}\n"
                    f"Órgão: {g.get('organ', '')}\n"
                    f"Edição/Código: {g.get('edition', '')} {g.get('code', '')}\n"
                    f"Excerto: {g.get('excerpt', '')[:600]}"
                ),
                "limitations": "Menções em diário oficial decorrem do princípio constitucional da publicidade. Necessário ler a publicação integral.",
                "url": g.get("url", ""),
            })

    # 6. Cruzamento Nominal Documentado em Sócios (apenas se houver CNPJ e fonte documentada)
    checked_cnpjs = set()
    for c in contracts:
        cnpj = re.sub(r"\D", "", c.get("cnpj", ""))
        if len(cnpj) != 14 or cnpj in checked_cnpjs:
            continue
        if len(checked_cnpjs) >= 10:
            break
        checked_cnpjs.add(cnpj)

        # Consulta segura e não bloqueante à API de sócios
        try:
            r_part = SESSION.get(f"{URL_QUERIDO_PARTNERS}/{cnpj}", timeout=8)
            if r_part.status_code == 200:
                p_data = r_part.json()
                partner_names = []
                def walk(v):
                    if isinstance(v, dict):
                        for k, val in v.items():
                            if isinstance(val, str) and any(x in normalize(k) for x in ("nome", "socio", "partner")):
                                cand = clean_text(val)
                                if len(cand.split()) >= 2 and not re.search(r"\d", cand):
                                    partner_names.append(normalize(cand))
                            else:
                                walk(val)
                    elif isinstance(v, list):
                        for el in v:
                            walk(el)
                walk(p_data)

                for official in COUNCILOR_NAMES:
                    if normalize(official) in partner_names:
                        alerts.append({
                            "level": "Conferência prioritária",
                            "alert_type": "Correspondência nominal em quadro societário",
                            "entity": c.get("supplier", ""),
                            "rule": f"Correspondência exata de nome ('{official}') no registro societário do CNPJ {format_cnpj(cnpj)}.",
                            "reason": (
                                f"A consulta cadastral retornou sócio/administrador com o mesmo nome completo de agente público local ('{official}'). "
                                "Obrigatoriedade de conferência cadastral na Junta Comercial/Receita Federal para apurar homonímia."
                            ),
                            "evidence": (
                                f"Fornecedor: {c.get('supplier', '')}\n"
                                f"CNPJ: {format_cnpj(cnpj)}\n"
                                f"Contrato: {c.get('number', '')} ({c.get('year', '')})\n"
                                f"Objeto: {c.get('object_text', '')}"
                            ),
                            "limitations": "Conferência manual obrigatória. Homônimos são frequentes no Brasil. Isso NÃO constitui acusação nem comprova parentesco ou vínculo ilícito.",
                            "url": c.get("url", ""),
                        })
        except Exception:
            pass

    # 7.1. Auditoria de Conformidade com o Padrão ATRICON / PNTP
    # Regra ATRICON 1: Omissão de CNPJ/CPF em contratações públicas (Critério Essencial de Transparência Ativa)
    for c in contracts:
        raw_cnpj = re.sub(r"\D", "", str(c.get("cnpj") or ""))
        if len(raw_cnpj) not in (11, 14):
            alerts.append({
                "level": "Conferência",
                "alert_type": "Critério ATRICON — CNPJ ausente na fonte",
                "entity": c.get("supplier") or "Fornecedor não identificado",
                "rule": "Critério essencial ATRICON e art. 8º da LAI: identificação inequívoca (CNPJ/CPF) do contratado.",
                "reason": (
                    "O contrato consta na fonte oficial sem o número de CNPJ ou CPF do fornecedor. "
                    "A ausência desse dado impede a checagem automática de quadro societário e verificação cruzada com a Receita Federal."
                ),
                "evidence": (
                    f"Contrato: {c.get('number', '')} ({c.get('year', '')})\n"
                    f"Fornecedor registrado: {c.get('supplier', '')}\n"
                    f"Modalidade: {c.get('modality') or 'Não informada'}\n"
                    f"Valor: {format_amount(c.get('amount'))}\n"
                    f"Fonte: {c.get('source', '')}"
                ),
                "limitations": "Omissão cadastral na fonte oficial de dados. Não implica irregularidade da empresa contratada.",
                "url": c.get("url", ""),
            })

    # Regra ATRICON 2: Contratações da Câmara Municipal de Pirapora
    camara_records = [c for c in contracts if c.get("cnpj") == CAMARA_PIRAPORA_CNPJ or "camara" in normalize(c.get("source", ""))]
    if camara_records:
        alerts.append({
            "level": "Informativo",
            "alert_type": "Poder Legislativo — Contratações da Câmara Municipal",
            "entity": CAMARA_PIRAPORA_NAME,
            "rule": "Monitoramento e publicidade das contratações do Poder Legislativo municipal.",
            "reason": (
                f"Identificados {len(camara_records)} contratos/atos atribuídos à Câmara Municipal de Pirapora. "
                "Conferir a publicação no portal do Legislativo e no Radar da Transparência da ATRICON."
            ),
            "evidence": f"Total de registros da Câmara: {len(camara_records)} | Exemplos: {', '.join(str(c.get('number', '')) for c in camara_records[:5])}",
            "limitations": "Registros oficiais do Poder Legislativo.",
            "url": URL_ATRICON_CAMARA,
        })

    # 7. Análise de Convênios e Repasses da Fundação Dr. Moisés Magalhães Freire
    moises_records = [
        c for c in contracts
        if (c.get("cnpj") == FUNDACAO_MOISES_CNPJ or "moises" in normalize(c.get("supplier", "")))
        and "patrocinio" not in normalize(str(c.get("source", "")))
        and "divinopolis" not in normalize(str(c.get("source", "")))
        and "1F056305" not in str(c.get("url", ""))
    ]
    if moises_records:
        aditivos_moises = [c for c in moises_records if "aditivo" in normalize(c.get("modality", "")) or c.get("additives_summary")]
        organs = list(dict.fromkeys(c.get("source", "") for c in moises_records))
        evidence_lines = [
            f"Total de convênios/atos mapeados: {len(moises_records)}",
            f"Aditivos de convênio identificados: {len(aditivos_moises)}",
            f"Origem dos atos: {', '.join(organs[:3])}",
            f"Relação de convênios: {', '.join(c.get('number', '') for c in moises_records[:6])}",
        ]
        
        # Priorizar URL oficial de Pirapora legítima
        pira_urls = [
            c.get("url") for c in moises_records
            if c.get("url") and "pirapora" in str(c.get("source", "")).lower() and "1F056305" not in c.get("url")
        ]
        chosen_url = pira_urls[0] if pira_urls else (moises_records[0].get("url", "") if "1F056305" not in moises_records[0].get("url", "") else "https://www.diariomunicipal.com.br/amm-mg/")

        cross_reason = (
            f"A Fundação gerencia o hospital de Pirapora com {len(moises_records)} convênios/aditivos identificados no município. "
            "Conferir a prestação de contas dos repasses do SUS, emendas parlamentares impositivas e metas de atendimento pactuadas."
        )
        cross_evidence = "\n".join(evidence_lines)
        try:
            import auditoria_valores
            cross = auditoria_valores.build_entity_cross_audit_evidence(
                entity_terms=["moises", "moisés", "fundacao dr. moises"],
                cnpj=FUNDACAO_MOISES_CNPJ,
                contracts_matched=moises_records,
                gazettes=gazettes,
                db_path=DATABASE_PATH,
            )
            cross_reason = f"{cross_reason}\n\n{cross['summary']}"
            cross_evidence = cross["evidence"]
        except Exception as exc:
            logger.warning(f"Falha ao cruzar dados da Fundação: {exc}")

        alerts.append({
            "level": "Conferência prioritária",
            "alert_type": "Convênios de Saúde — Fundação Dr. Moisés Magalhães",
            "entity": FUNDACAO_MOISES_NAME,
            "rule": "Instituição hospitalar com múltiplos convênios, aditivos e repasses municipais do SUS em Pirapora.",
            "reason": cross_reason,
            "evidence": cross_evidence,
            "limitations": "Fundação filantrópica hospitalar de Pirapora/MG que presta serviços ao SUS. Os repasses são regulares; orienta-se fiscalizar a prestação de contas nos links oficiais listados.",
            "url": chosen_url,
        })

    # 8. Conferência de Contratos Muito Acima dos Valores Médios e Limites Legais (Lei 14.133/2021)
    try:
        import auditoria_valores
        alerts.extend(auditoria_valores.analyze_contract_price_outliers(contracts))
    except Exception as exc:
        logger.warning(f"Falha ao executar análise de valores médios: {exc}")

    # 9. Comparativo de Shows Artísticos com Cidades Similares (IBGE + Diários Oficiais)
    try:
        import auditoria_shows
        _cache_shows = auditoria_shows.load_peer_shows_cache(str(DATABASE_PATH), CITY_IBGE)
        _target_pop = int(((_cache_shows.get("target") or {}).get("pop")) or 55606)
        if _target_pop <= 0:
            _target_pop = 55606
        alerts.extend(
            auditoria_shows.generate_show_peer_alerts(
                contracts,
                peer_shows=_cache_shows.get("records") or [],
                city_name=CITY_NAME,
                city_uf=CITY_UF,
                city_ibge=CITY_IBGE,
                target_pop=_target_pop,
            )
        )
    except Exception as exc:
        logger.warning(f"Falha ao executar análise comparativa de shows: {exc}")

    return alerts


# ============================================================
# ============================================================
# GUIA DIDÁTICO E EXPLICATIVO DE AUDITORIA CÍVICA
# ============================================================

def get_didactic_audit_guide(alert_type, entity, rule, reason, evidence):
    norm_type = normalize(alert_type)

    if "show" in norm_type or "cache" in norm_type or "cidades similares" in norm_type:
        conceito = (
            "COMPARATIVO DE SHOWS ARTÍSTICOS ENTRE CIDADES SIMILARES (LEI Nº 14.133/2021): "
            "A contratação direta de artistas por inexigibilidade (Art. 74, inciso II) dispensa disputa de lances, "
            "mas exige obrigatoriamente que o gestor comprove a razoabilidade do cachê mediante pesquisa de preços "
            "(Art. 23, § 4º) em apresentações equivalentes em municípios de porte demográfico semelhante."
        )
        por_que = (
            "POR QUE ESTE ALERTA FOI ACIONADO?\n"
            "O valor contratado ou o gasto por habitante destacou-se frente aos registros levantados em municípios do "
            "mesmo estado com população equivalente no Censo 2022 (IBGE), ou frente ao cachê do mesmo artista em outra cidade.\n\n"
            "COMO CONFERIR NA PRÁTICA:\n"
            "1. Verifique no processo de inexigibilidade se foram anexadas notas fiscais ou contratos anteriores do artista em cidades de porte parecido.\n"
            "2. Confira se o valor inclui apenas o cachê artístico ou também estrutura (palco, som, iluminação, hotel e transporte).\n"
            "3. Verifique a origem dos recursos (Tesouro Municipal, convênio estadual/federal ou Emenda Pix) e a publicação no Diário Oficial / PNCP."
        )
        return f"{conceito}\n\n{por_que}"

    if "acima da media" in norm_type or "acima do teto" in norm_type:
        conceito = (
            "CONFERÊNCIA DE PREÇO MÉDIO E TETOS DA LEI Nº 14.133/2021: O Art. 23 da Nova Lei de Licitações exige que o valor "
            "estimado da contratação seja compatível com os valores praticados pelo mercado, mediante pesquisa prévia em portais "
            "oficiais (PNCP, Painel de Preços, contratos similares e bancos de preços). Além disso, o Art. 75 (atualizado pelo "
            "Decreto nº 12.807/2025) fixa tetos anuais para dispensa por valor (R$ 130.984,20 para obras/engenharia e R$ 65.492,11 "
            "para demais compras e serviços)."
        )
        por_que = (
            "POR QUE ESTE ALERTA FOI ACIONADO?\n"
            "O valor global deste contrato destacou-se significativamente acima da média e da mediana dos contratos comparáveis "
            "registrados na base local, ou superou o teto padrão de dispensa por baixo valor.\n\n"
            "COMO CONFERIR NA PRÁTICA:\n"
            "1. Verifique a planilha de quantitativos e preços unitários no portal da transparência ou no PNCP.\n"
            "2. Confira se o contrato abrange vários meses, lotes aglutinados ou obra complexa (o que pode explicar um valor global maior).\n"
            "3. No caso de dispensa, confirme qual inciso do Art. 75 fundamentou a contratação direta e se há pesquisa de preços formal."
        )
        return f"{conceito}\n\n{por_que}"

    if "inexigibilidade" in norm_type:
        conceito = (
            "A INEXIGIBILIDADE DE LICITAÇÃO ocorre nos termos do art. 74 da Lei Federal 14.133/2021 (Nova Lei de Licitações) "
            "quando há inviabilidade jurídica de competição. As hipóteses legais estritas são: fornecedor ou representante comercial "
            "exclusivo comprovado; contratação de profissional do setor artístico consagrado pela crítica ou opinião pública; ou "
            "serviços técnicos especializados de natureza predominantemente intelectual por profissionais de notória especialização."
        )
        por_que = (
            "POR QUE ESTE ALERTA FOI ACIONADO?\n"
            "Porque nesta modalidade a Administração Pública contrata diretamente SEM disputa de preços ou lances entre concorrentes. "
            "Não havendo a concorrência aberta do mercado, o risco de sobrepreço, direcionamento ou escolha subjetiva de fornecedor "
            "aumenta consideravelmente. Por essa razão, os Tribunais de Contas e o Ministério Público exigem processo formal rigoroso "
            "com comprovação inequívoca de que o objeto é singular e que os preços cobrados são compatíveis com os de mercado."
        )
        checklist = (
            "CHECKLIST DO CIDADÃO (O QUE CONFERIR NO PROCESSO/PORTAL):\n"
            "1. Justificativa de Preço: O fornecedor juntou notas fiscais anteriores emitidas para outros órgãos públicos ou privados "
            "provando que o preço cobrado de Pirapora não é superior ao praticado no mercado?\n"
            "2. Exclusividade Real: Se a compra alegou fornecedor exclusivo, há certidão válida da Junta Comercial ou sindicato? "
            "(Atenção: exclusividade de marca não justifica inexigibilidade se existirem produtos equivalentes concorrentes).\n"
            "3. Notória Especialização: No caso de consultoria, assessoria ou advocacia, o profissional possui histórico comprovado de "
            "reconhecimento que torne seu serviço singular e insubstituível perante os demais profissionais da área?\n"
            "4. Publicação Tempestiva: O ato de ratificação da inexigibilidade foi publicado no Diário Oficial e no PNCP em até 10 dias?"
        )
    elif "dispensa" in norm_type:
        conceito = (
            "A DISPENSA DE LICITAÇÃO ocorre quando a licitação seria teoricamente viável, mas a legislação (art. 75 da Lei 14.133/2021) "
            "autoriza a compra direta por motivos de conveniência administrativa: baixo valor financeiro (incisos I e II), situação de "
            "emergência ou calamidade pública (inciso VIII), ou após licitação anterior que restou deserta/fracassada."
        )
        por_que = (
            "POR QUE ESTE ALERTA FOI ACIONADO?\n"
            "Porque compras por dispensa não passam pelo crivo do pregão eletrônico. O principal risco fiscal é o FRACIONAMENTO INDEVIDO "
            "DE DESPESA — prática em que a gestão divide compras do mesmo gênero ao longo do ano em vários contratos pequenos para burlar "
            "o teto legal da dispensa e evitar abrir licitação pública."
        )
        checklist = (
            "CHECKLIST DO CIDADÃO (O QUE CONFERIR NO PROCESSO/PORTAL):\n"
            "1. Limite Anual do Objeto: A soma de todas as dispensas da mesma natureza durante o ano ultrapassa o limite legal "
            "(R$ 59.906,02 para compras/serviços comuns ou R$ 119.812,06 para obras e engenharia)?\n"
            "2. Pesquisa Ampla de Preços: Foram juntados no mínimo 3 orçamentos válidos ou pesquisa no Banco de Preços em Saúde / Painel de Preços?\n"
            "3. Emergência Real: Se a dispensa for emergencial, a prefeitura comprovou que a demora de uma licitação causaria prejuízo irreparável "
            "e o contrato se limitou estritamente aos bens necessários para afastar o perigo?"
        )
    elif "aditivo" in norm_type:
        conceito = (
            "O TERMO ADITIVO é o instrumento formal utilizado para alterar cláusulas de um contrato administrativo já firmado (arts. 124 a 136 "
            "da Lei 14.133/2021), servindo para prorrogar prazos, reajustar valores ou modificar quantitativos de itens fornecidos."
        )
        por_que = (
            "POR QUE ESTE ALERTA FOI ACIONADO?\n"
            "Aditivos sucessivos de valor podem descaracterizar a proposta vencedora original da licitação (prática conhecida como 'jogo de planilha'). "
            "A legislação estabelece limite estrito de até 25% de acréscimo sobre o valor inicial atualizado do contrato (ou 50% para reformas de edifícios)."
        )
        checklist = (
            "CHECKLIST DO CIDADÃO (O QUE CONFERIR NO PROCESSO/PORTAL):\n"
            "1. Limite Percentual: A soma de todos os aditivos financeiros concedidos ao contrato ultrapassa o teto legal de 25%?\n"
            "2. Justificativa Técnica: Há parecer técnico fundamentando por que o projeto original não previu a necessidade daquele acréscimo?\n"
            "3. Tempestividade do Prazo: O aditivo de vigência foi assinado ANTES do término do contrato? (Contrato vencido é juridicamente extinto "
            "e não pode ser revalidado por aditivo posterior)."
        )
    elif "recorrente" in norm_type:
        conceito = (
            "FORNECEDOR RECORRENTE indica que a mesma empresa ou pessoa física venceu ou recebeu 3 ou mais contratações dentro do período analisado."
        )
        por_que = (
            "POR QUE ESTE ALERTA FOI ACIONADO?\n"
            "A repetição sistemática do mesmo fornecedor pode decorrer de eficiência e preços baixos da empresa, mas também pode indicar "
            "falta de competitividade nas licitações locais, editais com exigências restritivas que afastam concorrentes de fora, ou rodízio "
            "de compras diretas sempre entre o mesmo grupo de empresas."
        )
        checklist = (
            "CHECKLIST DO CIDADÃO (O QUE CONFERIR NO PROCESSO/PORTAL):\n"
            "1. Concorrentes nas Licitações: Houve disputa real de lances com outras empresas ou o fornecedor participou sozinho?\n"
            "2. Exigências do Edital: Os requisitos de qualificação técnica ou prazos de entrega do edital eram razoáveis ou excessivos?\n"
            "3. Capacidade de Execução: A empresa tem capacidade instalada e funcionários suficientes para prestar todos esses serviços ao mesmo tempo?"
        )
    elif "concentra" in norm_type:
        conceito = (
            "CONCENTRAÇÃO FINANCEIRA indica que um único fornecedor abocanhou 25% ou mais de todo o montante de recursos apurado na amostra."
        )
        por_que = (
            "POR QUE ESTE ALERTA FOI ACIONADO?\n"
            "A dependência excessiva do município em relação a poucas empresas eleva o risco fiscal e operacional da prefeitura. Se a empresa "
            "parar, serviços públicos essenciais podem entrar em colapso."
        )
        checklist = (
            "CHECKLIST DO CIDADÃO (O QUE CONFERIR NO PROCESSO/PORTAL):\n"
            "1. Natureza do Serviço: Trata-se de serviço contínuo de grande porte (coleta de lixo, transporte escolar, merenda, saúde)?\n"
            "2. Medições e Fiscalização: As notas fiscais e relatórios de medição comprovam que os serviços milionários foram realmente prestados?"
        )
    elif "atricon" in norm_type or "cnpj" in norm_type:
        conceito = (
            "CRITÉRIO ESSENCIAL DA ATRICON / PNTP E ART. 8º DA LEI DE ACESSO À INFORMAÇÃO (LAI): Obrigatoriedade de identificação inequívoca "
            "com número de CNPJ ou CPF de todas as pessoas físicas ou jurídicas contratadas pelo Poder Público."
        )
        por_que = (
            "POR QUE ESTE ALERTA FOI ACIONADO?\n"
            "A publicação de um contrato omitindo o CNPJ impede que a sociedade e os órgãos de controle verifiquem quem são os sócios da empresa, "
            "se há parentesco com agentes públicos locais, se a empresa possui certidões negativas de débito válidas ou se está impedida de licitar."
        )
        checklist = (
            "CHECKLIST DO CIDADÃO (O QUE CONFERIR NO PROCESSO/PORTAL):\n"
            "1. Identificação do Fornecedor: Consulte o empenho ou o processo físico para descobrir o CNPJ exato da empresa.\n"
            "2. Pedido e-SIC: Abra uma solicitação na Ouvidoria/e-SIC municipal cobrando a regularização do cadastro no portal de transparência."
        )
    elif "moises" in norm_type:
        conceito = (
            "CONVÊNIOS E REPASSES DA FUNDAÇÃO HOSPITALAR DR. MOISÉS MAGALHÃES FREIRE (CNPJ 09.152.345/0001-35): Gestão dos serviços de saúde "
            "hospitalar de urgência, emergência e leitos de Pirapora e municípios da microrregião."
        )
        por_que = (
            "POR QUE ESTE ALERTA FOI ACIONADO?\n"
            "A fundação é o principal hospital regional e recebe vultosos repasses públicos de custeio, subvenções e emendas parlamentares do SUS. "
            "A legislação exige prestação de contas pormenorizada das metas quantitativas e qualitativas acordadas no plano operativo."
        )
        checklist = (
            "CHECKLIST DO CIDADÃO (O QUE CONFERIR NO PROCESSO/PORTAL):\n"
            "1. Metas do Convênio: O hospital atingiu o número pactuado de cirurgias, internações e consultas especializadas?\n"
            "2. Conselho Municipal de Saúde: A prestação de contas foi submetida e aprovada pelo Conselho de Saúde de Pirapora?"
        )
    else:
        conceito = (
            "SINAL DE CONFERÊNCIA METODOLÓGICA: Registro selecionado pelo motor de regras por apresentar menções sensíveis "
            "ou características que requerem atenção da fiscalização cívica."
        )
        por_que = "O sinal identifica atos administrativos que merecem contextualização mediante leitura do texto original completo."
        checklist = "Verifique o extrato da publicação e o processo administrativo correspondente no portal oficial."

    return {
        "conceito": conceito,
        "por_que": por_que,
        "checklist": checklist,
    }



def format_diagnostic_report(title, error_msg, tb_text="", context_info=""):
    """Monta relatório estruturado de diagnóstico para cópia e grava em fiscal_povo_erros.log."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tb_clean = (tb_text or "").strip() or "Sem traceback disponível."
    recent_tail = list(_RECENT_LOGS)[-40:]
    logs_block = "\n".join(recent_tail) if recent_tail else "(Nenhum evento recente registrado nesta sessão.)"
    exec_mode = "Executável (.exe)" if getattr(sys, "frozen", False) else "Script Python"

    report = (
        "========================================================================\n"
        "S.D.P — SEGUINDO DINHEIRO PÚBLICO — RELATÓRIO DE ERRO PARA DIAGNÓSTICO\n"
        "========================================================================\n"
        f"Data/Hora       : {now_str}\n"
        f"Módulo / Título : {title}\n"
        f"Contexto        : {context_info or 'Não informado'}\n"
        f"Modo Execução   : {exec_mode}\n"
        f"Python          : {sys.version.split()[0]} ({sys.platform})\n"
        f"Pasta do App    : {app_folder()}\n"
        f"Banco SQLite    : {DATABASE_PATH}\n"
        f"Arquivo de Log  : {ERROR_LOG_PATH}\n\n"
        "RESUMO DO ERRO:\n"
        f"{error_msg}\n\n"
        "------------------------------------------------------------------------\n"
        "TRACEBACK COMPLETO (PILHA DE EXECUÇÃO):\n"
        "------------------------------------------------------------------------\n"
        f"{tb_clean}\n\n"
        "------------------------------------------------------------------------\n"
        "ÚLTIMOS LOGS DA SESSÃO:\n"
        "------------------------------------------------------------------------\n"
        f"{logs_block}\n"
        "========================================================================\n"
    )

    try:
        logger.error(f"[{title}] {error_msg}")
    except Exception:
        pass

    try:
        with open(str(ERROR_LOG_PATH), "a", encoding="utf-8") as log_f:
            log_f.write("\n" + report + "\n")
    except Exception:
        pass

    return report


def show_error_log_dialog(parent, title, summary_msg, report_text, force_show=False):
    """Exibe janela redimensionável com log completo copiável (1 clique, Ctrl+C ou botão direito)."""
    if parent is not None and not force_show:
        try:
            if hasattr(parent, "state") and parent.state() == "withdrawn":
                return None
        except Exception:
            pass

    win = tk.Toplevel(parent)
    win.title(f"Diagnóstico de Erro — {title}")
    win.geometry("880x640")
    win.minsize(680, 460)
    win.configure(bg="#F8FAFC")

    try:
        if os.path.exists(ICO_PATH):
            win.iconbitmap(ICO_PATH)
    except Exception:
        pass

    # Cabeçalho de Alerta
    hdr = tk.Frame(win, bg="#7F1D1D", padx=16, pady=12)
    hdr.pack(fill="x")
    tk.Label(
        hdr,
        text=f"⚠️ {title.upper()}",
        bg="#7F1D1D",
        fg="#FFFFFF",
        font=("Segoe UI", 12, "bold"),
        anchor="w",
    ).pack(fill="x")
    tk.Label(
        hdr,
        text="Copie o log técnico abaixo com 1 clique e envie no chat para identificarmos e corrigirmos o problema rapidamente.",
        bg="#7F1D1D",
        fg="#FECACA",
        font=("Segoe UI", 9),
        anchor="w",
    ).pack(fill="x", pady=(2, 0))

    # Caixa de Resumo Amigável
    sum_frame = tk.Frame(win, bg="#FEF2F2", padx=14, pady=10, relief="solid", bd=1, highlightbackground="#FECACA")
    sum_frame.pack(fill="x", padx=14, pady=(10, 6))
    tk.Label(
        sum_frame,
        text=summary_msg,
        bg="#FEF2F2",
        fg="#7F1D1D",
        font=("Segoe UI", 9, "bold"),
        justify="left",
        anchor="w",
        wraplength=820,
    ).pack(fill="x")
    tk.Label(
        sum_frame,
        text=f"Cópia gravada automaticamente em: {ERROR_LOG_PATH}",
        bg="#FEF2F2",
        fg="#991B1B",
        font=("Segoe UI", 8),
        anchor="w",
    ).pack(fill="x", pady=(4, 0))

    # Barra de Botões Superior e Feedback
    feedback_var = tk.StringVar(value="Dica: você pode clicar em 'Copiar Log Completo' ou selecionar trechos com Ctrl+C.")
    top_actions = tk.Frame(win, bg="#F8FAFC", padx=14, pady=4)
    top_actions.pack(fill="x")

    # Área de Texto Monoespaçada com Seleção Livre e Bloqueio de Edição Acidental
    txt = ScrolledText(
        win,
        wrap="word",
        font=("Consolas", 10),
        bg="#0F172A",
        fg="#E2E8F0",
        insertbackground="#38BDF8",
        selectbackground="#2563EB",
        selectforeground="#FFFFFF",
        padx=12,
        pady=10,
        relief="solid",
        bd=1,
    )
    txt.pack(fill="both", expand=True, padx=14, pady=(2, 8))
    txt.insert("1.0", report_text)

    def _on_key(ev):
        ctrl = bool(ev.state & 0x4)
        if ctrl and ev.keysym.lower() in ("c", "a"):
            if ev.keysym.lower() == "a":
                txt.tag_add("sel", "1.0", "end-1c")
                return "break"
            return None
        if ev.keysym in ("Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next", "Shift_L", "Shift_R", "Control_L", "Control_R"):
            return None
        return "break"

    txt.bind("<Key>", _on_key)

    def copy_all():
        full_txt = txt.get("1.0", "end-1c")
        try:
            win.clipboard_clear()
            win.clipboard_append(full_txt)
            win.update()
            txt.tag_remove("sel", "1.0", "end")
            txt.tag_add("sel", "1.0", "end-1c")
            feedback_var.set("✅ Log completo copiado para a Área de Transferência! Cole no chat com Ctrl+V.")
        except Exception as cp_err:
            feedback_var.set(f"Não foi possível acessar a área de transferência automaticamente: {cp_err}")

    def copy_selection():
        try:
            sel_txt = txt.get("sel.first", "sel.last")
            win.clipboard_clear()
            win.clipboard_append(sel_txt)
            win.update()
            feedback_var.set("✅ Trecho selecionado copiado!")
        except tk.TclError:
            copy_all()

    def save_log_file():
        save_path = filedialog.asksaveasfilename(
            parent=win,
            defaultextension=".txt",
            initialfile=f"erro_fiscal_povo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            filetypes=[("Arquivo de Texto / Log", "*.txt *.log")],
        )
        if not save_path:
            return
        try:
            with open(save_path, "w", encoding="utf-8") as out_f:
                out_f.write(txt.get("1.0", "end-1c"))
            feedback_var.set(f"💾 Log salvo com sucesso em: {save_path}")
        except Exception as save_err:
            feedback_var.set(f"Falha ao salvar arquivo: {save_err}")

    # Menu de contexto (Botão Direito)
    ctx_menu = tk.Menu(win, tearoff=0)
    ctx_menu.add_command(label="📋 Copiar Seleção", command=copy_selection)
    ctx_menu.add_command(label="📋 Selecionar Tudo e Copiar", command=copy_all)
    txt.bind("<Button-3>", lambda e: ctx_menu.tk_popup(e.x_root, e.y_root))

    btn_copy = tk.Button(
        top_actions,
        text="📋 Copiar Log Completo",
        command=copy_all,
        bg="#16A34A",
        activebackground="#15803D",
        fg="white",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        padx=14,
        pady=5,
        cursor="hand2",
    )
    btn_copy.pack(side="left")

    tk.Button(
        top_actions,
        text="💾 Salvar Log (.txt)",
        command=save_log_file,
        bg="#2563EB",
        activebackground="#1D4ED8",
        fg="white",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        padx=12,
        pady=5,
        cursor="hand2",
    ).pack(side="left", padx=8)

    tk.Label(
        top_actions,
        textvariable=feedback_var,
        bg="#F8FAFC",
        fg="#0F766E",
        font=("Segoe UI", 9, "bold"),
        anchor="w",
    ).pack(side="left", fill="x", expand=True, padx=(8, 0))

    # Rodapé com Fechar
    btm = tk.Frame(win, bg="#E2E8F0", padx=14, pady=8)
    btm.pack(fill="x")
    tk.Button(
        btm,
        text="Fechar",
        command=win.destroy,
        bg="#475569",
        activebackground="#334155",
        fg="white",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        padx=16,
        pady=4,
        cursor="hand2",
    ).pack(side="right")

    win._diagnostic_text_widget = txt
    win._copy_all_fn = copy_all
    return win


def export_csv(records, parent, default_name):
    if not records:
        messagebox.showinfo("Exportação", "Não há registros disponíveis para exportar.", parent=parent)
        return

    path = filedialog.asksaveasfilename(
        parent=parent,
        defaultextension=".csv",
        initialfile=default_name,
        filetypes=[("Arquivos CSV UTF-8", "*.csv")],
    )
    if not path:
        return

    try:
        keys = list(records[0].keys())
        try:
            from civic_studio import sanitize_csv_cell as _san_csv
        except Exception:
            _san_csv = lambda v: "" if v is None else str(v)
        safe_records = [
            {k: _san_csv(row.get(k)) for k in keys}
            for row in records
        ]
        with open(path, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=keys)
            writer.writeheader()
            writer.writerows(safe_records)
        messagebox.showinfo("Exportação concluída", f"Arquivo CSV gerado com sucesso:\n{path}", parent=parent)
    except Exception as exc:
        tb_str = traceback.format_exc()
        report = format_diagnostic_report(
            title="Erro ao Exportar CSV",
            error_msg=str(exc),
            tb_text=tb_str,
            context_info=f"Arquivo destino: {path}",
        )
        show_error_log_dialog(
            parent,
            "Erro ao Exportar CSV",
            f"Não foi possível salvar o arquivo CSV:\n{exc}",
            report,
        )


EMENDAS_EXPORT_COLUMNS = [
    ("ano", "Ano", 8, False),
    ("nivel", "Esfera", 12, False),
    ("parlamentar", "Autor / Vereador", 28, False),
    ("partido", "Partido", 12, False),
    ("tipo_emenda", "Tipo", 16, False),
    ("identificacao", "Identificação", 18, False),
    ("valor", "Valor Indicado (R$)", 16, True),
    ("recebido", "Recebido (R$)", 16, True),
    ("empenhado", "Empenhado (R$)", 16, True),
    ("liquidado", "Liquidado (R$)", 16, True),
    ("pago", "Pago (R$)", 16, True),
    ("beneficiario", "Beneficiário / Fornecedor", 30, False),
    ("executor", "Órgão Executor", 26, False),
    ("situacao", "Situação / Pagamento", 28, False),
    ("objeto", "Objeto / Destinação", 45, False),
    ("fonte", "Fonte", 28, False),
]

CONTRACTS_EXPORT_COLUMNS = [
    ("year", "Ano", 8, False),
    ("number", "Nº Contrato", 15, False),
    ("supplier", "Fornecedor / Razão Social", 34, False),
    ("cnpj", "CNPJ / CPF", 18, False),
    ("modality", "Modalidade", 22, False),
    ("amount", "Valor (R$)", 16, True),
    ("date_text", "Assinatura", 14, False),
    ("term_text", "Vigência", 20, False),
    ("status", "Situação", 16, False),
    ("object_text", "Objeto", 48, False),
    ("source", "Fonte", 26, False),
]


def _sanitize_xml_text(value):
    s = str(value if value is not None else "")
    s = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", " ", s)
    return xml_escape(s)


def _xlsx_col_letter(col_idx):
    letters = []
    n = col_idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def _resolve_export_columns(records, columns):
    if columns:
        return columns
    keys = list(records[0].keys())
    return [(k, k.replace("_", " ").title(), 20, False) for k in keys]


def _build_xlsx_bytes(records, title="Relatório Fiscal do Povo", columns=None):
    cols = _resolve_export_columns(records, columns)
    num_cols = len(cols)
    last_col_letter = _xlsx_col_letter(max(0, num_cols - 1))
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    # Largura automática por coluna
    col_widths = []
    for key, label, hint_w, is_money in cols:
        max_len = max(len(str(label)), int(hint_w or 14))
        for rec in records[:250]:
            val = rec.get(key, "")
            txt = format_amount(val) if is_money else str(val or "")
            if len(txt) > max_len:
                max_len = min(len(txt), 58)
        col_widths.append(max(10, min(max_len + 3, 60)))

    cols_xml = "".join(
        f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(col_widths)
    )

    rows_xml = []
    # Linha 1: Título
    rows_xml.append(
        f'<row r="1" ht="24" customHeight="1">'
        f'<c r="A1" t="inlineStr" s="3"><is><t xml:space="preserve">{_sanitize_xml_text(title)}</t></is></c>'
        f'</row>'
    )
    # Linha 2: Subtítulo
    subtitle = f"Município de Pirapora/MG • Gerado em {now_str} • {len(records)} registro(s)"
    rows_xml.append(
        f'<row r="2" ht="18" customHeight="1">'
        f'<c r="A2" t="inlineStr"><is><t xml:space="preserve">{_sanitize_xml_text(subtitle)}</t></is></c>'
        f'</row>'
    )
    # Linha 3: Cabeçalhos
    hdr_cells = []
    for c_idx, (_, label, _, _) in enumerate(cols):
        ref = f"{_xlsx_col_letter(c_idx)}3"
        hdr_cells.append(
            f'<c r="{ref}" t="inlineStr" s="1"><is><t xml:space="preserve">{_sanitize_xml_text(label)}</t></is></c>'
        )
    rows_xml.append(f'<row r="3" ht="22" customHeight="1">{"".join(hdr_cells)}</row>')

    # Linhas de dados
    for r_idx, rec in enumerate(records, start=4):
        row_cells = []
        for c_idx, (key, _, _, is_money) in enumerate(cols):
            ref = f"{_xlsx_col_letter(c_idx)}{r_idx}"
            raw_val = rec.get(key)
            if is_money:
                num_val = parse_amount(raw_val) if not isinstance(raw_val, (int, float)) else float(raw_val)
                if num_val is not None:
                    row_cells.append(f'<c r="{ref}" s="2"><v>{num_val:.2f}</v></c>')
                    continue
            txt_val = clean_text(raw_val) if raw_val is not None else ""
            row_cells.append(
                f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{_sanitize_xml_text(txt_val)}</t></is></c>'
            )
        rows_xml.append(f'<row r="{r_idx}">{"".join(row_cells)}</row>')

    last_row = max(3, len(records) + 3)
    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="3" topLeftCell="A4" activePane="bottomLeft" state="frozen"/>'
        '</sheetView></sheetViews>'
        '<sheetFormatPr defaultRowHeight="16"/>'
        f'<cols>{cols_xml}</cols>'
        f'<sheetData>{"".join(rows_xml)}</sheetData>'
        f'<autoFilter ref="A3:{last_col_letter}{last_row}"/>'
        '</worksheet>'
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<numFmts count="1">'
        '<numFmt numFmtId="164" formatCode="&quot;R$ &quot;#,##0.00"/>'
        '</numFmts>'
        '<fonts count="3">'
        '<font><sz val="10"/><color rgb="FF1E293B"/><name val="Calibri"/></font>'
        '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'
        '<font><b/><sz val="13"/><color rgb="FF0F172A"/><name val="Calibri"/></font>'
        '</fonts>'
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1E3A8A"/></patternFill></fill>'
        '</fills>'
        '<borders count="2">'
        '<border><left/><right/><top/><bottom/><diagonal/></border>'
        '<border><left style="thin"><color rgb="FFCBD5E1"/></left>'
        '<right style="thin"><color rgb="FFCBD5E1"/></right>'
        '<top style="thin"><color rgb="FFCBD5E1"/></top>'
        '<bottom style="thin"><color rgb="FFCBD5E1"/></bottom><diagonal/></border>'
        '</borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="4">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/>'
        '<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        '</cellXfs>'
        '</styleSheet>'
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '</Types>'
    )

    rels_root_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Dados" sheetId="1" r:id="rId1"/></sheets>'
        '</workbook>'
    )

    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", rels_root_xml.encode("utf-8"))
        zf.writestr("xl/workbook.xml", workbook_xml.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml.encode("utf-8"))
        zf.writestr("xl/styles.xml", styles_xml.encode("utf-8"))
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml.encode("utf-8"))
    return buf.getvalue()


def export_xlsx(records, parent, default_name, title="Relatório Fiscal do Povo", columns=None, save_path=None):
    if not records:
        if parent is not None:
            messagebox.showinfo("Exportação", "Não há registros disponíveis para exportar.", parent=parent)
        return None

    path = save_path or filedialog.asksaveasfilename(
        parent=parent,
        defaultextension=".xlsx",
        initialfile=default_name,
        filetypes=[("Planilha Excel (*.xlsx)", "*.xlsx")],
    )
    if not path:
        return None

    try:
        payload = _build_xlsx_bytes(records, title=title, columns=columns)
        with open(path, "wb") as f:
            f.write(payload)
        if not save_path and parent is not None:
            messagebox.showinfo("Exportação concluída", f"Planilha Excel (.xlsx) gerada com sucesso:\n{path}", parent=parent)
        return path
    except Exception as exc:
        if parent is not None:
            tb_str = traceback.format_exc()
            report = format_diagnostic_report(
                title="Erro ao Exportar XLSX",
                error_msg=str(exc),
                tb_text=tb_str,
                context_info=f"Arquivo destino: {path}",
            )
            show_error_log_dialog(
                parent,
                "Erro ao Exportar XLSX",
                f"Não foi possível salvar a planilha XLSX:\n{exc}",
                report,
            )
        else:
            raise
        return None


def _pdf_winansi_bytes(text):
    s = str(text if text is not None else "")
    s = (
        s.replace("⚠", "[!]")
        .replace("•", "-")
        .replace("—", "-")
        .replace("–", "-")
        .replace("➔", "->")
        .replace("→", "->")
        .replace("✓", "OK")
        .replace("✅", "OK")
    )
    s = re.sub(r"[\r\n\t]+", " ", s)
    b = s.encode("cp1252", errors="replace")
    out = bytearray()
    for byte in b:
        if byte in (40, 41, 92):  # (, ), \
            out.append(92)
        out.append(byte)
    return bytes(out)


def _wrap_pdf_lines(text, max_chars, max_lines=3):
    t = clean_text(text)
    if not t:
        return [""]
    max_chars = max(4, int(max_chars))
    words = t.split(" ")
    lines = []
    cur = ""
    for w in words:
        while len(w) > max_chars:
            if cur:
                lines.append(cur)
                cur = ""
                if len(lines) >= max_lines:
                    break
            lines.append(w[:max_chars - 1] + "-")
            w = w[max_chars - 1:]
            if len(lines) >= max_lines:
                break
        if len(lines) >= max_lines:
            break
        cand = f"{cur} {w}".strip() if cur else w
        if len(cand) <= max_chars:
            cur = cand
        else:
            lines.append(cur)
            cur = w
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines and len(" ".join(words)) > sum(len(x) for x in lines) + len(lines):
        last = lines[-1]
        if len(last) >= 3:
            lines[-1] = last[:max(1, max_chars - 3)] + "..."
    return lines[:max_lines] or [""]


def _build_pdf_bytes(records, title="Relatório Fiscal do Povo", columns=None):
    cols = _resolve_export_columns(records, columns)
    page_w, page_h = 841.89, 595.28  # A4 Paisagem
    margin_x = 26.0
    usable_w = page_w - 2 * margin_x
    top_y = page_h - 30.0
    bottom_y = 34.0
    now_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    # Limite prático para PDF tabular legível sem exceder ~15 colunas principais
    pdf_cols = cols[:12]
    total_hint = sum(max(8, int(c[2] or 16)) for c in pdf_cols) or 1
    col_widths = [usable_w * (max(8, int(c[2] or 16)) / total_hint) for c in pdf_cols]

    font_size = 7.0 if len(pdf_cols) >= 10 else 7.8
    char_w = font_size * 0.50
    line_h = font_size + 2.4

    pages_ops = []
    cur_ops = []

    def add_header_block(is_first_page):
        y = top_y
        if is_first_page:
            cur_ops.append(b"0.118 0.227 0.541 rg")
            cur_ops.append(f"{margin_x:.2f} {y - 26:.2f} {usable_w:.2f} 28 re f".encode("ascii"))
            cur_ops.append(b"1 1 1 rg BT /F2 11 Tf")
            cur_ops.append(f"1 0 0 1 {margin_x + 8:.2f} {y - 16:.2f} Tm (".encode("ascii") + _pdf_winansi_bytes(title) + b") Tj ET")
            y -= 38.0
            sub = f"Município de Pirapora/MG | Gerado em {now_str} | Total de registros: {len(records)}"
            cur_ops.append(b"0.28 0.33 0.41 rg BT /F1 8 Tf")
            cur_ops.append(f"1 0 0 1 {margin_x:.2f} {y:.2f} Tm (".encode("ascii") + _pdf_winansi_bytes(sub) + b") Tj ET")
            y -= 14.0

        # Cabeçalho da tabela
        hdr_h = 18.0
        cur_ops.append(b"0.118 0.227 0.541 rg")
        cur_ops.append(f"{margin_x:.2f} {y - hdr_h:.2f} {usable_w:.2f} {hdr_h:.2f} re f".encode("ascii"))
        cx = margin_x
        cur_ops.append(b"1 1 1 rg")
        for (_, label, _, _), cw in zip(pdf_cols, col_widths):
            max_ch = max(4, int((cw - 6) / char_w))
            lbl_lines = _wrap_pdf_lines(label, max_ch, max_lines=1)
            cur_ops.append(b"BT /F2 " + f"{font_size:.1f}".encode("ascii") + b" Tf")
            cur_ops.append(f"1 0 0 1 {cx + 3:.2f} {y - 12:.2f} Tm (".encode("ascii") + _pdf_winansi_bytes(lbl_lines[0]) + b") Tj ET")
            cx += cw
        return y - hdr_h

    cur_y = add_header_block(True)

    for idx, rec in enumerate(records):
        wrapped_cells = []
        max_lines_row = 1
        for (key, _, _, is_money), cw in zip(pdf_cols, col_widths):
            raw_v = rec.get(key)
            txt = format_amount(raw_v) if is_money else clean_text(raw_v or "")
            max_ch = max(4, int((cw - 6) / char_w))
            lines = _wrap_pdf_lines(txt, max_ch, max_lines=3)
            wrapped_cells.append(lines)
            if len(lines) > max_lines_row:
                max_lines_row = len(lines)

        row_h = max(14.0, max_lines_row * line_h + 5.0)
        if cur_y - row_h < bottom_y:
            pages_ops.append(cur_ops)
            cur_ops = []
            cur_y = add_header_block(False)

        if idx % 2 == 1:
            cur_ops.append(b"0.965 0.975 0.988 rg")
            cur_ops.append(f"{margin_x:.2f} {cur_y - row_h:.2f} {usable_w:.2f} {row_h:.2f} re f".encode("ascii"))

        cur_ops.append(b"0.80 0.84 0.88 RG 0.4 w")
        cur_ops.append(f"{margin_x:.2f} {cur_y - row_h:.2f} m {margin_x + usable_w:.2f} {cur_y - row_h:.2f} l S".encode("ascii"))

        cx = margin_x
        cur_ops.append(b"0.08 0.12 0.18 rg")
        for lines, cw in zip(wrapped_cells, col_widths):
            ty = cur_y - (font_size + 3.0)
            for ln in lines:
                cur_ops.append(b"BT /F1 " + f"{font_size:.1f}".encode("ascii") + b" Tf")
                cur_ops.append(f"1 0 0 1 {cx + 3:.2f} {ty:.2f} Tm (".encode("ascii") + _pdf_winansi_bytes(ln) + b") Tj ET")
                ty -= line_h
            cx += cw
        cur_y -= row_h

    pages_ops.append(cur_ops)
    total_pages = len(pages_ops)

    # Rodapé com paginação
    for p_idx, ops in enumerate(pages_ops, start=1):
        footer_txt = f"S.D.P — Seguindo Dinheiro Público - Dados Públicos de Pirapora/MG | Página {p_idx} de {total_pages}"
        ops.append(b"0.40 0.45 0.52 rg BT /F1 7.5 Tf")
        ops.append(f"1 0 0 1 {margin_x:.2f} 18.00 Tm (".encode("ascii") + _pdf_winansi_bytes(footer_txt) + b") Tj ET")

    # Montagem PDF 1.4
    objects = []
    # 1: Catalog, 2: Pages, 3: F1 Helvetica, 4: F2 Helvetica-Bold
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    page_obj_nums = []
    next_id = 5
    page_objs_bytes = []

    for ops in pages_ops:
        page_id = next_id
        content_id = next_id + 1
        next_id += 2
        page_obj_nums.append(page_id)

        raw_stream = b"\n".join(ops)
        compressed = zlib.compress(raw_stream)
        page_dict = (
            f"{page_id} 0 obj\n"
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w:.2f} {page_h:.2f}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >>\n"
            f"endobj\n"
        ).encode("ascii")
        content_obj = (
            f"{content_id} 0 obj\n"
            f"<< /Length {len(compressed)} /Filter /FlateDecode >>\nstream\n".encode("ascii")
            + compressed
            + b"\nendstream\nendobj\n"
        )
        page_objs_bytes.append(page_dict)
        page_objs_bytes.append(content_obj)

    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_nums)
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {total_pages} >>\nendobj\n".encode("ascii"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>\nendobj\n")
    objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>\nendobj\n")
    objects.extend(page_objs_bytes)

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    total_objs = len(objects) + 1
    out.extend(f"xref\n0 {total_objs}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer\n<< /Size {total_objs} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(out)


def export_pdf(records, parent, default_name, title="Relatório Fiscal do Povo", columns=None, save_path=None):
    if not records:
        if parent is not None:
            messagebox.showinfo("Exportação", "Não há registros disponíveis para exportar.", parent=parent)
        return None

    path = save_path or filedialog.asksaveasfilename(
        parent=parent,
        defaultextension=".pdf",
        initialfile=default_name,
        filetypes=[("Documento PDF (*.pdf)", "*.pdf")],
    )
    if not path:
        return None

    try:
        payload = _build_pdf_bytes(records, title=title, columns=columns)
        with open(path, "wb") as f:
            f.write(payload)
        if not save_path and parent is not None:
            messagebox.showinfo("Exportação concluída", f"Relatório PDF gerado com sucesso:\n{path}", parent=parent)
        return path
    except Exception as exc:
        if parent is not None:
            tb_str = traceback.format_exc()
            report = format_diagnostic_report(
                title="Erro ao Exportar PDF",
                error_msg=str(exc),
                tb_text=tb_str,
                context_info=f"Arquivo destino: {path}",
            )
            show_error_log_dialog(
                parent,
                "Erro ao Exportar PDF",
                f"Não foi possível salvar o relatório PDF:\n{exc}",
                report,
            )
        else:
            raise
        return None


# ============================================================
# COMPONENTE DE ABAS ARREDONDADAS E TRANSIÇÕES FLUÍDAS (60 FPS)
# ============================================================

_ROUNDED_PILL_CACHE = {}
_PIL_LANCZOS = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.BICUBIC)


def _hex_to_rgb(hex_color, fallback=(30, 41, 59)):
    """Converte uma cor hexadecimal (#RRGGBB) para tupla RGB."""
    try:
        s = str(hex_color or "").strip().lstrip("#")
        if len(s) == 3:
            s = "".join(ch * 2 for ch in s)
        if len(s) != 6:
            return fallback
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except Exception:
        return fallback


def _lerp_color(c1_hex, c2_hex, t):
    """Interpola linearmente duas cores hexadecimais por t em [0.0, 1.0]."""
    t = max(0.0, min(1.0, float(t)))
    r1, g1, b1 = _hex_to_rgb(c1_hex)
    r2, g2, b2 = _hex_to_rgb(c2_hex)
    r = int(round(r1 + (r2 - r1) * t))
    g = int(round(g1 + (g2 - g1) * t))
    b = int(round(b1 + (b2 - b1) * t))
    return f"#{r:02X}{g:02X}{b:02X}"


def _make_rounded_pill_image(
    width,
    height,
    radius,
    bg_hex,
    fill_hex,
    border_hex=None,
    border_width=1.0,
    bottom_bar_hex=None,
    master=None,
):
    """Renderiza pílula/cápsula com bordas arredondadas e anti-aliasing 4x via Pillow (cache isolado por root Tk)."""
    width = max(8, int(width))
    height = max(8, int(height))
    radius = max(2, min(int(radius), width // 2, height // 2))

    tk_root = master._root() if (master is not None and hasattr(master, "_root")) else tk._default_root
    if tk_root is not None:
        cache = getattr(tk_root, "_fluid_pill_cache", None)
        if cache is None:
            cache = {}
            tk_root._fluid_pill_cache = cache
    else:
        cache = _ROUNDED_PILL_CACHE

    key = (width, height, radius, bg_hex, fill_hex, border_hex, round(float(border_width), 2), bottom_bar_hex)
    cached = cache.get(key)
    if cached is not None:
        return cached

    if len(cache) >= 512:
        for old_k in list(cache.keys())[:128]:
            cache.pop(old_k, None)

    scale = 4
    W, H = width * scale, height * scale
    R = radius * scale

    bg_rgb = _hex_to_rgb(bg_hex)
    fill_rgb = _hex_to_rgb(fill_hex)
    img = Image.new("RGBA", (W, H), (*bg_rgb, 255))
    draw = ImageDraw.Draw(img)

    bw = max(1, int(round(border_width * scale))) if border_hex else 0
    outline_rgb = (*_hex_to_rgb(border_hex), 255) if border_hex else None

    inset = max(1, scale // 2)
    draw.rounded_rectangle(
        [inset, inset, W - 1 - inset, H - 1 - inset],
        radius=R,
        fill=(*fill_rgb, 255),
        outline=outline_rgb,
        width=bw,
    )

    if bottom_bar_hex:
        bar_rgb = (*_hex_to_rgb(bottom_bar_hex), 255)
        bar_w = min(int(W * 0.44), 48 * scale)
        bar_h = max(2 * scale, int(3 * scale))
        bx1 = (W - bar_w) // 2
        bx2 = bx1 + bar_w
        by2 = H - inset - max(2 * scale, bw)
        by1 = max(inset + 2, by2 - bar_h)
        draw.rounded_rectangle([bx1, by1, bx2, by2], radius=max(2, bar_h // 2), fill=bar_rgb)

    resized = img.resize((width, height), resample=_PIL_LANCZOS)
    photo = ImageTk.PhotoImage(resized, master=tk_root)
    cache[key] = photo
    return photo


class FluidRoundedNotebook(tk.Frame):
    """
    Substituto moderno e compatível com ttk.Notebook que renderiza abas em formato
    pílula/cápsula com bordas bem arredondadas (anti-aliasing 4x) e animações
    fluídas a ~60 FPS (deslizamento da pílula ativa + hover suave + transição de página).
    """

    def __init__(self, master=None, style="Sub.TNotebook", theme=None, app_ref=None, **kw):
        self._style_name = style or "Sub.TNotebook"
        self._theme = dict(theme or THEMES.get("modo_claro", {}))
        self._app_ref = app_ref
        self._is_master = ("Master" in self._style_name)

        colors = self._resolve_colors(self._theme)
        super().__init__(master, bg=colors["frame_bg"], bd=0, highlightthickness=0, **kw)

        if self._app_ref is not None and hasattr(self._app_ref, "all_notebooks"):
            self._app_ref.all_notebooks.append(self)

        self._tabs = []  # [{"id": str, "frame": widget, "text": str, "state": "normal", "x": ..., "w": ..., "hover_alpha": 0.0}]
        self._selected_idx = -1
        self._selected_id = ""
        self._hover_idx = -1
        self._active_page_frame = None
        self._scroll_x = 0.0

        # Estado de animação
        self._pill_x = None
        self._pill_w = None
        self._anim_tab_after = None
        self._anim_page_after = None
        self._anim_hover_after = None
        self._page_anim_seq = 0
        self._live_images = []  # Mantém referências vivas das imagens exibidas no Canvas
        self._tab_changed_callbacks = []

        # Parâmetros visuais adaptados ao tema (flat no Lua Cheia ou pílula arredondada)
        self._pill_radius = self._compute_pill_radius()
        is_flat = bool(self._theme.get("flat_corners"))
        if self._is_master:
            self._bar_height = 50
            self._pill_height = 36
            self._tab_gap = 8
            self._pad_x = 16
            self._font_spec = ("Bahnschrift SemiCondensed", 11, "bold") if is_flat else ("Segoe UI", 10, "bold")
        else:
            self._bar_height = 42
            self._pill_height = 32
            self._tab_gap = 6
            self._pad_x = 14
            self._font_spec = ("Bahnschrift SemiCondensed", 10, "bold") if is_flat else ("Segoe UI", 9, "bold")

        self._measure_font = tkfont.Font(font=self._font_spec)

        # Barra de abas baseada em Canvas
        self.tab_canvas = tk.Canvas(
            self,
            height=self._bar_height,
            bg=colors["bar_bg"],
            bd=0,
            highlightthickness=0,
            cursor="arrow",
        )
        self.tab_canvas.pack(fill="x", side="top")

        # Linha divisória sutil abaixo da barra de abas
        self.divider = tk.Frame(self, height=1, bg=colors["divider_bg"], bd=0)
        self.divider.pack(fill="x", side="top")

        # Container de conteúdo onde as páginas deslizam suavemente
        self.body_frame = tk.Frame(self, bg=colors["body_bg"], bd=0, highlightthickness=0)
        self.body_frame.pack(fill="both", expand=True, side="top")

        # Bindings de interação e ciclo de vida
        self.tab_canvas.bind("<Button-1>", self._on_click)
        self.tab_canvas.bind("<Motion>", self._on_motion)
        self.tab_canvas.bind("<Leave>", self._on_leave)
        self.tab_canvas.bind("<Configure>", self._on_canvas_configure)
        self.tab_canvas.bind("<MouseWheel>", self._on_tab_wheel)
        self.bind("<Destroy>", self._on_destroy)

    def _resolve_colors(self, th):
        if self._is_master:
            return {
                "frame_bg": th.get("tab_master_bg", "#0F172A"),
                "bar_bg": th.get("tab_master_bg", "#0F172A"),
                "tab_bg": th.get("tab_master_tab_bg", "#1E293B"),
                "tab_fg": th.get("tab_master_tab_fg", "#94A3B8"),
                "sel_bg": th.get("tab_master_tab_sel_bg", "#2563EB"),
                "sel_fg": th.get("tab_master_tab_sel_fg", "#FFFFFF"),
                "hover_bg": _lerp_color(th.get("tab_master_tab_bg", "#1E293B"), th.get("tab_master_tab_sel_bg", "#2563EB"), 0.35),
                "tab_border": _lerp_color(th.get("tab_master_tab_bg", "#1E293B"), "#FFFFFF", 0.12),
                "sel_border": _lerp_color(th.get("tab_master_tab_sel_bg", "#2563EB"), "#FFFFFF", 0.30),
                "divider_bg": th.get("card_border", "#334155"),
                "body_bg": th.get("window_bg", "#F8FAFC"),
                "bottom_bar": None,
            }
        tab_bg = th.get("tab_sub_tab_bg", "#E2E8F0")
        sel_bg = th.get("tab_sub_tab_sel_bg", "#FFFFFF")
        sel_fg = th.get("tab_sub_tab_sel_fg", "#2563EB")
        card_border = th.get("card_border", "#CBD5E1")
        return {
            "frame_bg": th.get("tab_sub_bg", "#F8FAFC"),
            "bar_bg": th.get("tab_sub_bg", "#F8FAFC"),
            "tab_bg": tab_bg,
            "tab_fg": th.get("tab_sub_tab_fg", "#475569"),
            "sel_bg": sel_bg,
            "sel_fg": sel_fg,
            "hover_bg": _lerp_color(tab_bg, sel_bg, 0.58),
            "tab_border": _lerp_color(tab_bg, card_border, 0.55),
            "sel_border": _lerp_color(sel_fg, card_border, 0.38),
            "divider_bg": card_border,
            "body_bg": th.get("window_bg", "#F8FAFC"),
            "bottom_bar": sel_fg,
        }

    def _compute_pill_radius(self):
        if self._theme.get("flat_corners"):
            return 2
        return 18 if self._is_master else 16

    def apply_theme_colors(self, th):
        """Atualiza cores do notebook e redesenha abas ao trocar tema."""
        self._theme = dict(th or {})
        self._pill_radius = self._compute_pill_radius()
        is_flat = bool(self._theme.get("flat_corners"))
        if self._is_master:
            self._font_spec = ("Bahnschrift SemiCondensed", 11, "bold") if is_flat else ("Segoe UI", 10, "bold")
        else:
            self._font_spec = ("Bahnschrift SemiCondensed", 10, "bold") if is_flat else ("Segoe UI", 9, "bold")
        try:
            self._measure_font = tkfont.Font(font=self._font_spec)
            self._compute_tab_geometry()
        except Exception:
            pass
        colors = self._resolve_colors(self._theme)
        try:
            self.configure(bg=colors["frame_bg"])
            self.tab_canvas.configure(bg=colors["bar_bg"])
            self.divider.configure(bg=colors["divider_bg"])
            self.body_frame.configure(bg=colors["body_bg"])
        except Exception:
            pass
        self._redraw_tabs(snap_pill=True)

    # ------------------------------------------------------------
    # API Pública Compatível com ttk.Notebook
    # ------------------------------------------------------------

    def bind(self, sequence=None, func=None, add=None):
        if sequence == "<<NotebookTabChanged>>" and callable(func):
            if not add:
                self._tab_changed_callbacks = [func]
            elif func not in self._tab_changed_callbacks:
                self._tab_changed_callbacks.append(func)
            return None
        return super().bind(sequence=sequence, func=func, add=add)

    def add(self, child, **kw):
        text = str(kw.get("text", "")).strip()
        state = kw.get("state", "normal")
        # Re-parenta internamente no body_frame via place/pack preservando a árvore se necessário,
        # porém quando o child foi criado com parent=self ele já é filho de self e pode ser posicionado em body_frame via in_=self.body_frame!
        tab_entry = {
            "id": str(child),
            "frame": child,
            "raw_text": kw.get("text", ""),
            "text": text,
            "state": state,
            "x": 0.0,
            "w": 80.0,
            "hover_alpha": 0.0,
        }
        self._tabs.append(tab_entry)
        self._compute_tab_geometry()
        if len(self._tabs) == 1:
            self._selected_idx = 0
            self._selected_id = tab_entry["id"]
            self._pill_x = tab_entry["x"]
            self._pill_w = tab_entry["w"]
            self._place_page_immediate(tab_entry["frame"])
        self._redraw_tabs(snap_pill=(self._anim_tab_after is None))

    def index(self, tab_id):
        if tab_id == "end":
            return len(self._tabs)
        if tab_id == "current":
            return self._selected_idx
        if isinstance(tab_id, int):
            if 0 <= tab_id < len(self._tabs):
                return tab_id
            raise tk.TclError(f"Tab index out of bounds: {tab_id}")
        key = str(tab_id)
        for idx, t in enumerate(self._tabs):
            if t["id"] == key or t["frame"] == tab_id:
                return idx
        raise tk.TclError(f"Slave {tab_id} not managed by FluidRoundedNotebook")

    def tab(self, tab_id, option=None, **kw):
        idx = self.index(tab_id)
        entry = self._tabs[idx]
        if kw:
            if "text" in kw:
                entry["raw_text"] = kw["text"]
                entry["text"] = str(kw["text"]).strip()
            if "state" in kw:
                entry["state"] = kw["state"]
            self._compute_tab_geometry()
            self._redraw_tabs(snap_pill=True)
            return None
        opts = {
            "text": entry["raw_text"],
            "state": entry["state"],
            "padding": [self._pad_x, 6],
        }
        if option is not None:
            return opts.get(option)
        return opts

    def tabs(self):
        return tuple(t["id"] for t in self._tabs)

    def forget(self, tab_id):
        idx = self.index(tab_id)
        entry = self._tabs.pop(idx)
        try:
            entry["frame"].place_forget()
        except Exception:
            pass
        if not self._tabs:
            self._selected_idx = -1
            self._selected_id = ""
            self._active_page_frame = None
        elif self._selected_idx == idx:
            new_idx = min(idx, len(self._tabs) - 1)
            self._selected_idx = -1
            self.select(new_idx)
        elif self._selected_idx > idx:
            self._selected_idx -= 1
        self._compute_tab_geometry()
        self._redraw_tabs(snap_pill=True)

    def select(self, tab_id=None):
        if tab_id is None:
            return self._selected_id
        new_idx = self.index(tab_id)
        if not (0 <= new_idx < len(self._tabs)):
            return self._selected_id
        if self._tabs[new_idx].get("state") == "disabled":
            return self._selected_id

        old_idx = self._selected_idx
        self._selected_idx = new_idx
        self._selected_id = self._tabs[new_idx]["id"]

        if old_idx == new_idx and self._active_page_frame is not None:
            self._ensure_tab_visible(new_idx)
            return self._selected_id

        self._compute_tab_geometry()
        self._ensure_tab_visible(new_idx)

        direction = 1 if (old_idx == -1 or new_idx >= old_idx) else -1
        target_entry = self._tabs[new_idx]

        # 1. Animação fluída da pílula na barra de abas
        if self.winfo_ismapped() and old_idx != -1 and self._pill_x is not None:
            self._animate_tab_bar(target_entry["x"], target_entry["w"], old_idx=old_idx, new_idx=new_idx)
        else:
            self._pill_x = target_entry["x"]
            self._pill_w = target_entry["w"]
            self._redraw_tabs(snap_pill=True)

        # 2. Dispara o evento <<NotebookTabChanged>> para que filtros como nb_emendas atualizem antes/durante a entrada
        evt = type("_TabChangedEvent", (), {"widget": self})()
        for cb in list(getattr(self, "_tab_changed_callbacks", [])):
            try:
                cb(evt)
            except Exception:
                pass
        try:
            if self.winfo_ismapped():
                self.event_generate("<<NotebookTabChanged>>", when="tail")
        except Exception:
            pass

        # 3. Animação fluída do painel de conteúdo (slide horizontal Ease-Out)
        self._switch_page_animated(target_entry["frame"], new_idx, direction)
        return self._selected_id

    # ------------------------------------------------------------
    # Cálculo de Geometria e Rolagem Suave
    # ------------------------------------------------------------

    def _compute_tab_geometry(self):
        if not self._tabs:
            return
        canvas_w = self.tab_canvas.winfo_width() if self.tab_canvas.winfo_exists() else 0
        # Mede largura ideal de cada cápsula
        raw_widths = []
        for t in self._tabs:
            tw = self._measure_font.measure(t["text"])
            raw_widths.append(max(78, tw + self._pad_x * 2))

        total_w = sum(raw_widths) + max(0, len(self._tabs) - 1) * self._tab_gap + 16
        # Se quase cabe no canvas, ajusta sutilmente padding para caber tudo sem rolar
        effective_widths = list(raw_widths)
        if canvas_w > 120 and total_w > canvas_w and (total_w - canvas_w) <= len(self._tabs) * 14:
            shrink = (total_w - canvas_w) / max(1, len(self._tabs))
            effective_widths = [max(72, int(w - shrink - 1)) for w in raw_widths]

        cx = 8.0
        for t, w in zip(self._tabs, effective_widths):
            t["x"] = cx
            t["w"] = float(w)
            cx += w + self._tab_gap

        max_scroll = max(0.0, (cx + 8.0) - max(canvas_w, 1)) if canvas_w > 60 else 0.0
        self._scroll_x = max(0.0, min(self._scroll_x, max_scroll))

    def _ensure_tab_visible(self, idx):
        if not (0 <= idx < len(self._tabs)) or not self.tab_canvas.winfo_exists():
            return
        canvas_w = self.tab_canvas.winfo_width()
        if canvas_w <= 60:
            return
        t = self._tabs[idx]
        left = t["x"]
        right = t["x"] + t["w"]
        if left - 12 < self._scroll_x:
            self._scroll_x = max(0.0, left - 12)
        elif right + 12 > self._scroll_x + canvas_w:
            last = self._tabs[-1]
            max_scroll = max(0.0, (last["x"] + last["w"] + 12) - canvas_w)
            self._scroll_x = min(max_scroll, right + 12 - canvas_w)

    # ------------------------------------------------------------
    # Renderização no Canvas & Animação da Pílula
    # ------------------------------------------------------------

    def _pill_y(self):
        return (self._bar_height - self._pill_height) // 2

    def _redraw_tabs(self, snap_pill=False):
        if not self.tab_canvas.winfo_exists():
            return
        self._compute_tab_geometry()
        colors = self._resolve_colors(self._theme)
        c = self.tab_canvas
        c.delete("all")
        self._live_images = []

        if not self._tabs:
            return

        py = self._pill_y()
        sx = self._scroll_x

        if snap_pill or self._pill_x is None:
            if 0 <= self._selected_idx < len(self._tabs):
                sel = self._tabs[self._selected_idx]
                self._pill_x = sel["x"]
                self._pill_w = sel["w"]

        # 1. Camada inferior: pílulas inativas / hover
        for idx, t in enumerate(self._tabs):
            tx = int(round(t["x"] - sx))
            tw = int(round(t["w"]))
            alpha = float(t.get("hover_alpha", 0.0))
            fill_col = _lerp_color(colors["tab_bg"], colors["hover_bg"], alpha) if idx != self._selected_idx else colors["tab_bg"]
            border_col = _lerp_color(colors["tab_border"], colors["sel_fg"], alpha * 0.25) if idx != self._selected_idx else colors["tab_border"]
            img = _make_rounded_pill_image(
                tw,
                self._pill_height,
                self._pill_radius,
                colors["bar_bg"],
                fill_col,
                border_hex=border_col,
                border_width=1.0,
                master=c,
            )
            self._live_images.append(img)
            c.create_image(tx, py, anchor="nw", image=img, tags=(f"tab_bg_{idx}", "tab_bg"))

        # 2. Camada intermediária: pílula ativa deslizante
        self._active_pill_item = None
        if 0 <= self._selected_idx < len(self._tabs) and self._pill_x is not None:
            ax = int(round(self._pill_x - sx))
            aw = int(round(self._pill_w))
            active_img = _make_rounded_pill_image(
                aw,
                self._pill_height,
                self._pill_radius,
                colors["bar_bg"],
                colors["sel_bg"],
                border_hex=colors["sel_border"],
                border_width=1.5 if not self._is_master else 1.2,
                bottom_bar_hex=colors["bottom_bar"],
                master=c,
            )
            self._live_images.append(active_img)
            self._active_pill_item = c.create_image(ax, py, anchor="nw", image=active_img, tags=("active_pill",))

        # 3. Camada superior: textos centralizados (fixos sobre as pílulas)
        for idx, t in enumerate(self._tabs):
            cx_text = t["x"] + t["w"] / 2.0 - sx
            cy_text = self._bar_height / 2.0
            if idx == self._selected_idx:
                fg = colors["sel_fg"]
            else:
                fg = _lerp_color(colors["tab_fg"], colors["sel_fg"] if not self._is_master else "#FFFFFF", t.get("hover_alpha", 0.0) * 0.45)
            c.create_text(
                cx_text,
                cy_text,
                text=t["text"],
                fill=fg,
                font=self._font_spec,
                anchor="center",
                tags=(f"tab_txt_{idx}", "tab_txt"),
            )

    def _animate_tab_bar(self, end_x, end_w, old_idx=-1, new_idx=-1):
        if self._anim_tab_after is not None:
            try:
                self.after_cancel(self._anim_tab_after)
            except Exception:
                pass
            self._anim_tab_after = None

        start_x = float(self._pill_x if self._pill_x is not None else end_x)
        start_w = float(self._pill_w if self._pill_w is not None else end_w)

        if abs(end_x - start_x) < 1.0 and abs(end_w - start_w) < 1.0:
            self._pill_x = end_x
            self._pill_w = end_w
            self._redraw_tabs(snap_pill=True)
            return

        self._redraw_tabs(snap_pill=False)
        steps = 10
        delay_ms = 14
        colors = self._resolve_colors(self._theme)
        py = self._pill_y()

        def step_fn(step):
            self._anim_tab_after = None
            try:
                if not self.winfo_exists() or not self.tab_canvas.winfo_exists():
                    return
            except Exception:
                return

            t = (step + 1) / steps
            ease = 1.0 - (1.0 - t) ** 3  # Cubic Ease-Out
            cur_x = start_x + (end_x - start_x) * ease
            cur_w = start_w + (end_w - start_w) * ease
            self._pill_x = cur_x
            self._pill_w = cur_w

            aw = max(12, int(round(cur_w)))
            ax = int(round(cur_x - self._scroll_x))
            active_img = _make_rounded_pill_image(
                aw,
                self._pill_height,
                self._pill_radius,
                colors["bar_bg"],
                colors["sel_bg"],
                border_hex=colors["sel_border"],
                border_width=1.5 if not self._is_master else 1.2,
                bottom_bar_hex=colors["bottom_bar"],
                master=self.tab_canvas,
            )
            self._active_pill_img = active_img
            if self._active_pill_item is not None:
                try:
                    self.tab_canvas.coords(self._active_pill_item, ax, py)
                    self.tab_canvas.itemconfigure(self._active_pill_item, image=active_img)
                except Exception:
                    pass

            # Cross-fade suave da cor do texto entre a aba anterior e a nova aba
            if old_idx != -1 and old_idx != new_idx:
                old_fg = _lerp_color(colors["sel_fg"], colors["tab_fg"], min(1.0, ease * 1.35))
                try:
                    self.tab_canvas.itemconfigure(f"tab_txt_{old_idx}", fill=old_fg)
                except Exception:
                    pass
            if new_idx != -1:
                new_fg = _lerp_color(colors["tab_fg"], colors["sel_fg"], max(0.0, (ease - 0.25) / 0.75))
                try:
                    self.tab_canvas.itemconfigure(f"tab_txt_{new_idx}", fill=new_fg)
                except Exception:
                    pass

            if step + 1 < steps:
                self._anim_tab_after = self.after(delay_ms, lambda s=step + 1: step_fn(s))
            else:
                self._pill_x = end_x
                self._pill_w = end_w
                self._redraw_tabs(snap_pill=True)

        step_fn(0)

    # ------------------------------------------------------------
    # Animação de Transição Entre Páginas (Slide Suave Ease-Out)
    # ------------------------------------------------------------

    def _resolve_display_frame(self, tab_frame, idx):
        """
        Se uma aba secundária (ex.: Emendas Municipais/Estaduais/Federais) atuar apenas como filtro
        sem filhos próprios e a aba 0 contiver o painel compartilhado, exibe o painel 0 suavemente.
        """
        try:
            if idx != 0 and self._tabs and len(tab_frame.winfo_children()) == 0:
                first_frame = self._tabs[0]["frame"]
                if len(first_frame.winfo_children()) > 0:
                    return first_frame
        except Exception:
            pass
        return tab_frame

    def _place_page_immediate(self, target_frame):
        try:
            target_frame.place(in_=self.body_frame, x=0, y=0, relwidth=1.0, relheight=1.0)
            target_frame.lift()
            self._active_page_frame = target_frame
        except Exception:
            pass

    def _switch_page_animated(self, tab_frame, idx, direction):
        display_frame = self._resolve_display_frame(tab_frame, idx)
        old_frame = self._active_page_frame
        self._page_anim_seq += 1
        seq = self._page_anim_seq

        if self._anim_page_after is not None:
            try:
                self.after_cancel(self._anim_page_after)
            except Exception:
                pass
            self._anim_page_after = None

        # Esconde quaisquer outros frames órfãos antes de animar
        for t in self._tabs:
            fr = t["frame"]
            if fr not in (display_frame, old_frame):
                try:
                    fr.place_forget()
                except Exception:
                    pass

        if not self.winfo_ismapped() or not self.body_frame.winfo_ismapped():
            self._place_page_immediate(display_frame)
            if old_frame is not None and old_frame != display_frame:
                try:
                    old_frame.place_forget()
                except Exception:
                    pass
            return

        same_shared_panel = (old_frame == display_frame)
        start_offset = float(direction * (24 if same_shared_panel else 42))
        steps = 6 if same_shared_panel else 8
        delay_ms = 14

        try:
            display_frame.place(in_=self.body_frame, x=int(round(start_offset)), y=0, relwidth=1.0, relheight=1.0)
            display_frame.lift()
        except Exception:
            return

        def slide_step(step):
            self._anim_page_after = None
            if seq != self._page_anim_seq:
                return
            try:
                if not self.winfo_exists() or not self.body_frame.winfo_exists():
                    return
            except Exception:
                return

            t = (step + 1) / steps
            ease = 1.0 - (1.0 - t) ** 3
            new_x = int(round(start_offset * (1.0 - ease)))
            try:
                display_frame.place_configure(x=new_x)
                if old_frame is not None and not same_shared_panel:
                    old_x = int(round(-direction * 18 * ease))
                    old_frame.place_configure(x=old_x)
            except Exception:
                pass

            if step + 1 < steps:
                self._anim_page_after = self.after(delay_ms, lambda s=step + 1: slide_step(s))
            else:
                self._place_page_immediate(display_frame)
                if old_frame is not None and old_frame != display_frame:
                    try:
                        old_frame.place_forget()
                    except Exception:
                        pass

        slide_step(0)

    # ------------------------------------------------------------
    # Interação de Mouse (Clique, Hover Suave e Rolagem)
    # ------------------------------------------------------------

    def _hit_test(self, x, y):
        if not self._tabs:
            return -1
        py = self._pill_y()
        if not (py - 4 <= y <= py + self._pill_height + 4):
            return -1
        world_x = x + self._scroll_x
        for idx, t in enumerate(self._tabs):
            if t["x"] <= world_x <= (t["x"] + t["w"]):
                return idx
        return -1

    def _on_click(self, event):
        idx = self._hit_test(event.x, event.y)
        if idx != -1:
            self.select(idx)

    def _on_motion(self, event):
        idx = self._hit_test(event.x, event.y)
        try:
            self.tab_canvas.configure(cursor="hand2" if idx != -1 else "arrow")
        except Exception:
            pass
        if idx != self._hover_idx:
            self._hover_idx = idx
            self._animate_hover()

    def _on_leave(self, _event=None):
        try:
            self.tab_canvas.configure(cursor="arrow")
        except Exception:
            pass
        if self._hover_idx != -1:
            self._hover_idx = -1
            self._animate_hover()

    def _animate_hover(self):
        if self._anim_hover_after is not None:
            try:
                self.after_cancel(self._anim_hover_after)
            except Exception:
                pass
            self._anim_hover_after = None

        def step_hover():
            self._anim_hover_after = None
            try:
                if not self.winfo_exists() or not self.tab_canvas.winfo_exists():
                    return
            except Exception:
                return

            changed = False
            needs_more = False
            for idx, t in enumerate(self._tabs):
                target = 1.0 if (idx == self._hover_idx and idx != self._selected_idx) else 0.0
                cur = float(t.get("hover_alpha", 0.0))
                if abs(cur - target) > 0.01:
                    diff = target - cur
                    nxt = cur + (diff * 0.45 if abs(diff) > 0.08 else diff)
                    t["hover_alpha"] = max(0.0, min(1.0, nxt))
                    changed = True
                    if abs(t["hover_alpha"] - target) > 0.01:
                        needs_more = True

            if changed and self._anim_tab_after is None:
                self._redraw_tabs(snap_pill=False)

            if needs_more:
                self._anim_hover_after = self.after(16, step_hover)

        step_hover()

    def _on_tab_wheel(self, event):
        if not self._tabs or not self.tab_canvas.winfo_exists():
            return
        canvas_w = self.tab_canvas.winfo_width()
        last = self._tabs[-1]
        max_scroll = max(0.0, (last["x"] + last["w"] + 12) - canvas_w)
        if max_scroll <= 0:
            return
        delta = -1 * (event.delta / 120.0) if getattr(event, "delta", 0) else 0
        if delta != 0:
            self._scroll_x = max(0.0, min(max_scroll, self._scroll_x + delta * 40.0))
            self._redraw_tabs(snap_pill=(self._anim_tab_after is None))

    def _on_canvas_configure(self, _event=None):
        self._compute_tab_geometry()
        if 0 <= self._selected_idx < len(self._tabs) and self._anim_tab_after is None:
            sel = self._tabs[self._selected_idx]
            self._pill_x = sel["x"]
            self._pill_w = sel["w"]
        self._redraw_tabs(snap_pill=False)

    def _on_destroy(self, event):
        if event.widget is not self:
            return
        for attr in ("_anim_tab_after", "_anim_page_after", "_anim_hover_after"):
            aid = getattr(self, attr, None)
            if aid is not None:
                try:
                    self.after_cancel(aid)
                except Exception:
                    pass
                setattr(self, attr, None)
        if self._app_ref is not None and hasattr(self._app_ref, "all_notebooks"):
            try:
                if self in self._app_ref.all_notebooks:
                    self._app_ref.all_notebooks.remove(self)
            except Exception:
                pass


# ============================================================
# INTERFACE GRÁFICA TKINTER
# ============================================================

class MonitoramentoApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1340x820")
        self.root.minsize(960, 640)
        self.root.configure(bg="#F4F7FB")

        self.generation = 0
        self.is_running = False
        self.cancel_requested = False
        self.start_time = time.time()

        self.contracts = []
        self.gazettes = []
        self.alerts = []
        self.source_statuses = []

        self.displayed_contracts = []
        self.contract_sort_col = "supplier"
        self.contract_sort_desc = False
        self.contract_headers = {}
        self.servant_sort_col = None
        self.servant_sort_desc = False
        self.ad_sort_col = None
        self.ad_sort_desc = False
        self.servants = []
        self.displayed_servants = []
        self.advertising_expenses = []
        self.displayed_advertising = []
        self.diarias = []
        self.displayed_diarias = []
        self.obras = []
        self.displayed_obras = []
        self.convenios = []
        self.displayed_convenios = []
        self.veiculos = []
        self.displayed_veiculos = []
        self.emendas = []
        self.displayed_emendas = []
        self.emenda_sort_col = "valor"
        self.emenda_sort_desc = True
        self.emendas_headers = {}

        self.diarias_sort_col = "periodo"
        self.diarias_sort_desc = True
        self.diarias_headers = {}

        self.obras_sort_col = "numeroobra"
        self.obras_sort_desc = True
        self.obras_headers = {}

        self.convenios_sort_col = "valor"
        self.convenios_sort_desc = True
        self.convenios_headers = {}

        self.veiculos_sort_col = "codigo"
        self.veiculos_sort_desc = False
        self.veiculos_headers = {}

        self.displayed_alerts = []
        self.alert_sort_col = None
        self.alert_sort_desc = False
        self.alert_headers = {}

        self.displayed_gazettes = []
        self.gazette_sort_col = None
        self.gazette_sort_desc = False
        self.gazette_headers = {}

        self.expenses = []
        self.displayed_expenses = []
        self.expense_sort_col = "date"
        self.expense_sort_desc = True
        self.expense_headers = {}

        # Definir ícone da janela para substituir a pena padrão do Tkinter pelo ícone oficial de Pirapora
        try:
            if os.path.exists(ICO_PATH):
                self.root.iconbitmap(default=ICO_PATH)
        except Exception:
            pass
        try:
            if os.path.exists(PNG_PATH):
                self.app_icon_photo = tk.PhotoImage(file=PNG_PATH)
                self.root.iconphoto(True, self.app_icon_photo)
        except Exception:
            pass

        initialize_database()

        # Variáveis dos Cartões de Indicadores (KPIs)
        self.kpi_contratos_var = tk.StringVar(value="0 Contratos")
        self.kpi_valor_var = tk.StringVar(value="R$ 0,00")
        self.kpi_alertas_var = tk.StringVar(value="0 Alertas")
        self.kpi_orgaos_var = tk.StringVar(value="2 Órgãos (Executivo + Legislativo)")
        self.kpi_atricon_var = tk.StringVar(value="61,15% a 62,80% (Intermediário)")

        # Sistema de Temas (Modo Claro padrão + 3 temas escuros do Lua Cheia dentro de Configurações)
        self.settings = load_app_settings()
        self.current_theme_key = self.settings.get("theme", "modo_claro")
        if self.current_theme_key not in THEMES:
            self.current_theme_key = "modo_claro"
        self.theme = THEMES[self.current_theme_key]

        # Listas de rastreamento de widgets para alternância dinâmica
        self.all_treeviews = []
        self.all_notebooks = []
        self.theme_kpi_cards = []
        self.theme_tab_banners = []
        self.theme_filter_bars = []
        self.theme_text_entries = []

        self.apply_theme_styles()
        self.build_ui()
        self.load_local_data()
        try:
            self.root.report_callback_exception = self._on_tk_callback_exception
        except Exception:
            pass

    def _on_tk_callback_exception(self, exc_type, exc_value, exc_tb):
        """Captura exceções não tratadas da interface Tkinter e exibe log completo copiável."""
        tb_str = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        status_now = self.status_var.get() if hasattr(self, "status_var") else "N/A"
        report = format_diagnostic_report(
            title="Erro Inesperado na Interface",
            error_msg=f"{getattr(exc_type, '__name__', 'Exception')}: {exc_value}",
            tb_text=tb_str,
            context_info=f"Status atual: {status_now}",
        )
        summary = f"Ocorreu uma falha inesperada durante uma ação na interface:\n{exc_value}"
        show_error_log_dialog(self.root, "Erro Inesperado na Interface", summary, report)

    def apply_theme_styles(self):
        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except Exception:
            pass

        th = getattr(self, "theme", THEMES["modo_claro"])

        # Configuração da Treeview (Tabela com visual editorial, espaçoso e neutro)
        self.style.configure(
            "Treeview",
            background=th["tree_bg"],
            foreground=th["tree_fg"],
            fieldbackground=th["tree_bg"],
            rowheight=32,
            font=("Segoe UI", 10),
            borderwidth=0,
        )
        self.style.configure(
            "Treeview.Heading",
            background=th["tree_head_bg"],
            foreground=th["tree_head_fg"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padding=(8, 7),
        )
        self.style.map(
            "Treeview.Heading",
            background=[("active", th["btn_primary_bg"]), ("pressed", th["btn_primary_bg"])],
            foreground=[("active", "#FFFFFF")],
        )
        self.style.map(
            "Treeview",
            background=[("selected", th["tree_sel_bg"])],
            foreground=[("selected", th["tree_sel_fg"])],
        )

        # Configuração do Notebook Mestre (Modelo 3: 4 Grandes Eixos Temáticos)
        self.style.configure(
            "Master.TNotebook",
            background=th["tab_master_bg"],
            borderwidth=0,
        )
        self.style.configure(
            "Master.TNotebook.Tab",
            background=th["tab_master_tab_bg"],
            foreground=th["tab_master_tab_fg"],
            font=("Segoe UI", 10, "bold"),
            padding=[20, 8],
            relief="flat",
        )
        self.style.map(
            "Master.TNotebook.Tab",
            background=[("selected", th["tab_master_tab_sel_bg"]), ("active", "#334155")],
            foreground=[("selected", th["tab_master_tab_sel_fg"]), ("active", "#F8FAFC")],
        )

        # Configuração dos Sub-Notebooks Internos (Abas Secundárias por Eixo)
        self.style.configure(
            "Sub.TNotebook",
            background=th["tab_sub_bg"],
            borderwidth=0,
        )
        self.style.configure(
            "Sub.TNotebook.Tab",
            background=th["tab_sub_tab_bg"],
            foreground=th["tab_sub_tab_fg"],
            font=("Segoe UI", 9, "bold"),
            padding=[14, 6],
            relief="flat",
        )
        self.style.map(
            "Sub.TNotebook.Tab",
            background=[("selected", th["tab_sub_tab_sel_bg"]), ("active", th["card_bg"])],
            foreground=[("selected", th["tab_sub_tab_sel_fg"]), ("active", th["card_value"])],
        )

        # Configuração padrão de fallback para compatibilidade
        self.style.configure(
            "TNotebook",
            background=th["tab_sub_bg"],
            borderwidth=0,
        )
        self.style.configure(
            "TNotebook.Tab",
            background=th["tab_sub_tab_bg"],
            foreground=th["tab_sub_tab_fg"],
            font=("Segoe UI", 9, "bold"),
            padding=[12, 5],
            relief="flat",
        )
        self.style.map(
            "TNotebook.Tab",
            background=[("selected", th["tab_sub_tab_sel_bg"]), ("active", th["card_bg"])],
            foreground=[("selected", th["tab_sub_tab_sel_fg"]), ("active", th["card_value"])],
        )

        # Configuração da Barra de Progresso
        self.style.configure(
            "Horizontal.TProgressbar",
            troughcolor=th["window_bg"],
            background=th["btn_primary_bg"],
            thickness=8,
        )

        # Configuração da Barra de Rolagem
        self.style.configure(
            "TScrollbar",
            background=th["tab_sub_tab_bg"],
            arrowcolor=th["card_title"],
            relief="flat",
            borderwidth=0,
        )

    def _build_themed_header_logo(self, bg_hex, fg_hex="#FFFFFF", size=88):
        """Renderiza o selo S.D.P em alta nitidez combinando com a paleta/tema ativo."""
        cache = getattr(self, "_logo_photo_cache", None)
        if cache is None:
            self._logo_photo_cache = {}
            cache = self._logo_photo_cache
        key = (str(bg_hex).upper(), str(fg_hex).upper(), int(size))
        if key in cache:
            return cache[key]
        try:
            base = 512
            scale = 4
            canvas_sz = base * scale
            img = Image.new("RGBA", (canvas_sz, canvas_sz), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)

            def s(v):
                return int(round(v * scale))

            draw.rounded_rectangle([s(16), s(16), s(496), s(496)], radius=s(24), fill=bg_hex)
            draw.rounded_rectangle([s(40), s(40), s(472), s(472)], radius=s(14), outline=fg_hex, width=s(10))

            x1, y1 = 302 * scale, 300 * scale
            x2, y2 = 392 * scale, 390 * scale
            half_w = (38 * scale) / 2.0
            dx, dy = x2 - x1, y2 - y1
            length = math.hypot(dx, dy)
            ux, uy = dx / length, dy / length
            nx, ny = -uy * half_w, ux * half_w
            draw.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], fill=fg_hex)

            cx, cy, r = s(226), s(224), s(114)
            stroke = s(30)
            draw.ellipse([cx - (r + stroke // 2), cy - (r + stroke // 2), cx + (r + stroke // 2), cy + (r + stroke // 2)], fill=fg_hex)
            draw.ellipse([cx - (r - stroke // 2), cy - (r - stroke // 2), cx + (r - stroke // 2), cy + (r - stroke // 2)], fill=bg_hex)

            draw.rectangle([s(164), s(232), s(192), s(278)], fill=fg_hex)
            draw.rectangle([s(212), s(194), s(240), s(278)], fill=fg_hex)
            draw.rectangle([s(260), s(156), s(288), s(278)], fill=fg_hex)
            draw.rectangle([s(152), s(286), s(300), s(298)], fill=fg_hex)

            resized = img.resize((size, size), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(resized, master=self.root)
            cache[key] = photo
            return photo
        except Exception:
            if os.path.exists(HEADER_FISH_PNG):
                try:
                    photo = tk.PhotoImage(file=HEADER_FISH_PNG, master=self.root)
                    cache[key] = photo
                    return photo
                except Exception:
                    pass
        return None

    def apply_theme(self, theme_key):
        """Aplica dinamicamente um tema (Clean Neutro, Modo Escuro ou Auditoria TCE) em toda a interface."""
        if theme_key not in THEMES:
            return
        self.current_theme_key = theme_key
        self.theme = THEMES[theme_key]
        th = self.theme

        # 1. Atualizar estilos TTK
        self.apply_theme_styles()

        # 2. Re-estilizar janela principal
        if hasattr(self, "root"):
            self.root.configure(bg=th["window_bg"])

        # 3. Re-estilizar Treeviews e Abas Arredondadas (FluidRoundedNotebook)
        for tree in getattr(self, "all_treeviews", []):
            try:
                tree.tag_configure("evenrow", background=th["tree_bg"], foreground=th["tree_fg"])
                tree.tag_configure("oddrow", background=th["tree_odd_bg"], foreground=th["tree_fg"])
            except Exception:
                pass
        for nb_widget in getattr(self, "all_notebooks", []):
            try:
                nb_widget.apply_theme_colors(th)
            except Exception:
                pass

        # 4. Re-estilizar Cabeçalho Principal
        if hasattr(self, "header_frame"):
            self.header_frame.configure(bg=th["header_bg"])
        if hasattr(self, "head_left"):
            self.head_left.configure(bg=th["header_bg"])
        if hasattr(self, "title_box"):
            self.title_box.configure(bg=th["header_bg"])
        if hasattr(self, "lbl_title"):
            self.lbl_title.configure(bg=th["header_bg"], fg=th["header_fg"])
        if hasattr(self, "lbl_subtitle"):
            self.lbl_subtitle.configure(bg=th["header_bg"], fg=th["header_sub_fg"])
        if hasattr(self, "lbl_logo"):
            new_logo = self._build_themed_header_logo(th["header_bg"], th.get("header_fg", "#FFFFFF"), size=88)
            if new_logo is not None:
                self.header_fish_img = new_logo
                self.lbl_logo.configure(image=self.header_fish_img, bg=th["header_bg"])
            else:
                self.lbl_logo.configure(bg=th["header_bg"])
        if hasattr(self, "badge_frame"):
            self.badge_frame.configure(bg=th["badge_bg"])
        if hasattr(self, "lbl_badge"):
            self.lbl_badge.configure(bg=th["badge_bg"], fg=th["badge_fg"])
        if hasattr(self, "btn_theme_toggle"):
            self.btn_theme_toggle.configure(bg=th["badge_bg"], fg=th["badge_fg"])
        if hasattr(self, "btn_palette_toggle"):
            self.btn_palette_toggle.configure(
                text=f"Tema: {THEMES[self.current_theme_key]['name'].split(' (')[0]}",
                bg=th["badge_bg"],
                fg=th["badge_fg"],
            )
        for tkey, tbtn in getattr(self, "theme_quick_buttons", []):
            is_sel = (tkey == self.current_theme_key)
            tbtn.configure(
                bg=th["btn_primary_bg"] if is_sel else th["badge_bg"],
                fg=th["btn_primary_fg"] if is_sel else th["badge_fg"],
                highlightbackground=th["card_border"],
            )
        if hasattr(self, "btn_settings"):
            self.btn_settings.configure(bg=th["badge_bg"], fg=th["badge_fg"])
        if hasattr(self, "btn_summary_drawer"):
            self.btn_summary_drawer.configure(bg=th["badge_bg"], fg=th["badge_fg"])

        # 5. Re-estilizar Faixa Única de Indicadores (Ledger Strip)
        if hasattr(self, "summary_drawer_frame"):
            self.summary_drawer_frame.configure(bg=th["window_bg"])
        if hasattr(self, "kpi_container"):
            self.kpi_container.configure(bg=th["window_bg"])
        if hasattr(self, "kpi_strip"):
            self.kpi_strip.configure(bg=th["card_bg"], highlightbackground=th["card_border"])
        for div in getattr(self, "theme_kpi_dividers", []):
            try:
                div.configure(bg=th["card_border"])
            except Exception:
                pass
        for card, c_inner, lbl_t, lbl_v in getattr(self, "theme_kpi_cards", []):
            try:
                card.configure(bg=th["card_bg"])
                c_inner.configure(bg=th["card_bg"])
                lbl_t.configure(bg=th["card_bg"], fg=th["card_title"])
                lbl_v.configure(bg=th["card_bg"], fg=th["card_value"])
            except Exception:
                pass

        # 6. Re-estilizar Painel de Controle e Filtros
        if hasattr(self, "ctrl_panel"):
            self.ctrl_panel.configure(bg=th["card_bg"], highlightbackground=th["card_border"])
        if hasattr(self, "lbl_ano"):
            self.lbl_ano.configure(bg=th["card_bg"], fg=th["card_value"])
        if hasattr(self, "btn_collect"):
            self.btn_collect.configure(bg=th["btn_primary_bg"], fg=th["btn_primary_fg"], activebackground=th["btn_primary_bg"])
        if hasattr(self, "btn_cancel"):
            self.btn_cancel.configure(bg=th["btn_cancel_bg"], fg=th["btn_cancel_fg"])
        if hasattr(self, "btn_exp_contratos"):
            self.btn_exp_contratos.configure(bg=th["card_bg"], fg=th["card_title"], highlightbackground=th["card_border"])
        if hasattr(self, "btn_exp_contratos_xlsx"):
            self.btn_exp_contratos_xlsx.configure(bg=th["card_bg"], fg=th["card_title"], highlightbackground=th["card_border"])
        if hasattr(self, "btn_exp_contratos_pdf"):
            self.btn_exp_contratos_pdf.configure(bg=th["card_bg"], fg=th["card_title"], highlightbackground=th["card_border"])
        if hasattr(self, "btn_exp_alertas"):
            self.btn_exp_alertas.configure(bg=th["card_bg"], fg=th["card_title"], highlightbackground=th["card_border"])
        if hasattr(self, "btn_busca_fts5"):
            self.btn_busca_fts5.configure(bg=th["btn_primary_bg"], fg=th["btn_primary_fg"])
        if hasattr(self, "btn_auditoria_osint"):
            self.btn_auditoria_osint.configure(bg=th["card_bg"], fg=th["card_value"], highlightbackground=th["card_border"])
        if hasattr(self, "btn_estudio_civico"):
            self.btn_estudio_civico.configure(bg=th["card_bg"], fg=th["card_value"], highlightbackground=th["card_border"])
        if hasattr(self, "progress_frame"):
            self.progress_frame.configure(bg=th["window_bg"])
        if hasattr(self, "status_label"):
            self.status_label.configure(bg=th["window_bg"], fg=th["card_title"])
        if hasattr(self, "timer_label"):
            self.timer_label.configure(bg=th["window_bg"], fg=th["card_title"])
        if hasattr(self, "filter_frame"):
            self.filter_frame.configure(bg=th["card_bg"], highlightbackground=th["card_border"])
        if hasattr(self, "lbl_filtros_tag"):
            self.lbl_filtros_tag.configure(bg=th["card_bg"], fg=th["btn_primary_bg"])
        if hasattr(self, "btn_filtrar_contratos"):
            self.btn_filtrar_contratos.configure(bg=th["btn_primary_bg"], fg=th["btn_primary_fg"])
        if hasattr(self, "btn_limpar_contratos"):
            self.btn_limpar_contratos.configure(bg=th["card_bg"], fg=th["card_title"], highlightbackground=th["card_border"])

        for ent in getattr(self, "theme_text_entries", []):
            try:
                ent.configure(bg=th["window_bg"], fg=th["card_value"], highlightbackground=th["card_border"])
            except Exception:
                pass

        # 7. Re-estilizar Banners de Abas
        for banner, b_title, b_stats in getattr(self, "theme_tab_banners", []):
            try:
                banner.configure(bg=th["banner_bg"])
                if b_title:
                    b_title.configure(bg=th["banner_bg"], fg=th["banner_fg"])
                if b_stats:
                    b_stats.configure(bg=th["banner_bg"], fg=th["banner_sub_fg"])
            except Exception:
                pass

        # 7a. Re-estilizar Barras de Filtro das Abas Secundárias
        for bar_entry in getattr(self, "theme_filter_bars", []):
            try:
                self._style_filter_bar(bar_entry, th)
            except Exception:
                pass

        # 7b. Re-estilizar Painel de Shows & Cidades Similares
        if hasattr(self, "shows_card"):
            try:
                self.shows_card.configure(bg=th["card_bg"], highlightbackground=th["card_border"])
                self.shows_hdr.configure(bg=th["card_bg"])
                self.shows_search_lbl.configure(bg=th["card_bg"], fg=th["card_value"])
                self.shows_summary_lbl.configure(bg=th["card_bg"], fg=th["card_value"])
                self.shows_btn_refresh.configure(bg=th["btn_primary_bg"], fg=th["btn_primary_fg"])
                if hasattr(self, "shows_cmp_bar"):
                    self.shows_cmp_bar.configure(bg=th["card_bg"], highlightbackground=th["card_border"])
                    self.shows_cmp_bar_lbl.configure(bg=th["card_bg"], fg=th["card_value"])
                    self.shows_cmp_hint_lbl.configure(bg=th["card_bg"], fg=th["card_title"])
                if hasattr(self, "shows_all_bar"):
                    self.shows_all_bar.configure(bg=th["card_bg"], highlightbackground=th["card_border"])
                    self.shows_all_bar_lbl.configure(bg=th["card_bg"], fg=th["card_value"])
                    self.shows_all_hint_lbl.configure(bg=th["card_bg"], fg=th["card_title"])
            except Exception:
                pass

        # 8. Re-estilizar Rodapé
        if hasattr(self, "footer"):
            self.footer.configure(bg=th["footer_bg"])
        if hasattr(self, "footer_label"):
            self.footer_label.configure(bg=th["footer_bg"], fg=th["footer_fg"])

        # 9. Salvar configuração persistente
        self.settings["theme"] = theme_key
        save_app_settings(self.settings)

    def _style_filter_bar(self, bar_entry, th=None):
        """Aplica os tokens do tema ativo a uma barra de filtros registrada."""
        th = th or self.theme
        bar_bg = th.get("filter_bar_bg", th["card_bg"])
        bar_border = th.get("filter_bar_border", th["card_border"])
        frame = bar_entry.get("frame")
        if frame:
            frame.configure(
                bg=bar_bg,
                highlightbackground=bar_border,
                highlightcolor=bar_border,
                highlightthickness=1,
                relief="flat",
                bd=0,
            )
        for lbl in bar_entry.get("labels", ()):
            lbl.configure(bg=bar_bg, fg=th["card_value"])
        for ent in bar_entry.get("entries", ()):
            ent.configure(
                bg=th["window_bg"],
                fg=th["card_value"],
                insertbackground=th["card_value"],
                highlightbackground=bar_border,
                highlightcolor=th["btn_primary_bg"],
                highlightthickness=1,
                relief="flat",
                bd=0,
            )
        for btn in bar_entry.get("primary_btns", ()):
            btn.configure(bg=th["btn_primary_bg"], fg=th["btn_primary_fg"], relief="flat", bd=0)
        for btn in bar_entry.get("secondary_btns", ()):
            btn.configure(
                bg=th["card_bg"],
                fg=th["card_title"],
                highlightbackground=th["card_border"],
                highlightthickness=1,
                relief="flat",
                bd=0,
            )

    def _register_filter_bar(self, frame, labels=(), entries=(), primary_btns=(), secondary_btns=()):
        """Registra uma barra de filtro para estilização imediata e em futuras trocas de tema."""
        bar_entry = {
            "frame": frame,
            "labels": list(labels),
            "entries": list(entries),
            "primary_btns": list(primary_btns),
            "secondary_btns": list(secondary_btns),
        }
        self.theme_filter_bars.append(bar_entry)
        self._style_filter_bar(bar_entry, self.theme)
        return bar_entry

    def toggle_summary_drawer(self, show=None):
        """Exibe ou oculta o quadro de amostragem, resumo e controles para liberar espaço visual."""
        if not hasattr(self, "summary_drawer_frame"):
            return
        target = (not getattr(self, "summary_drawer_visible", False)) if show is None else bool(show)
        self.summary_drawer_visible = target
        if target:
            anchor_widget = None
            for cand in (getattr(self, "filter_frame", None), getattr(self, "notebook", None)):
                if cand is not None:
                    try:
                        if cand.winfo_manager() == "pack":
                            anchor_widget = cand
                            break
                    except Exception:
                        pass
            if anchor_widget is not None:
                self.summary_drawer_frame.pack(fill="x", before=anchor_widget)
            else:
                self.summary_drawer_frame.pack(fill="x")
            if hasattr(self, "btn_summary_drawer"):
                self.btn_summary_drawer.configure(text="Ocultar Resumo")
        else:
            self.summary_drawer_frame.pack_forget()
            if hasattr(self, "btn_summary_drawer"):
                self.btn_summary_drawer.configure(text="Resumo e Controles")

    def toggle_dark_mode(self):
        """Mantido por compatibilidade: avança para o próximo tema do Lua Cheia."""
        self.toggle_palette()

    def toggle_palette(self):
        """Cicla entre Modo Claro e os 3 temas escuros do Lua Cheia."""
        order = ("modo_claro", "azul_cariano", "azul_lunar", "dark_miami")
        cur = self.current_theme_key if self.current_theme_key in order else "modo_claro"
        nxt = order[(order.index(cur) + 1) % len(order)]
        self.apply_theme(nxt)

    def open_global_fts5_search(self):
        """Abre modal de Busca Global Instantânea (SQLite FTS5 / BM25)."""
        try:
            import ui_intel_modals
            ui_intel_modals.open_global_fts5_modal(self)
        except Exception as exc:
            messagebox.showerror("Busca FTS5", f"Não foi possível abrir a Busca Global FTS5:\n{exc}")

    def open_osint_audit_panel(self):
        """Abre modal de Auditoria OSINT Brasil (CNPJ/QSA, IPCA e sinais)."""
        try:
            import ui_intel_modals
            ui_intel_modals.open_osint_audit_modal(self)
        except Exception as exc:
            messagebox.showerror("Auditoria OSINT", f"Não foi possível abrir o painel OSINT:\n{exc}")

    def generate_civic_studio_reel(self):
        """Abre seletor de estética (Casino Editorial, Blob Tracking, 1-bit Dither) e gera boletim 9:16 HTML5."""
        try:
            import civic_studio
            selected_year = self.year_var.get() if hasattr(self, "year_var") else None
            if selected_year == ALL_YEARS:
                selected_year = None

            th = self.theme
            dlg = tk.Toplevel(self.root)
            dlg.title("Estúdio Cívico 9:16 — Escolha a Estética")
            dlg.geometry("460x290")
            dlg.resizable(False, False)
            dlg.grab_set()
            dlg.configure(bg=th["window_bg"])

            hdr = tk.Frame(dlg, bg=th["header_bg"], padx=16, pady=10)
            hdr.pack(fill="x")
            tk.Label(hdr, text="ESTÚDIO CÍVICO 9:16 (HYPERFRAMES)", bg=th["header_bg"], fg=th["header_fg"], font=("Segoe UI", 11, "bold")).pack(anchor="w")
            tk.Label(hdr, text="Selecione a direção de arte para o boletim vertical:", bg=th["header_bg"], fg=th["header_sub_fg"], font=("Segoe UI", 8)).pack(anchor="w")

            style_var = tk.StringVar(value="casino_editorial")
            body = tk.Frame(dlg, bg=th["window_bg"], padx=16, pady=12)
            body.pack(fill="both", expand=True)

            options = [
                ("casino_editorial", "Casino Verde & Latão (Editorial)", "Frame in a Frame fosco, papel 7527 U e latão escovado."),
                ("blob_tracking", "Blob Tracking (Visão Computacional)", "Caixas delimitadoras, coordenadas de auditoria e linhas conectoras."),
                ("dither_1bit", "1-bit Dither (Editorial P&B)", "Retícula binária monocromática de altíssimo contraste."),
            ]
            for key, title, desc in options:
                row = tk.Frame(body, bg=th["card_bg"], padx=10, pady=6, highlightbackground=th["card_border"], highlightthickness=1)
                row.pack(fill="x", pady=4)
                tk.Radiobutton(
                    row, text=title, variable=style_var, value=key,
                    bg=th["card_bg"], fg=th["card_value"], selectcolor=th["card_bg"],
                    activebackground=th["card_bg"], font=("Segoe UI", 9, "bold"),
                ).pack(anchor="w")
                tk.Label(row, text=desc, bg=th["card_bg"], fg=th["card_title"], font=("Segoe UI", 8)).pack(anchor="w", padx=(22, 0))

            def _run():
                chosen = style_var.get()
                dlg.destroy()
                conn = db_connection()
                try:
                    out_dir = Path(os.path.dirname(os.path.abspath(__file__))) / "boletins_civicos"
                    res = civic_studio.export_civic_bulletin(conn, out_dir, year=selected_year, style=chosen)
                finally:
                    conn.close()
                html_path = res["html_path"]
                webbrowser.open(Path(html_path).as_uri())
                messagebox.showinfo(
                    "Estúdio Cívico (9:16)",
                    f"Boletim Cívico 9:16 ({chosen}) gerado e aberto no navegador:\n{html_path}\n\n"
                    f"Para renderizar em vídeo MP4 (HyperFrames):\n{res['hyperframes_hint']}",
                )

            btns = tk.Frame(dlg, bg=th["window_bg"], padx=16, pady=8)
            btns.pack(fill="x")
            tk.Button(btns, text="Gerar Boletim 9:16", command=_run, bg=th["btn_primary_bg"], fg=th["btn_primary_fg"], font=("Segoe UI", 9, "bold"), relief="flat", padx=14, pady=6, cursor="hand2").pack(side="right")
            tk.Button(btns, text="Cancelar", command=dlg.destroy, bg=th["btn_cancel_bg"], fg=th["btn_cancel_fg"], font=("Segoe UI", 9), relief="flat", padx=12, pady=6, cursor="hand2").pack(side="right", padx=(0, 8))
        except Exception as exc:
            messagebox.showerror("Estúdio Cívico", f"Não foi possível gerar o boletim cívico:\n{exc}")

    def open_settings_modal(self):
        """Abre janela de configurações e seleção de temas visuais com rolagem e rodapé fixo."""
        win = tk.Toplevel(self.root)
        win.title("Configurações & Temas Visuais")
        win.geometry("620x520")
        win.minsize(520, 400)
        win.grab_set()
        th = self.theme

        win.configure(bg=th["window_bg"])

        # Cabeçalho fixo no topo
        header = tk.Frame(win, bg=th["header_bg"], padx=18, pady=12)
        header.pack(side="top", fill="x")
        tk.Label(
            header,
            text="CONFIGURAÇÕES & TEMAS VISUAIS",
            bg=th["header_bg"],
            fg=th["header_fg"],
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")
        tk.Label(
            header,
            text="Escolha a paleta que melhor descansa suas vistas. Clique em qualquer cartão para selecionar ou dê duplo clique para aplicar.",
            bg=th["header_bg"],
            fg=th["header_sub_fg"],
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 0))

        sel_theme_var = tk.StringVar(value=self.current_theme_key)

        def on_apply(_ev=None):
            chosen = sel_theme_var.get()
            self.apply_theme(chosen)
            win.destroy()

        # Rodapé fixo ANTES da área rolável para os botões nunca ficarem cortados
        btn_bar = tk.Frame(
            win,
            bg=th["card_bg"],
            highlightbackground=th["card_border"],
            highlightthickness=1,
            padx=18,
            pady=10,
        )
        btn_bar.pack(side="bottom", fill="x")

        tk.Button(
            btn_bar,
            text="Cancelar",
            command=win.destroy,
            bg=th["btn_cancel_bg"],
            fg=th["btn_cancel_fg"],
            font=("Segoe UI", 9),
            relief="flat",
            padx=14,
            pady=5,
            cursor="hand2",
        ).pack(side="right", padx=6)

        tk.Button(
            btn_bar,
            text="Salvar & Aplicar Tema",
            command=on_apply,
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=16,
            pady=5,
            cursor="hand2",
        ).pack(side="right")

        # Área central rolável com barra vertical e suporte à rodinha do mouse
        scroll_wrap = tk.Frame(win, bg=th["window_bg"])
        scroll_wrap.pack(side="top", fill="both", expand=True, padx=14, pady=(10, 8))

        canvas = tk.Canvas(scroll_wrap, bg=th["window_bg"], highlightthickness=0, bd=0)
        vbar = ttk.Scrollbar(scroll_wrap, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)
        vbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        content = tk.Frame(canvas, bg=th["window_bg"], padx=6, pady=4)
        content_win_id = canvas.create_window((0, 0), window=content, anchor="nw")

        tk.Label(
            content,
            text="Selecione o Tema do Aplicativo:",
            bg=th["window_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        for key, item in THEMES.items():
            card = tk.Frame(
                content,
                bg=th["card_bg"],
                padx=12,
                pady=9,
                relief="solid",
                bd=1,
                highlightbackground=th["card_border"],
                cursor="hand2",
            )
            card.pack(fill="x", pady=4)

            rb = tk.Radiobutton(
                card,
                text=item["name"],
                value=key,
                variable=sel_theme_var,
                bg=th["card_bg"],
                fg=th["card_value"],
                selectcolor=th["window_bg"],
                activebackground=th["card_bg"],
                activeforeground=th["card_value"],
                font=("Segoe UI", 10, "bold"),
                anchor="w",
                cursor="hand2",
            )
            rb.pack(anchor="w", fill="x")

            lbl_desc = tk.Label(
                card,
                text=item["desc"],
                bg=th["card_bg"],
                fg=th["card_title"],
                font=("Segoe UI", 8),
                wraplength=510,
                justify="left",
                cursor="hand2",
            )
            lbl_desc.pack(anchor="w", padx=(24, 0), pady=(2, 0))

            for w in (card, lbl_desc):
                w.bind("<Button-1>", lambda _e, k=key: sel_theme_var.set(k))
            for w in (card, rb, lbl_desc):
                w.bind("<Double-Button-1>", lambda _e, k=key: (sel_theme_var.set(k), on_apply()))

        def _sync_scrollregion(_event=None):
            try:
                canvas.configure(scrollregion=canvas.bbox("all"))
            except Exception:
                pass

        def _sync_canvas_width(event):
            try:
                canvas.itemconfigure(content_win_id, width=max(event.width - 4, 300))
            except Exception:
                pass

        def _on_mousewheel(event):
            try:
                delta = int(-1 * (event.delta / 120)) if getattr(event, "delta", 0) else 0
                if delta:
                    canvas.yview_scroll(delta, "units")
            except Exception:
                pass

        content.bind("<Configure>", _sync_scrollregion)
        canvas.bind("<Configure>", _sync_canvas_width)
        win.bind("<MouseWheel>", _on_mousewheel)
        win.after(20, _sync_scrollregion)

        # Guardar referências para inspeção/testes
        win._settings_canvas = canvas
        win._settings_vbar = vbar
        win._settings_theme_var = sel_theme_var

    def build_ui(self):
        th = self.theme
        self.root.configure(bg=th["window_bg"])

        # 1. Cabeçalho Principal (Moderno, Neutro e Elegante)
        self.header_frame = tk.Frame(self.root, bg=th["header_bg"], padx=20, pady=10)
        self.header_frame.pack(fill="x")

        self.head_left = tk.Frame(self.header_frame, bg=th["header_bg"])
        self.head_left.pack(side="left", fill="y")

        # Selo oficial S.D.P dinâmico acompanhando a paleta ativa (Azul ou Preto)
        try:
            self.header_fish_img = self._build_themed_header_logo(th["header_bg"], th.get("header_fg", "#FFFFFF"), size=88)
            if self.header_fish_img is not None:
                self.lbl_logo = tk.Label(self.head_left, image=self.header_fish_img, bg=th["header_bg"])
                self.lbl_logo.pack(side="left", padx=(0, 12))
            else:
                self.lbl_logo = tk.Label(self.head_left, text="S.D.P", font=("Bahnschrift SemiCondensed", 14, "bold"), bg=th["badge_bg"], fg=th["header_fg"], padx=8, pady=4)
                self.lbl_logo.pack(side="left", padx=(0, 12))
        except Exception:
            self.lbl_logo = tk.Label(self.head_left, text="S.D.P", font=("Bahnschrift SemiCondensed", 14, "bold"), bg=th["badge_bg"], fg=th["header_fg"], padx=8, pady=4)
            self.lbl_logo.pack(side="left", padx=(0, 12))

        self.title_box = tk.Frame(self.head_left, bg=th["header_bg"])
        self.title_box.pack(side="left", fill="y")

        self.lbl_title = tk.Label(
            self.title_box,
            text="S . D . P  —  SEGUINDO DINHEIRO PÚBLICO",
            bg=th["header_bg"],
            fg=th["header_fg"],
            font=("Bahnschrift SemiCondensed", 16, "bold"),
        )
        self.lbl_title.pack(anchor="w")

        self.lbl_subtitle = tk.Label(
            self.title_box,
            text=f"{CITY_NAME}/{CITY_UF} • {CITY_SUBTITULO}",
            bg=th["header_bg"],
            fg=th["header_sub_fg"],
            font=("Segoe UI", 9),
        )
        self.lbl_subtitle.pack(anchor="w", pady=(2, 0))

        # Controles do Topo (Direita): Indicador discreto + Configurações e Tema Rápido
        self.badge_frame = tk.Frame(self.header_frame, bg=th["badge_bg"], padx=10, pady=5)
        self.badge_frame.pack(side="right", padx=4)
        self.lbl_badge = tk.Label(
            self.badge_frame,
            text="Base Local",
            bg=th["badge_bg"],
            fg=th["badge_fg"],
            font=("Segoe UI", 9),
        )
        self.lbl_badge.pack()

        # Botão Configurações & Temas
        self.btn_settings = tk.Button(
            self.header_frame,
            text="Configurações e Temas",
            command=self.open_settings_modal,
            bg=th["badge_bg"],
            fg=th["badge_fg"],
            activebackground=th["header_bg"],
            activeforeground="#FFFFFF",
            font=("Segoe UI", 9),
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
        )
        self.btn_settings.pack(side="right", padx=6)

        # Seleção de cores fica apenas dentro de "Configurações e Temas" (sem poluir o cabeçalho inicial)
        self.theme_quick_buttons = []

        # Botão para abrir/recolher o quadro de amostragem, resumo e controles (oculto por padrão)
        self.btn_summary_drawer = tk.Button(
            self.header_frame,
            text="Resumo e Controles",
            command=self.toggle_summary_drawer,
            bg=th["badge_bg"],
            fg=th["badge_fg"],
            activebackground=th["header_bg"],
            activeforeground="#FFFFFF",
            font=("Segoe UI", 9),
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
        )
        self.btn_summary_drawer.pack(side="right", padx=4)

        # Quadro recolhível de amostragem, resumo e controles (inicia oculto para ampliar a área das tabelas)
        self.summary_drawer_frame = tk.Frame(self.root, bg=th["window_bg"])
        self.summary_drawer_visible = False

        # 2. Faixa Única de Indicadores (Ledger Strip sem listras arco-íris)
        self.kpi_container = tk.Frame(self.summary_drawer_frame, bg=th["window_bg"], padx=12, pady=6)
        self.kpi_container.pack(fill="x")

        self.kpi_strip = tk.Frame(
            self.kpi_container,
            bg=th["card_bg"],
            relief="flat",
            bd=0,
            highlightbackground=th["card_border"],
            highlightthickness=2,
        )
        self.kpi_strip.pack(fill="x")
        self.theme_kpi_dividers = []

        kpi_defs = [
            ("CONTRATOS NA BASE", self.kpi_contratos_var),
            ("VALOR NA AMOSTRA", self.kpi_valor_var),
            ("SINAIS DE ATENÇÃO", self.kpi_alertas_var),
            ("ÓRGÃOS AUDITADOS", self.kpi_orgaos_var),
            ("ÍNDICE ATRICON", self.kpi_atricon_var),
        ]

        for idx_k, (lbl, var) in enumerate(kpi_defs):
            if idx_k > 0:
                div = tk.Frame(self.kpi_strip, bg=th["card_border"], width=1)
                div.pack(side="left", fill="y", pady=8)
                self.theme_kpi_dividers.append(div)

            card = tk.Frame(self.kpi_strip, bg=th["card_bg"], bd=0)
            card.pack(side="left", fill="both", expand=True)

            c_inner = tk.Frame(card, bg=th["card_bg"], padx=16, pady=10)
            c_inner.pack(side="left", fill="both", expand=True)

            lbl_t = tk.Label(c_inner, text=lbl, bg=th["card_bg"], fg=th["card_title"], font=("Segoe UI", 8, "bold"))
            lbl_t.pack(anchor="w")
            lbl_v = tk.Label(c_inner, textvariable=var, bg=th["card_bg"], fg=th["card_value"], font=("Bahnschrift SemiCondensed", 14, "bold"))
            lbl_v.pack(anchor="w", pady=(3, 0))

            self.theme_kpi_cards.append((card, c_inner, lbl_t, lbl_v))

        # 3. Painel de Controle e Coleta
        self.ctrl_panel = tk.Frame(self.summary_drawer_frame, bg=th["card_bg"], padx=16, pady=8, relief="flat", bd=0, highlightbackground=th["card_border"], highlightthickness=2)
        self.ctrl_panel.pack(fill="x", padx=12, pady=(4, 6))

        # Seletor de Período
        self.lbl_ano = tk.Label(self.ctrl_panel, text="Ano base:", bg=th["card_bg"], font=("Segoe UI", 10, "bold"), fg=th["card_value"])
        self.lbl_ano.pack(side="left", padx=(0, 6))
        
        years_list = [str(y) for y in range(CURRENT_YEAR, max(PNCP_FIRST_YEAR - 1, CURRENT_YEAR - 6), -1)]
        years_list.append(ALL_YEARS)

        self.year_combo = ttk.Combobox(self.ctrl_panel, values=years_list, state="readonly", width=14, font=("Segoe UI", 10))
        self.year_combo.set(str(CURRENT_YEAR))
        self.year_combo.pack(side="left", padx=(0, 14))

        # Botão Coletar
        self.btn_collect = tk.Button(
            self.ctrl_panel,
            text="COLETAR E ATUALIZAR DADOS",
            command=self.start_collection,
            bg=th["btn_primary_bg"],
            activebackground=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            font=("Bahnschrift SemiCondensed", 10, "bold"),
            relief="solid",
            bd=2,
            padx=14,
            pady=4,
            cursor="hand2",
        )
        self.btn_collect.pack(side="left", padx=4)

        # Botão Cancelar
        self.btn_cancel = tk.Button(
            self.ctrl_panel,
            text="Cancelar",
            command=self.request_cancel,
            bg=th["btn_cancel_bg"],
            activebackground=th["btn_cancel_bg"],
            fg=th["btn_cancel_fg"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=10,
            pady=4,
            state="disabled",
            cursor="hand2",
        )
        self.btn_cancel.pack(side="left", padx=4)

        # Botões de Exportação (CSV, XLSX e PDF)
        self.btn_exp_contratos = tk.Button(
            self.ctrl_panel,
            text="Contratos CSV",
            command=lambda: export_csv(self.get_filtered_contracts(), self.root, "contratos_pirapora.csv"),
            bg=th["card_bg"],
            fg=th["card_title"],
            activebackground=th["window_bg"],
            font=("Segoe UI", 8, "bold"),
            relief="solid",
            bd=1,
            highlightbackground=th["card_border"],
            padx=6,
            pady=3,
            cursor="hand2",
        )
        self.btn_exp_contratos.pack(side="right", padx=2)

        self.btn_exp_contratos_xlsx = tk.Button(
            self.ctrl_panel,
            text="XLSX",
            command=lambda: export_xlsx(
                self.get_filtered_contracts(),
                self.root,
                "contratos_pirapora.xlsx",
                title="Contratos Públicos de Pirapora/MG",
                columns=CONTRACTS_EXPORT_COLUMNS,
            ),
            bg=th["card_bg"],
            fg=th["card_title"],
            activebackground=th["window_bg"],
            font=("Segoe UI", 8, "bold"),
            relief="solid",
            bd=1,
            highlightbackground=th["card_border"],
            padx=6,
            pady=3,
            cursor="hand2",
        )
        self.btn_exp_contratos_xlsx.pack(side="right", padx=2)

        self.btn_exp_contratos_pdf = tk.Button(
            self.ctrl_panel,
            text="PDF",
            command=lambda: export_pdf(
                self.get_filtered_contracts(),
                self.root,
                "contratos_pirapora.pdf",
                title="Contratos Públicos de Pirapora/MG",
                columns=CONTRACTS_EXPORT_COLUMNS,
            ),
            bg=th["card_bg"],
            fg=th["card_title"],
            activebackground=th["window_bg"],
            font=("Segoe UI", 8, "bold"),
            relief="solid",
            bd=1,
            highlightbackground=th["card_border"],
            padx=6,
            pady=3,
            cursor="hand2",
        )
        self.btn_exp_contratos_pdf.pack(side="right", padx=2)

        self.btn_exp_alertas = tk.Button(
            self.ctrl_panel,
            text="Alertas CSV",
            command=lambda: export_csv(self.alerts, self.root, "sinais_conferencia_pirapora.csv"),
            bg=th["card_bg"],
            fg=th["card_title"],
            activebackground=th["window_bg"],
            font=("Segoe UI", 8, "bold"),
            relief="solid",
            bd=1,
            highlightbackground=th["card_border"],
            padx=6,
            pady=3,
            cursor="hand2",
        )
        self.btn_exp_alertas.pack(side="right", padx=2)

        sep_ctrl = tk.Frame(self.ctrl_panel, bg=th["card_border"], width=1)
        sep_ctrl.pack(side="right", fill="y", padx=8, pady=2)
        self.theme_kpi_dividers.append(sep_ctrl)

        self.btn_auditoria_osint = tk.Button(
            self.ctrl_panel,
            text="OSINT BR",
            command=self.open_osint_audit_panel,
            bg=th["card_bg"],
            fg=th["card_value"],
            activebackground=th["window_bg"],
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=th["card_border"],
            padx=6,
            pady=3,
            cursor="hand2",
        )
        self.btn_auditoria_osint.pack(side="right", padx=2)

        self.btn_estudio_civico = tk.Button(
            self.ctrl_panel,
            text="Estúdio Cívico",
            command=self.generate_civic_studio_reel,
            bg=th["card_bg"],
            fg=th["card_value"],
            activebackground=th["window_bg"],
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=th["card_border"],
            padx=6,
            pady=3,
            cursor="hand2",
        )
        self.btn_estudio_civico.pack(side="right", padx=2)

        self.btn_busca_fts5 = tk.Button(
            self.ctrl_panel,
            text="BUSCA GLOBAL",
            command=self.open_global_fts5_search,
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            activebackground=th["btn_primary_bg"],
            font=("Bahnschrift SemiCondensed", 9, "bold"),
            relief="solid",
            bd=2,
            padx=8,
            pady=3,
            cursor="hand2",
        )
        self.btn_busca_fts5.pack(side="right", padx=2)

        # Barra de Progresso e Tempo de Carregamento
        self.progress_frame = tk.Frame(self.summary_drawer_frame, bg=th["window_bg"], padx=12, pady=2)
        self.progress_frame.pack(fill="x", pady=(2, 4))

        self.status_var = tk.StringVar(value="Pronto para consulta. Dados do banco local carregados.")
        self.status_label = tk.Label(
            self.progress_frame,
            textvariable=self.status_var,
            bg=th["window_bg"],
            fg=th["card_title"],
            anchor="w",
            font=("Segoe UI", 9, "italic"),
        )
        self.status_label.pack(side="left", fill="x", expand=True)

        self.timer_var = tk.StringVar(value="Tempo: 0.0s")
        self.timer_label = tk.Label(
            self.progress_frame,
            textvariable=self.timer_var,
            bg=th["window_bg"],
            fg=th["card_title"],
            font=("Segoe UI", 9, "bold"),
            anchor="e",
        )
        self.timer_label.pack(side="right", padx=(8, 4))

        self.progress_bar = ttk.Progressbar(
            self.summary_drawer_frame,
            orient="horizontal",
            mode="determinate",
            maximum=100,
            value=0,
        )
        self.progress_bar.pack(fill="x", padx=12, pady=(0, 6))

        # 4. Barra de Filtros Locais (Cores Neutras e Claras)
        self.filter_frame = tk.Frame(self.root, bg=th["card_bg"], padx=12, pady=6, relief="solid", bd=1, highlightbackground=th["card_border"], highlightthickness=1)
        self.filter_frame.pack(fill="x", padx=12, pady=(0, 6))

        self.lbl_filtros_tag = tk.Label(self.filter_frame, text="Filtros:", bg=th["card_bg"], font=("Segoe UI", 9, "bold"), fg=th["btn_primary_bg"])
        self.lbl_filtros_tag.pack(side="left", padx=(0, 8))

        # Fornecedor
        tk.Label(self.filter_frame, text="Fornecedor:", bg=th["card_bg"], font=("Segoe UI", 9), fg=th["card_value"]).pack(side="left", padx=(2, 2))
        self.filtro_fornecedor = tk.Entry(self.filter_frame, width=13, font=("Segoe UI", 9), bg=th["window_bg"], fg=th["card_value"], relief="solid", bd=1, highlightbackground=th["card_border"])
        self.filtro_fornecedor.pack(side="left", padx=(0, 6))
        self.filtro_fornecedor.bind("<KeyRelease>", lambda e: self.apply_filters())
        self.filtro_fornecedor.bind("<Return>", lambda e: self.apply_filters())

        # CNPJ
        tk.Label(self.filter_frame, text="CNPJ:", bg=th["card_bg"], font=("Segoe UI", 9), fg=th["card_value"]).pack(side="left", padx=(2, 2))
        self.filtro_cnpj = tk.Entry(self.filter_frame, width=11, font=("Segoe UI", 9), bg=th["window_bg"], fg=th["card_value"], relief="solid", bd=1, highlightbackground=th["card_border"])
        self.filtro_cnpj.pack(side="left", padx=(0, 6))
        self.filtro_cnpj.bind("<KeyRelease>", lambda e: self.apply_filters())
        self.filtro_cnpj.bind("<Return>", lambda e: self.apply_filters())

        # Modalidade
        tk.Label(self.filter_frame, text="Modalidade:", bg=th["card_bg"], font=("Segoe UI", 9), fg=th["card_value"]).pack(side="left", padx=(2, 2))
        self.filtro_modalidade = ttk.Combobox(
            self.filter_frame,
            values=["Todas", "Pregão Eletrônico", "Dispensa", "Inexigibilidade", "Concorrência", "Contrato Inicial"],
            width=13,
            state="readonly",
            font=("Segoe UI", 9),
        )
        self.filtro_modalidade.set("Todas")
        self.filtro_modalidade.pack(side="left", padx=(0, 6))
        self.filtro_modalidade.bind("<<ComboboxSelected>>", lambda e: self.apply_filters())

        # Situação
        tk.Label(self.filter_frame, text="Situação:", bg=th["card_bg"], font=("Segoe UI", 9), fg=th["card_value"]).pack(side="left", padx=(2, 2))
        self.filtro_situacao = ttk.Combobox(
            self.filter_frame,
            values=["Todas", "Homologado", "Ativo", "Encerrado", "Vigente"],
            width=10,
            state="readonly",
            font=("Segoe UI", 9),
        )
        self.filtro_situacao.set("Todas")
        self.filtro_situacao.pack(side="left", padx=(0, 6))
        self.filtro_situacao.bind("<<ComboboxSelected>>", lambda e: self.apply_filters())

        # Objeto
        tk.Label(self.filter_frame, text="Objeto:", bg=th["card_bg"], font=("Segoe UI", 9), fg=th["card_value"]).pack(side="left", padx=(2, 2))
        self.filtro_objeto = tk.Entry(self.filter_frame, width=13, font=("Segoe UI", 9), bg=th["window_bg"], fg=th["card_value"], relief="solid", bd=1, highlightbackground=th["card_border"])
        self.filtro_objeto.pack(side="left", padx=(0, 6))
        self.filtro_objeto.bind("<KeyRelease>", lambda e: self.apply_filters())
        self.filtro_objeto.bind("<Return>", lambda e: self.apply_filters())

        self.theme_text_entries.extend([self.filtro_fornecedor, self.filtro_cnpj, self.filtro_objeto])

        self.btn_filtrar_contratos = tk.Button(
            self.filter_frame,
            text="Filtrar",
            command=self.apply_filters,
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            padx=10,
            pady=2,
            cursor="hand2",
        )
        self.btn_filtrar_contratos.pack(side="left", padx=4)

        self.btn_limpar_contratos = tk.Button(
            self.filter_frame,
            text="Limpar",
            command=self.clear_filters,
            bg=th["card_bg"],
            fg=th["card_title"],
            font=("Segoe UI", 8),
            relief="solid",
            bd=1,
            highlightbackground=th["card_border"],
            padx=8,
            pady=2,
            cursor="hand2",
        )
        self.btn_limpar_contratos.pack(side="left", padx=4)

        self.filter_count_var = tk.StringVar(value="")
        tk.Label(
            self.filter_frame,
            textvariable=self.filter_count_var,
            bg=th["card_bg"],
            fg=th["btn_primary_bg"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right", padx=6)

        # 4. Notebook Mestre com 5 Grandes Eixos Temáticos (Abas Arredondadas & Fluídas)
        self.notebook = FluidRoundedNotebook(self.root, style="Master.TNotebook", theme=self.theme, app_ref=self)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        # EIXO 1: GESTÃO & ATOS OFICIAIS
        self.tab_eixo_gestao = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_eixo_gestao, text="  Gestão & Atos Oficiais  ")
        self.nb_gestao = FluidRoundedNotebook(self.tab_eixo_gestao, style="Sub.TNotebook", theme=self.theme, app_ref=self)
        self.nb_gestao.pack(fill="both", expand=True, padx=4, pady=4)

        self.tab_prefeitura = ttk.Frame(self.nb_gestao)
        self.tab_camara = ttk.Frame(self.nb_gestao)
        self.tab_diarios = ttk.Frame(self.nb_gestao)
        self.nb_gestao.add(self.tab_prefeitura, text="  Prefeitura (Executivo)  ")
        self.nb_gestao.add(self.tab_camara, text="  Câmara (Legislativo)  ")
        self.nb_gestao.add(self.tab_diarios, text="  Diários Oficiais  ")

        # EIXO 2: PESSOAL & VIAGENS
        self.tab_eixo_pessoal = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_eixo_pessoal, text="  Pessoal & Viagens  ")
        self.nb_pessoal = FluidRoundedNotebook(self.tab_eixo_pessoal, style="Sub.TNotebook", theme=self.theme, app_ref=self)
        self.nb_pessoal.pack(fill="both", expand=True, padx=4, pady=4)

        self.tab_servidores = ttk.Frame(self.nb_pessoal)
        self.tab_diarias = ttk.Frame(self.nb_pessoal)
        self.nb_pessoal.add(self.tab_servidores, text="  Servidores & Folha  ")
        self.nb_pessoal.add(self.tab_diarias, text="  Diárias & Viagens  ")

        # EIXO 3: FINANÇAS & RASTREAMENTO
        self.tab_eixo_financas = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_eixo_financas, text="  Finanças & Contratos  ")
        self.nb_financas = FluidRoundedNotebook(self.tab_eixo_financas, style="Sub.TNotebook", theme=self.theme, app_ref=self)
        self.nb_financas.pack(fill="both", expand=True, padx=4, pady=4)

        self.tab_publicidade = ttk.Frame(self.nb_financas)
        self.tab_despesas = ttk.Frame(self.nb_financas)
        self.tab_obras_convenios = ttk.Frame(self.nb_financas)
        self.tab_veiculos = ttk.Frame(self.nb_financas)
        self.tab_midia = self.tab_publicidade

        self.nb_financas.add(self.tab_publicidade, text="  Publicidade & Mídia  ")
        self.nb_financas.add(self.tab_despesas, text="  Empenhos & Despesas  ")
        self.nb_financas.add(self.tab_obras_convenios, text="  Obras & Convênios  ")
        self.nb_financas.add(self.tab_veiculos, text="  Frota de Veículos  ")

        # EIXO 4: EMENDAS IMPOSITIVAS & TRANSFEREGOV
        self.tab_eixo_emendas = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_eixo_emendas, text="  Emendas & TransfereGov  ")
        self.nb_emendas = FluidRoundedNotebook(self.tab_eixo_emendas, style="Sub.TNotebook", theme=self.theme, app_ref=self)
        self.nb_emendas.pack(fill="both", expand=True, padx=4, pady=4)

        self.tab_emendas_todas = ttk.Frame(self.nb_emendas)
        self.tab_emendas_municipais = ttk.Frame(self.nb_emendas)
        self.tab_emendas_estaduais = ttk.Frame(self.nb_emendas)
        self.tab_emendas_federais = ttk.Frame(self.nb_emendas)
        self.nb_emendas.add(self.tab_emendas_todas, text="  Todas as Emendas  ")
        self.nb_emendas.add(self.tab_emendas_municipais, text="  Municipais (Vereadores)  ")
        self.nb_emendas.add(self.tab_emendas_estaduais, text="  Estaduais (MG)  ")
        self.nb_emendas.add(self.tab_emendas_federais, text="  Federais & Pix  ")
        self.tab_emendas = self.tab_emendas_todas

        # GUIA DEDICADA: IMPOSTÔMETRO & DESTINO DOS IMPOSTOS
        self.tab_impostometro = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_impostometro, text="  Impostômetro & Destino  ")

        # GUIA DEDICADA: SHOWS & CIDADES SIMILARES
        self.tab_shows = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_shows, text="  Shows & Cidades Similares  ")

        # EIXO 5: AUDITORIA & CONTROLE
        self.tab_eixo_auditoria = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_eixo_auditoria, text="  Auditoria & Fontes  ")
        self.nb_auditoria = FluidRoundedNotebook(self.tab_eixo_auditoria, style="Sub.TNotebook", theme=self.theme, app_ref=self)
        self.nb_auditoria.pack(fill="both", expand=True, padx=4, pady=4)

        self.tab_alertas = ttk.Frame(self.nb_auditoria)
        self.tab_fontes = ttk.Frame(self.nb_auditoria)
        self.nb_auditoria.add(self.tab_alertas, text="  Sinais de Atenção  ")
        self.nb_auditoria.add(self.tab_fontes, text="  Fontes & ATRICON  ")

        # Compatibilidade inteligente: interceptar select() para navegar entre eixos automaticamente
        orig_select = self.notebook.select
        def safe_notebook_select(tab_id=None):
            if tab_id is None:
                return orig_select()
            tab_mapping = {
                getattr(self, "tab_prefeitura", None): (getattr(self, "tab_eixo_gestao", None), getattr(self, "nb_gestao", None)),
                getattr(self, "tab_camara", None): (getattr(self, "tab_eixo_gestao", None), getattr(self, "nb_gestao", None)),
                getattr(self, "tab_diarios", None): (getattr(self, "tab_eixo_gestao", None), getattr(self, "nb_gestao", None)),
                getattr(self, "tab_servidores", None): (getattr(self, "tab_eixo_pessoal", None), getattr(self, "nb_pessoal", None)),
                getattr(self, "tab_diarias", None): (getattr(self, "tab_eixo_pessoal", None), getattr(self, "nb_pessoal", None)),
                getattr(self, "tab_publicidade", None): (getattr(self, "tab_eixo_financas", None), getattr(self, "nb_financas", None)),
                getattr(self, "tab_despesas", None): (getattr(self, "tab_eixo_financas", None), getattr(self, "nb_financas", None)),
                getattr(self, "tab_obras_convenios", None): (getattr(self, "tab_eixo_financas", None), getattr(self, "nb_financas", None)),
                getattr(self, "tab_veiculos", None): (getattr(self, "tab_eixo_financas", None), getattr(self, "nb_financas", None)),
                getattr(self, "tab_emendas_todas", None): (getattr(self, "tab_eixo_emendas", None), getattr(self, "nb_emendas", None)),
                getattr(self, "tab_emendas", None): (getattr(self, "tab_eixo_emendas", None), getattr(self, "nb_emendas", None)),
                getattr(self, "tab_emendas_municipais", None): (getattr(self, "tab_eixo_emendas", None), getattr(self, "nb_emendas", None)),
                getattr(self, "tab_emendas_estaduais", None): (getattr(self, "tab_eixo_emendas", None), getattr(self, "nb_emendas", None)),
                getattr(self, "tab_emendas_federais", None): (getattr(self, "tab_eixo_emendas", None), getattr(self, "nb_emendas", None)),
                getattr(self, "tab_alertas", None): (getattr(self, "tab_eixo_auditoria", None), getattr(self, "nb_auditoria", None)),
                getattr(self, "tab_fontes", None): (getattr(self, "tab_eixo_auditoria", None), getattr(self, "nb_auditoria", None)),
            }
            if tab_id in tab_mapping:
                axis_tab, sub_nb = tab_mapping[tab_id]
                if axis_tab:
                    try:
                        orig_select(axis_tab)
                    except Exception:
                        pass
                if sub_nb:
                    try:
                        sub_nb.select(tab_id)
                    except Exception:
                        pass
                return
            try:
                return orig_select(tab_id)
            except Exception:
                pass
        self.notebook.select = safe_notebook_select

        # =========================================================================
        # ABA 1: PREFEITURA MUNICIPAL (PODER EXECUTIVO)
        # =========================================================================
        th = self.theme
        pref_banner = tk.Frame(self.tab_prefeitura, bg=th["banner_bg"], padx=12, pady=6)
        pref_banner.pack(fill="x")
        pref_title = tk.Label(
            pref_banner,
            text=f"PODER EXECUTIVO • {PREFEITURA_NAME.upper()}/{CITY_UF} • CNPJ {PREFEITURA_CNPJ_FORMATTED}",
            bg=th["banner_bg"],
            fg=th["banner_fg"],
            font=("Georgia", 10, "bold"),
        )
        pref_title.pack(side="left")
        self.pref_stats_var = tk.StringVar(value="")
        pref_stats = tk.Label(
            pref_banner,
            textvariable=self.pref_stats_var,
            bg=th["banner_bg"],
            fg=th["banner_sub_fg"],
            font=("Segoe UI", 9, "bold"),
        )
        pref_stats.pack(side="right")
        self.theme_tab_banners.append((pref_banner, pref_title, pref_stats))

        self.nb_prefeitura = FluidRoundedNotebook(self.tab_prefeitura, style="TNotebook", theme=self.theme, app_ref=self)
        self.nb_prefeitura.pack(fill="both", expand=True, padx=4, pady=4)

        self.subtab_pref_contratos = ttk.Frame(self.nb_prefeitura)
        self.subtab_pref_alertas = ttk.Frame(self.nb_prefeitura)
        self.subtab_pref_despesas = ttk.Frame(self.nb_prefeitura)

        self.nb_prefeitura.add(self.subtab_pref_contratos, text="  Contratos e Licitações  ")
        self.nb_prefeitura.add(self.subtab_pref_alertas, text="  Sinais e Alertas  ")
        self.nb_prefeitura.add(self.subtab_pref_despesas, text="  Empenhos (Executivo)  ")

        # Treeview Contratos da Prefeitura
        self.tree_contratos_pref, self.contract_headers = self.create_treeview(
            self.subtab_pref_contratos,
            [
                ("year", "Ano", 65),
                ("number", "Nº Contrato", 110),
                ("supplier", "Fornecedor / Razão Social", 280),
                ("cnpj", "CNPJ / CPF", 145),
                ("modality", "Modalidade", 180),
                ("amount", "Valor (R$)", 140),
                ("date", "Assinatura / Data", 120),
                ("term", "Vigência", 130),
                ("additives", "Aditivos", 100),
                ("status", "Situação", 110),
                ("object", "O que foi Contratado (Objeto Resumido)", 450),
                ("source", "Fonte Primária", 190),
            ],
            sort_callback=self.on_sort_contracts,
        )
        self.tree_contratos_pref.bind("<Double-1>", self.open_contract_details)
        # Compatibilidade com testes unitários
        self.tree_contratos = self.tree_contratos_pref

        # Treeview Alertas da Prefeitura
        self.tree_alertas_pref, _ = self.create_treeview(
            self.subtab_pref_alertas,
            [
                ("user_status", "Minha Situação (Auditoria)", 200),
                ("user_notes", "Minhas Anotações", 280),
                ("level", "Nível", 120),
                ("type", "Sinal Identificado", 240),
                ("entity", "Fornecedor / Tema", 250),
                ("rule", "Regra Técnica Aplicada", 350),
                ("limitations", "Limitação da Análise", 540),
            ],
            sort_callback=self.on_sort_alerts,
        )
        self.tree_alertas_pref.bind("<Double-1>", self.open_alert_details)

        # Treeview Despesas da Prefeitura
        self.tree_despesas_pref, self.expense_headers = self.create_treeview(
            self.subtab_pref_despesas,
            [
                ("year", "Ano", 65),
                ("number", "Nº Empenho", 110),
                ("creditor", "Credor / Favorecido (Destinatário)", 320),
                ("cnpj_cpf", "CNPJ / CPF", 150),
                ("date", "Emissão", 100),
                ("amount_empenhado", "Empenhado (R$)", 140),
                ("amount_liquidado", "Liquidado (R$)", 140),
                ("amount_pago", "Pago (R$)", 140),
                ("source", "Fonte Oficial", 190),
            ],
            sort_callback=self.on_sort_expenses,
        )
        self.tree_despesas_pref.bind("<Double-1>", self.open_expense_details)

        # =========================================================================
        # ABA 2: CÂMARA MUNICIPAL (PODER LEGISLATIVO)
        # =========================================================================
        th = self.theme
        cam_banner = tk.Frame(self.tab_camara, bg=th["banner_bg"], padx=12, pady=6)
        cam_banner.pack(fill="x")
        cam_title = tk.Label(
            cam_banner,
            text=f"PODER LEGISLATIVO • {CAMARA_PIRAPORA_NAME.upper()}/{CITY_UF} • CNPJ {CAMARA_PIRAPORA_CNPJ_FORMATTED}",
            bg=th["banner_bg"],
            fg=th["banner_fg"],
            font=("Georgia", 10, "bold"),
        )
        cam_title.pack(side="left")
        self.cam_stats_var = tk.StringVar(value="")
        cam_stats = tk.Label(
            cam_banner,
            textvariable=self.cam_stats_var,
            bg=th["banner_bg"],
            fg=th["banner_sub_fg"],
            font=("Segoe UI", 9, "bold"),
        )
        cam_stats.pack(side="right")
        self.theme_tab_banners.append((cam_banner, cam_title, cam_stats))

        self.nb_camara = FluidRoundedNotebook(self.tab_camara, style="TNotebook", theme=self.theme, app_ref=self)
        self.nb_camara.pack(fill="both", expand=True, padx=4, pady=4)

        self.subtab_cam_contratos = ttk.Frame(self.nb_camara)
        self.subtab_cam_alertas = ttk.Frame(self.nb_camara)
        self.subtab_cam_diarios = ttk.Frame(self.nb_camara)

        self.nb_camara.add(self.subtab_cam_contratos, text="  Contratos e Licitações  ")
        self.nb_camara.add(self.subtab_cam_alertas, text="  Sinais e Alertas  ")
        self.nb_camara.add(self.subtab_cam_diarios, text="  Diário Oficial (Legislativo)  ")

        # Treeview Contratos da Câmara
        self.tree_contratos_camara, _ = self.create_treeview(
            self.subtab_cam_contratos,
            [
                ("year", "Ano", 65),
                ("number", "Nº Contrato", 110),
                ("supplier", "Fornecedor / Razão Social", 280),
                ("cnpj", "CNPJ / CPF", 145),
                ("modality", "Modalidade", 180),
                ("amount", "Valor (R$)", 140),
                ("date", "Assinatura / Data", 120),
                ("term", "Vigência", 130),
                ("additives", "Aditivos", 100),
                ("status", "Situação", 110),
                ("object", "O que foi Contratado (Objeto Resumido)", 450),
                ("source", "Fonte Primária", 190),
            ],
            sort_callback=self.on_sort_contracts,
        )
        self.tree_contratos_camara.bind("<Double-1>", self.open_contract_details)

        # Treeview Alertas da Câmara
        self.tree_alertas_camara, _ = self.create_treeview(
            self.subtab_cam_alertas,
            [
                ("user_status", "Minha Situação (Auditoria)", 200),
                ("user_notes", "Minhas Anotações", 280),
                ("level", "Nível", 120),
                ("type", "Sinal Identificado", 240),
                ("entity", "Fornecedor / Tema", 250),
                ("rule", "Regra Técnica Aplicada", 350),
                ("limitations", "Limitação da Análise", 540),
            ],
            sort_callback=self.on_sort_alerts,
        )
        self.tree_alertas_camara.bind("<Double-1>", self.open_alert_details)

        # Treeview Diários da Câmara
        self.tree_diarios_camara, _ = self.create_treeview(
            self.subtab_cam_diarios,
            [
                ("date", "Data de Publicação", 120),
                ("term", "Termo de Busca", 140),
                ("title", "Título da Matéria", 300),
                ("organ", "Órgão / Entidade", 200),
                ("code", "Edição / Código", 130),
                ("excerpt", "Excerto do Texto Oficial", 600),
                ("source", "Fonte", 190),
            ],
            sort_callback=self.on_sort_gazettes,
        )
        self.tree_diarios_camara.bind("<Double-1>", self.open_gazette_details)

        # =========================================================================
        # ABA 3: DESTINAÇÃO DO DINHEIRO PÚBLICO (DESPESAS E EMPENHOS)
        # =========================================================================
        desp_kpi_frame = tk.Frame(self.tab_despesas, bg="#FFFFFF", padx=12, pady=6, relief="solid", bd=1, highlightbackground="#FED7AA")
        desp_kpi_frame.pack(fill="x", padx=4, pady=(4, 6))

        self.kpi_desp_empenhado_var = tk.StringVar(value="R$ 0,00")
        self.kpi_desp_liquidado_var = tk.StringVar(value="R$ 0,00")
        self.kpi_desp_pago_var = tk.StringVar(value="R$ 0,00")
        self.kpi_desp_total_count_var = tk.StringVar(value="0 Empenhos")

        d_kpis = [
            ("TOTAL EMPENHADO (Compromisso)", self.kpi_desp_empenhado_var, "#16A34A"),
            ("TOTAL LIQUIDADO (Entrega)", self.kpi_desp_liquidado_var, "#2563EB"),
            ("TOTAL PAGO (Transferido)", self.kpi_desp_pago_var, "#EA580C"),
            ("REGISTROS DE EMPENHO", self.kpi_desp_total_count_var, "#71717A"),
        ]
        for lbl, var, bar_col in d_kpis:
            card = tk.Frame(desp_kpi_frame, bg="#FFFFFF", relief="solid", bd=1, highlightbackground="#E4E4E7")
            card.pack(side="left", fill="both", expand=True, padx=4)
            bar = tk.Frame(card, bg=bar_col, width=4)
            bar.pack(side="left", fill="y")
            c_inner = tk.Frame(card, bg="#FFFFFF", padx=8, pady=4)
            c_inner.pack(side="left", fill="both", expand=True)
            tk.Label(c_inner, text=lbl, bg="#FFFFFF", fg="#71717A", font=("Segoe UI", 8)).pack(anchor="w")
            tk.Label(c_inner, textvariable=var, bg="#FFFFFF", fg="#18181B", font=("Segoe UI", 10, "bold")).pack(anchor="w")

        # Treeview Principal de Despesas
        self.tree_despesas, _ = self.create_treeview(
            self.tab_despesas,
            [
                ("year", "Ano", 65),
                ("number", "Nº Empenho", 110),
                ("creditor", "Credor / Favorecido (Destinatário)", 320),
                ("cnpj_cpf", "CNPJ / CPF", 150),
                ("date", "Emissão", 100),
                ("amount_empenhado", "Empenhado (R$)", 140),
                ("amount_liquidado", "Liquidado (R$)", 140),
                ("amount_pago", "Pago (R$)", 140),
                ("source", "Fonte Oficial", 190),
            ],
            sort_callback=self.on_sort_expenses,
        )
        self.tree_despesas.bind("<Double-1>", self.open_expense_details)

        # =========================================================================
        # ABA 4: PAINEL GERAL DE ALERTAS
        # =========================================================================
        self.tree_alertas, self.alert_headers = self.create_treeview(
            self.tab_alertas,
            [
                ("user_status", "Minha Situação (Auditoria)", 200),
                ("user_notes", "Minhas Anotações", 280),
                ("level", "Nível", 120),
                ("type", "Sinal Identificado", 240),
                ("entity", "Fornecedor / Tema", 250),
                ("rule", "Regra Técnica Aplicada", 350),
                ("limitations", "Limitação da Análise", 540),
            ],
            sort_callback=self.on_sort_alerts,
        )
        self.tree_alertas.bind("<Double-1>", self.open_alert_details)

        # =========================================================================
        # ABA 5: DIÁRIOS OFICIAIS
        # =========================================================================
        self.tree_diarios, self.gazette_headers = self.create_treeview(
            self.tab_diarios,
            [
                ("date", "Data de Publicação", 120),
                ("term", "Termo de Busca", 140),
                ("title", "Título da Matéria", 300),
                ("organ", "Órgão / Entidade", 200),
                ("code", "Edição / Código", 130),
                ("excerpt", "Excerto do Texto Oficial", 600),
                ("source", "Fonte", 190),
            ],
            sort_callback=self.on_sort_gazettes,
        )
        self.tree_diarios.bind("<Double-1>", self.open_gazette_details)

        # Bloco Superior: Diagnóstico de Transparência ATRICON / PNTP (Tribunais de Contas)
        self.build_atricon_panel(self.tab_fontes)

        # Bloco Fiscal: Impostômetro do Município (impostometro.com.br)
        self.build_impostometro_panel(self.tab_fontes)

        # Treeview Fontes
        self.tree_fontes, self.fonte_headers = self.create_treeview(
            self.tab_fontes,
            [
                ("source", "Fonte Consultada", 300),
                ("count", "Registros Coletados", 130),
                ("state", "Estado da Consulta", 200),
                ("details", "Diagnóstico e Detalhes da Requisição", 550),
            ]
        )

        # Construir Novas Abas de Ordem Pública
        self.build_servidores_tab()
        self.build_publicidade_tab()
        self.build_diarias_tab()
        self.build_obras_convenios_tab()
        self.build_veiculos_tab()
        self.build_emendas_tab()
        self.build_impostometro_tab()
        self.build_shows_tab()

        # Rodapé Explicativo (Discreto e Neutro)
        self.footer = tk.Frame(self.root, bg=th["footer_bg"], padx=12, pady=4)
        self.footer.pack(fill="x")
        self.footer_label = tk.Label(
            self.footer,
            text=(
                "Nota Metodológica: Os alertas representam sinais descritivos para orientar a conferência documental "
                "e não constituem acusações de ilegalidade. Clique duas vezes em qualquer item para ver detalhes e abrir a fonte oficial."
            ),
            bg=th["footer_bg"],
            fg=th["footer_fg"],
            font=("Segoe UI", 8),
            justify="left",
        )
        self.footer_label.pack(side="left")

    def create_treeview(self, parent, columns, sort_callback=None):
        th = getattr(self, "theme", THEMES["modo_claro"])
        frame = tk.Frame(parent, bg=th["tree_bg"])
        frame.pack(fill="both", expand=True)

        keys = tuple(col[0] for col in columns)
        tree = ttk.Treeview(frame, columns=keys, show="headings", selectmode="browse")

        # Configurar tags para Zebra Striping (Linhas alternadas com cores calmas e suaves)
        tree.tag_configure("evenrow", background=th["tree_bg"], foreground=th["tree_fg"])
        tree.tag_configure("oddrow", background=th["tree_odd_bg"], foreground=th["tree_fg"])

        if hasattr(self, "all_treeviews"):
            self.all_treeviews.append(tree)

        headers_dict = {}
        base_widths = {}
        for key, title, width in columns:
            headers_dict[key] = title
            base_widths[key] = max(int(width), 60)
            if sort_callback:
                tree.heading(key, text=title, command=lambda k=key: sort_callback(k))
            else:
                tree.heading(key, text=title)
            tree.column(key, width=width, minwidth=min(width, 90), stretch=True, anchor="w")

        ybar = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        xbar = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)

        tree.grid(row=0, column=0, sticky="nsew")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")

        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        # Ajuste proporcional das colunas ao Maximizar / Restaurar janela
        total_base = max(sum(base_widths.values()), 1)
        tree._last_resize_w = 0

        def _on_tree_configure(event):
            avail = int(getattr(event, "width", 0) or 0) - 4
            if avail <= 120 or abs(avail - tree._last_resize_w) < 8:
                return
            tree._last_resize_w = avail
            if avail > total_base:
                scale = avail / total_base
                for key, bw in base_widths.items():
                    tree.column(key, width=int(bw * scale), stretch=True)
            else:
                for key, bw in base_widths.items():
                    tree.column(key, width=bw, stretch=False)

        tree.bind("<Configure>", _on_tree_configure)

        # Tooltip automático para leitura completa de células longas (ex.: Limitação da Análise)
        tooltip_state = {"win": None, "cell": None}

        def _hide_tooltip(_event=None):
            if tooltip_state["win"] is not None:
                try:
                    tooltip_state["win"].destroy()
                except Exception:
                    pass
                tooltip_state["win"] = None
            tooltip_state["cell"] = None

        def _on_motion(event):
            row_id = tree.identify_row(event.y)
            col_id = tree.identify_column(event.x)
            if not row_id or not col_id:
                _hide_tooltip()
                return
            cell = (row_id, col_id)
            if cell == tooltip_state["cell"]:
                return
            _hide_tooltip()
            try:
                col_idx = int(col_id.replace("#", "")) - 1
                vals = tree.item(row_id, "values")
                if not vals or col_idx < 0 or col_idx >= len(vals):
                    return
                txt = str(vals[col_idx] or "").strip()
                if len(txt) < 34:
                    return
                tooltip_state["cell"] = cell
                tw = tk.Toplevel(tree)
                tw.wm_overrideredirect(True)
                tw.wm_geometry(f"+{event.x_root + 14}+{event.y_root + 14}")
                lbl = tk.Label(
                    tw,
                    text=txt,
                    justify="left",
                    wraplength=560,
                    background="#111827",
                    foreground="#F9FAFB",
                    relief="solid",
                    borderwidth=1,
                    padx=10,
                    pady=6,
                    font=("Segoe UI", 9),
                )
                lbl.pack()
                tooltip_state["win"] = tw
            except Exception:
                _hide_tooltip()

        tree.bind("<Motion>", _on_motion)
        tree.bind("<Leave>", _hide_tooltip)
        tree.bind("<ButtonPress-1>", _hide_tooltip)

        # Suporte a rolagem horizontal suave com Shift + Rodinha do mouse
        def on_shift_scroll(event):
            delta = int(-1 * (event.delta / 120)) if event.delta else 0
            if delta != 0:
                tree.xview_scroll(delta, "units")
            return "break"

        tree.bind("<Shift-MouseWheel>", on_shift_scroll)

        return tree, headers_dict

    def update_tree_headers(self, tree, headers_dict, current_col, is_desc):
        for col_key, base_title in headers_dict.items():
            if col_key == current_col:
                arrow = " ▼" if is_desc else " ▲"
                tree.heading(col_key, text=f"{base_title}{arrow}")
            else:
                tree.heading(col_key, text=base_title)

    def on_sort_contracts(self, col_key):
        if self.contract_sort_col == col_key:
            self.contract_sort_desc = not self.contract_sort_desc
        else:
            self.contract_sort_col = col_key
            self.contract_sort_desc = False

        self.update_tree_headers(self.tree_contratos, self.contract_headers, self.contract_sort_col, self.contract_sort_desc)
        self.apply_filters()

    def sort_contracts_list(self, contracts_list):
        if not self.contract_sort_col:
            return contracts_list

        def sort_key(c):
            col = self.contract_sort_col
            if col == "supplier":
                return normalize(str(c.get("supplier") or "")).lower()
            elif col == "amount":
                val = c.get("amount")
                try:
                    return float(val) if val is not None else 0.0
                except (ValueError, TypeError):
                    return 0.0
            elif col == "year":
                try:
                    return int(c.get("year") or 0)
                except (ValueError, TypeError):
                    return 0
            elif col == "number":
                num_str = str(c.get("number") or "")
                m = re.match(r"^(\d+)", num_str)
                num_val = int(m.group(1)) if m else 0
                return (num_val, num_str)
            elif col == "cnpj":
                return re.sub(r"\D", "", str(c.get("cnpj") or ""))
            elif col == "modality":
                return normalize(str(c.get("modality") or "")).lower()
            elif col == "date":
                dt = str(c.get("date_text") or "").strip()
                m = re.match(r"^(\d{2})/(\d{2})/(\d{4})", dt)
                if m:
                    return f"{m.group(3)}{m.group(2)}{m.group(1)}"
                return dt
            elif col == "term":
                return str(c.get("term_text") or "")
            elif col == "additives":
                return 1 if c.get("additives_summary") else 0
            elif col == "status":
                return normalize(str(c.get("status") or "")).lower()
            elif col == "object":
                return normalize(str(c.get("object_text") or "")).lower()
            elif col == "source":
                return normalize(str(c.get("source") or "")).lower()
            return ""

        return sorted(contracts_list, key=sort_key, reverse=self.contract_sort_desc)

    def on_sort_alerts(self, col_key):
        if self.alert_sort_col == col_key:
            self.alert_sort_desc = not self.alert_sort_desc
        else:
            self.alert_sort_col = col_key
            self.alert_sort_desc = False

        self.update_tree_headers(self.tree_alertas, self.alert_headers, self.alert_sort_col, self.alert_sort_desc)
        self.render_alerts()

    def sort_alerts_list(self, alerts_list):
        if not self.alert_sort_col:
            return alerts_list

        level_weights = {"Alto": 3, "Médio": 2, "Baixo": 1, "Informativo": 0}

        def sort_key(a):
            col = self.alert_sort_col
            if col == "user_status":
                return normalize(str(a.get("user_status") or "")).lower()
            elif col == "user_notes":
                return normalize(str(a.get("user_notes") or "")).lower()
            elif col == "level":
                lvl = str(a.get("level") or "")
                return level_weights.get(lvl, 0)
            elif col == "type":
                return normalize(str(a.get("alert_type") or "")).lower()
            elif col == "entity":
                return normalize(str(a.get("entity") or "")).lower()
            elif col == "rule":
                return normalize(str(a.get("rule") or "")).lower()
            elif col == "limitations":
                return normalize(str(a.get("limitations") or "")).lower()
            return ""

        return sorted(alerts_list, key=sort_key, reverse=self.alert_sort_desc)

    def on_sort_gazettes(self, col_key):
        if self.gazette_sort_col == col_key:
            self.gazette_sort_desc = not self.gazette_sort_desc
        else:
            self.gazette_sort_col = col_key
            self.gazette_sort_desc = False

        self.update_tree_headers(self.tree_diarios, self.gazette_headers, self.gazette_sort_col, self.gazette_sort_desc)
        self.render_gazettes()

    def sort_gazettes_list(self, gazettes_list):
        if not self.gazette_sort_col:
            return gazettes_list

        def sort_key(g):
            col = self.gazette_sort_col
            if col == "date":
                dt = str(g.get("published") or "").strip()
                m = re.match(r"^(\d{2})/(\d{2})/(\d{4})", dt)
                if m:
                    return f"{m.group(3)}{m.group(2)}{m.group(1)}"
                return dt
            elif col == "term":
                return normalize(str(g.get("term") or "")).lower()
            elif col == "title":
                return normalize(str(g.get("title") or "")).lower()
            elif col == "organ":
                return normalize(str(g.get("organ") or "")).lower()
            elif col == "code":
                return str(g.get("code") or "")
            elif col == "source":
                return normalize(str(g.get("source") or "")).lower()
            return ""

        return sorted(gazettes_list, key=sort_key, reverse=self.gazette_sort_desc)

    def clear_filters(self):
        self.filtro_fornecedor.delete(0, tk.END)
        self.filtro_cnpj.delete(0, tk.END)
        self.filtro_objeto.delete(0, tk.END)
        self.filtro_modalidade.set("Todas")
        self.filtro_situacao.set("Todas")
        self.apply_filters()

    def get_filtered_contracts(self):
        f_sup = normalize(self.filtro_fornecedor.get())
        f_cnpj = re.sub(r"\D", "", self.filtro_cnpj.get())
        f_mod = normalize(self.filtro_modalidade.get())
        f_sit = normalize(self.filtro_situacao.get())
        f_obj = normalize(self.filtro_objeto.get())

        filtered = []
        for c in self.contracts:
            if f_sup and f_sup not in normalize(c.get("supplier", "")):
                continue
            if f_cnpj and f_cnpj not in re.sub(r"\D", "", str(c.get("cnpj", ""))):
                continue
            if f_mod != "todas" and f_mod not in normalize(c.get("modality", "")):
                continue
            if f_sit != "todas" and f_sit not in normalize(c.get("status", "")):
                continue
            if f_obj and f_obj not in normalize(c.get("object_text", "")):
                continue
            filtered.append(c)

        return filtered

    def apply_filters(self):
        filtered = self.get_filtered_contracts()
        filtered = self.sort_contracts_list(filtered)
        self.displayed_contracts = filtered
        
        pref_contracts = [c for c in self.displayed_contracts if not is_camara_contract(c)]
        cam_contracts = [c for c in self.displayed_contracts if is_camara_contract(c)]
        self.displayed_pref_contracts = pref_contracts
        self.displayed_cam_contracts = cam_contracts

        pref_val = sum(c.get("amount") or 0.0 for c in pref_contracts if c.get("amount") is not None)
        cam_val = sum(c.get("amount") or 0.0 for c in cam_contracts if c.get("amount") is not None)
        if hasattr(self, "pref_stats_var"):
            self.pref_stats_var.set(f"{len(pref_contracts)} Contratos • {format_amount(pref_val)}")
        if hasattr(self, "cam_stats_var"):
            self.cam_stats_var.set(f"{len(cam_contracts)} Contratos • {format_amount(cam_val)}")

        # 1. Tabela Contratos Prefeitura
        if hasattr(self, "tree_contratos_pref"):
            self.tree_contratos_pref.delete(*self.tree_contratos_pref.get_children())
            for idx, item in enumerate(pref_contracts):
                has_aditives = "Sim" if item.get("additives_summary") else "Não"
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_contratos_pref.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("year", ""),
                        item.get("number", ""),
                        item.get("supplier", ""),
                        format_cnpj(item.get("cnpj")),
                        item.get("modality", "") or "Não informada",
                        format_amount(item.get("amount")),
                        item.get("date_text", ""),
                        item.get("term_text", ""),
                        has_aditives,
                        item.get("status", ""),
                        summarize_contract_object(item.get("object_text", "")),
                        item.get("source", ""),
                    ),
                )

        # 2. Tabela Contratos Câmara
        if hasattr(self, "tree_contratos_camara"):
            self.tree_contratos_camara.delete(*self.tree_contratos_camara.get_children())
            for idx, item in enumerate(cam_contracts):
                has_aditives = "Sim" if item.get("additives_summary") else "Não"
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_contratos_camara.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("year", ""),
                        item.get("number", ""),
                        item.get("supplier", ""),
                        format_cnpj(item.get("cnpj")),
                        item.get("modality", "") or "Não informada",
                        format_amount(item.get("amount")),
                        item.get("date_text", ""),
                        item.get("term_text", ""),
                        has_aditives,
                        item.get("status", ""),
                        summarize_contract_object(item.get("object_text", "")),
                        item.get("source", ""),
                    ),
                )

        self.filter_count_var.set(f"Exibindo {len(self.displayed_contracts)} de {len(self.contracts)} contratos")
        self.apply_expense_filters()
        self.apply_servant_filters()
        self.apply_advertising_filters()
        self.apply_diarias_filters()
        self.apply_obras_filters()
        self.apply_convenios_filters()
        self.apply_veiculos_filters()

    def on_sort_expenses(self, col):
        if self.expense_sort_col == col:
            self.expense_sort_desc = not self.expense_sort_desc
        else:
            self.expense_sort_col = col
            self.expense_sort_desc = False
        self.apply_expense_filters()
        self.apply_servant_filters()
        self.apply_advertising_filters()
        self.apply_diarias_filters()
        self.apply_obras_filters()
        self.apply_convenios_filters()
        self.apply_veiculos_filters()

    def sort_expenses_list(self, exp_list):
        col = self.expense_sort_col
        if not col:
            return exp_list

        def sort_key(item):
            if col == "year":
                return item.get("year", "")
            elif col == "number":
                return item.get("number", "")
            elif col == "creditor":
                return normalize(item.get("creditor", ""))
            elif col == "cnpj_cpf":
                return re.sub(r"\D", "", str(item.get("cnpj_cpf", "")))
            elif col == "date":
                return item.get("date_text", "")
            elif col == "amount_empenhado":
                return float(item.get("amount_empenhado") or 0.0)
            elif col == "amount_liquidado":
                return float(item.get("amount_liquidado") or 0.0)
            elif col == "amount_pago":
                return float(item.get("amount_pago") or 0.0)
            elif col == "source":
                return normalize(item.get("source", ""))
            return ""

        return sorted(exp_list, key=sort_key, reverse=self.expense_sort_desc)

    def apply_expense_filters(self):
        f_cred = normalize(self.filtro_fornecedor.get()) if hasattr(self, "filtro_fornecedor") else ""
        f_cnpj = re.sub(r"\D", "", self.filtro_cnpj.get()) if hasattr(self, "filtro_cnpj") else ""

        filtered = []
        for e in self.expenses:
            if f_cred and f_cred not in normalize(e.get("creditor", "")):
                continue
            if f_cnpj and f_cnpj not in re.sub(r"\D", "", str(e.get("cnpj_cpf", ""))):
                continue
            filtered.append(e)

        self.displayed_expenses = self.sort_expenses_list(filtered)

        tot_emp = sum(e.get("amount_empenhado") or 0.0 for e in self.displayed_expenses)
        tot_liq = sum(e.get("amount_liquidado") or 0.0 for e in self.displayed_expenses)
        tot_pag = sum(e.get("amount_pago") or 0.0 for e in self.displayed_expenses)

        if hasattr(self, "kpi_desp_empenhado_var"):
            self.kpi_desp_empenhado_var.set(format_amount(tot_emp))
            self.kpi_desp_liquidado_var.set(format_amount(tot_liq))
            self.kpi_desp_pago_var.set(format_amount(tot_pag))
            self.kpi_desp_total_count_var.set(f"{len(self.displayed_expenses)} Empenhos")

        if hasattr(self, "tree_despesas"):
            self.tree_despesas.delete(*self.tree_despesas.get_children())
            for idx, item in enumerate(self.displayed_expenses[:1500]):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_despesas.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("year", ""),
                        item.get("number", ""),
                        item.get("creditor", ""),
                        item.get("cnpj_cpf", ""),
                        item.get("date_text", ""),
                        format_amount(item.get("amount_empenhado")),
                        format_amount(item.get("amount_liquidado")),
                        format_amount(item.get("amount_pago")),
                        item.get("source", ""),
                    ),
                )

        if hasattr(self, "tree_despesas_pref"):
            self.tree_despesas_pref.delete(*self.tree_despesas_pref.get_children())
            for idx, item in enumerate(self.displayed_expenses[:1500]):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_despesas_pref.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("year", ""),
                        item.get("number", ""),
                        item.get("creditor", ""),
                        item.get("cnpj_cpf", ""),
                        item.get("date_text", ""),
                        format_amount(item.get("amount_empenhado")),
                        format_amount(item.get("amount_liquidado")),
                        format_amount(item.get("amount_pago")),
                        item.get("source", ""),
                    ),
                )

    def load_local_data(self):
        selected_year = self.year_combo.get()
        self.contracts = load_contracts_from_db(selected_year)
        self.gazettes = load_gazettes_from_db(selected_year)
        self.alerts = load_alerts_from_db()
        self.source_statuses = load_source_status()
        self.expenses = load_expenses_from_db(selected_year)
        self.servants = load_servants_from_db()
        self.advertising_expenses = load_advertising_expenses_from_db(selected_year)
        self.diarias = load_diarias_from_db()
        self.obras = load_obras_from_db()
        self.convenios = load_convenios_from_db()
        self.veiculos = load_veiculos_from_db()
        self.emendas = load_emendas_from_db()

        self.displayed_servants = self.servants
        self.displayed_advertising = self.advertising_expenses
        self.displayed_diarias = self.diarias
        self.displayed_obras = self.obras
        self.displayed_convenios = self.convenios
        self.displayed_veiculos = self.veiculos
        self.displayed_emendas = self.emendas

        self.update_tree_headers(self.tree_contratos, self.contract_headers, self.contract_sort_col, self.contract_sort_desc)
        self.apply_filters()
        self.render_alerts()
        self.render_gazettes()
        self.render_source_status()

        # Renderizar as tabelas das abas secundárias
        self.apply_servant_filters()
        self.apply_advertising_filters()
        self.apply_diarias_filters()
        self.apply_obras_filters()
        self.apply_convenios_filters()
        self.apply_veiculos_filters()
        self.apply_emendas_filters()
        if hasattr(self, "tree_shows"):
            self.refresh_shows_tab(live_fetch=False)

        # Atualizar Cartões de Métricas (KPIs)
        total_val = sum(c.get("amount") or 0.0 for c in self.contracts if c.get("amount") is not None)
        self.kpi_contratos_var.set(f"{len(self.contracts)} Registros")
        self.kpi_valor_var.set(format_amount(total_val) if total_val > 0 else "R$ 0,00")
        self.kpi_alertas_var.set(f"{len(self.alerts)} Sinais de Atenção")
        self.kpi_orgaos_var.set("2 (Executivo + Legislativo)")
        self.kpi_atricon_var.set("61,15% a 62,80% (Intermediário)")

        self.status_var.set(
            f"Banco local: {len(self.contracts)} contratos, {len(self.expenses)} empenhos, {len(self.servants)} servidores, "
            f"{len(self.advertising_expenses)} publicidade, {len(self.emendas)} emendas e {len(self.alerts)} alertas carregados."
        )

    def render_alerts(self):
        self.displayed_alerts = self.sort_alerts_list(self.alerts)
        self.displayed_pref_alerts = [a for a in self.displayed_alerts if not is_camara_alert(a)]
        self.displayed_cam_alerts = [a for a in self.displayed_alerts if is_camara_alert(a)]

        self.tree_alertas.delete(*self.tree_alertas.get_children())
        for idx, item in enumerate(self.displayed_alerts):
            row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
            self.tree_alertas.insert(
                "",
                "end",
                iid=str(idx),
                tags=(row_tag,),
                values=(
                    item.get("user_status", "Pendente de Conferência"),
                    item.get("user_notes", ""),
                    item.get("level", ""),
                    item.get("alert_type", ""),
                    item.get("entity", ""),
                    item.get("rule", ""),
                    item.get("limitations", ""),
                ),
            )

        if hasattr(self, "tree_alertas_pref"):
            self.tree_alertas_pref.delete(*self.tree_alertas_pref.get_children())
            for idx, item in enumerate(self.displayed_pref_alerts):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_alertas_pref.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("user_status", "Pendente de Conferência"),
                        item.get("user_notes", ""),
                        item.get("level", ""),
                        item.get("alert_type", ""),
                        item.get("entity", ""),
                        item.get("rule", ""),
                        item.get("limitations", ""),
                    ),
                )

        if hasattr(self, "tree_alertas_camara"):
            self.tree_alertas_camara.delete(*self.tree_alertas_camara.get_children())
            for idx, item in enumerate(self.displayed_cam_alerts):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_alertas_camara.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("user_status", "Pendente de Conferência"),
                        item.get("user_notes", ""),
                        item.get("level", ""),
                        item.get("alert_type", ""),
                        item.get("entity", ""),
                        item.get("rule", ""),
                        item.get("limitations", ""),
                    ),
                )

    def render_gazettes(self):
        self.displayed_gazettes = self.sort_gazettes_list(self.gazettes)
        self.displayed_cam_gazettes = [g for g in self.displayed_gazettes if is_camara_gazette(g)]

        self.tree_diarios.delete(*self.tree_diarios.get_children())
        for idx, item in enumerate(self.displayed_gazettes):
            row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
            self.tree_diarios.insert(
                "",
                "end",
                iid=str(idx),
                tags=(row_tag,),
                values=(
                    item.get("published", ""),
                    item.get("term", ""),
                    item.get("title", ""),
                    item.get("organ", ""),
                    f"{item.get('edition', '')} {item.get('code', '')}".strip(),
                    item.get("excerpt", ""),
                    item.get("source", ""),
                ),
            )

        if hasattr(self, "tree_diarios_camara"):
            self.tree_diarios_camara.delete(*self.tree_diarios_camara.get_children())
            for idx, item in enumerate(self.displayed_cam_gazettes):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_diarios_camara.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("published", ""),
                        item.get("term", ""),
                        item.get("title", ""),
                        item.get("organ", ""),
                        f"{item.get('edition', '')} {item.get('code', '')}".strip(),
                        item.get("excerpt", ""),
                        item.get("source", ""),
                    ),
                )
    def render_source_status(self):
        self.tree_fontes.delete(*self.tree_fontes.get_children())
        for idx, item in enumerate(self.source_statuses):
            self.tree_fontes.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    item.get("source_name", ""),
                    item.get("records_count", 0),
                    item.get("state", ""),
                    item.get("details", ""),
                ),
            )

    def request_cancel(self):
        if self.is_running:
            self.cancel_requested = True
            self.status_var.set("Solicitando cancelamento da coleta em andamento...")
            self.btn_cancel.config(state="disabled")

    def update_timer(self):
        if self.is_running:
            elapsed = time.time() - self.start_time
            mins = int(elapsed // 60)
            secs = int(elapsed % 60)
            tenths = int((elapsed * 10) % 10)
            self.timer_var.set(f"⏱️ Tempo: {mins:02d}:{secs:02d}.{tenths}s")
            self.root.after(100, self.update_timer)

    def set_progress(self, percent, message):
        self.progress_bar["value"] = percent
        self.status_var.set(message)

    def start_collection(self):
        if self.is_running:
            return

        self.generation += 1
        current_gen = self.generation
        self.is_running = True
        self.cancel_requested = False
        self.start_time = time.time()

        self.btn_collect.config(state="disabled")
        self.btn_cancel.config(state="normal")
        self.progress_bar["value"] = 5
        self.timer_var.set("⏱️ Tempo: 00:00.0s")
        self.status_var.set("Iniciando coleta de dados em fontes oficiais...")
        self.update_timer()

        selected_year = self.year_combo.get()

        threading.Thread(
            target=self.worker_thread,
            args=(selected_year, current_gen),
            daemon=True,
        ).start()

    def worker_thread(self, selected_year, generation):
        def update_status_cb(msg):
            record_session_log(msg)
            if generation == self.generation:
                self.root.after(0, lambda m=msg: self.status_var.set(m))

        def update_progress_cb(pct, msg):
            record_session_log(f"[{pct}%] {msg}")
            if generation == self.generation:
                self.root.after(0, lambda p=pct, m=msg: self.set_progress(p, m))

        def is_cancelled_cb():
            return (generation != self.generation) or self.cancel_requested

        statuses = []
        all_contracts = []
        all_gazettes = []

        try:
            # 1. Portais Municipais de Pirapora: Executivo (Prefeitura) e Legislativo (Câmara)
            for idx_p, portal in enumerate(PORTALS):
                if is_cancelled_cb():
                    break
                if not portal.get("base"):
                    continue
                p_label = portal["label"]
                base_pct = 5 + idx_p * 20
                update_progress_cb(base_pct, f"Consultando Contratos: {p_label}...")
                c_data, s_cont = collect_municipal_contracts(selected_year, update_status_cb, is_cancelled_cb, portal=portal)
                statuses.append(s_cont)
                all_contracts.extend(c_data)

                if not is_cancelled_cb():
                    update_progress_cb(base_pct + 4, f"Consultando Despesas e Empenhos: {p_label}...")
                    exp_data, s_exp = collect_municipal_expenses(selected_year, update_status_cb, is_cancelled_cb, portal=portal)
                    statuses.append(s_exp)
                    if exp_data:
                        save_expenses(exp_data)

                if not is_cancelled_cb():
                    update_progress_cb(base_pct + 8, f"Consultando Folha de Pagamentos: {p_label}...")
                    serv_data, s_serv = collect_servants_payroll(selected_year, update_status_cb, is_cancelled_cb, portal=portal)
                    statuses.append(s_serv)
                    if serv_data:
                        save_servants(serv_data)

                if not is_cancelled_cb():
                    update_progress_cb(base_pct + 11, f"Consultando Diárias e Viagens: {p_label}...")
                    diar_data, s_diar = collect_official_per_diem(selected_year, update_status_cb, is_cancelled_cb, portal=portal)
                    statuses.append(s_diar)
                    if diar_data:
                        save_diarias(diar_data)

                if not is_cancelled_cb():
                    update_progress_cb(base_pct + 14, f"Consultando Obras e Convênios: {p_label}...")
                    obras_data, conv_data, s_obras = collect_public_works_and_agreements(update_status_cb, is_cancelled_cb, portal=portal)
                    statuses.append(s_obras)
                    if obras_data:
                        save_obras(obras_data)
                    if conv_data:
                        save_convenios(conv_data)

                if not is_cancelled_cb():
                    update_progress_cb(base_pct + 17, f"Consultando Frota de Veículos: {p_label}...")
                    veic_data, s_veic = collect_fleet_vehicles(update_status_cb, is_cancelled_cb, portal=portal)
                    statuses.append(s_veic)
                    if veic_data:
                        save_veiculos(veic_data)

            # 2. Portal Nacional de Contratações Públicas (PNCP)
            if not is_cancelled_cb():
                update_progress_cb(50, "Consultando Portal Nacional de Contratações Públicas (PNCP)...")
                c_pncp, s_pncp = collect_pncp_contracts(selected_year, update_status_cb, is_cancelled_cb)
                statuses.append(s_pncp)
                all_contracts.extend(c_pncp)

            # 3. AMM-MG (Diário Oficial dos Municípios Mineiros)
            if not is_cancelled_cb():
                update_progress_cb(58, "Consultando Diário Oficial dos Municípios Mineiros (AMM-MG)...")
                g_amm, s_amm = collect_amm_gazettes(selected_year, update_status_cb, is_cancelled_cb)
                statuses.append(s_amm)
                all_gazettes.extend(g_amm)

            # 4. Fundação Dr. Moisés Magalhães Freire
            if not is_cancelled_cb():
                update_progress_cb(66, "Mapeando convênios da Fundação Dr. Moisés Magalhães na região...")
                c_moi, g_moi, s_moi = collect_fundacao_moises_agreements(selected_year, update_status_cb, is_cancelled_cb)
                statuses.append(s_moi)
                all_contracts.extend(c_moi)
                all_gazettes.extend(g_moi)

            # 5. Querido Diário
            if not is_cancelled_cb():
                update_progress_cb(72, "Consultando Querido Diário...")
                g_qd, s_qd = collect_querido_diario_gazettes(selected_year, update_status_cb, is_cancelled_cb)
                statuses.append(s_qd)
                all_gazettes.extend(g_qd)

            # 6. Destinação de Emendas Impositivas e TransfereGov (Pix)
            if not is_cancelled_cb():
                update_progress_cb(78, "Consultando Emendas no Portal da Prefeitura (Vereadores e Deputados)...")
                em_portal, s_em1 = collect_emendas_portal(update_status_cb, is_cancelled_cb)
                statuses.append(s_em1)
                if em_portal:
                    save_emendas(em_portal)

            if not is_cancelled_cb():
                update_progress_cb(83, "Consultando TransfereGov — Transferências Especiais (Emendas Pix Federais)...")
                em_gov, s_em2 = collect_transferegov_especiais(update_status_cb, is_cancelled_cb)
                statuses.append(s_em2)
                if em_gov:
                    save_emendas(em_gov)

            if not is_cancelled_cb():
                update_progress_cb(88, "Consultando Indicações de Emendas Estaduais ALMG (Dados Abertos MG)...")
                em_mg, s_em3 = collect_emendas_estaduais_mg(update_status_cb, is_cancelled_cb)
                statuses.append(s_em3)
                if em_mg:
                    save_emendas(em_mg)

            # 7. Rastro de Publicidade, Mídia & Influencers
            if not is_cancelled_cb():
                update_progress_cb(92, "Rastreando Publicidade, Veiculação e Destinação a Influencers...")
                exp_all = load_expenses_from_db(selected_year)
                ad_data = collect_advertising_trail(
                    exp_all,
                    update_status_cb,
                    is_cancelled_cb,
                    emenda_links=build_emenda_links(),
                    parlamentares=known_parlamentares(),
                )
                if ad_data:
                    save_advertising_expenses(ad_data)

            # 8. Enriquecimento Orçamentário e Quem Destinou
            if not is_cancelled_cb():
                update_progress_cb(95, "Enriquecendo destinação orçamentária e autoria das emendas...")
                enrich_expenses(
                    selected_year,
                    update_status_cb,
                    is_cancelled=is_cancelled_cb,
                    max_items=100,
                )
                rederive_expense_origins()

            # 9. Deduplicação e Salvamento
            dedup_contracts = deduplicate_contracts(all_contracts)
            if dedup_contracts:
                save_contracts(dedup_contracts)
            if all_gazettes:
                save_gazettes(all_gazettes)

            full_contracts = load_contracts_from_db(selected_year)
            full_gazettes = load_gazettes_from_db(selected_year)

            update_progress_cb(98, "Gerando análises descritivas e sinais de auditoria...")
            alerts = generate_explainable_alerts(full_contracts, full_gazettes)
            replace_alerts(alerts)
            save_source_status(statuses)
            update_progress_cb(100, "Concluído.")

            self.root.after(
                0,
                lambda: self.finish_collection(
                    full_contracts, full_gazettes, alerts, statuses, generation
                ),
            )

        except Exception as exc:
            tb_str = traceback.format_exc()
            logger.exception("Falha durante a execução da coleta")
            self.root.after(0, lambda err=str(exc), tb=tb_str: self.error_collection(err, generation, tb))

    def finish_collection(self, contracts, gazettes, alerts, statuses, generation):
        if generation != self.generation:
            return

        self.is_running = False
        self.btn_collect.config(state="normal")
        self.btn_cancel.config(state="disabled")

        elapsed = round(time.time() - self.start_time, 1)
        self.progress_bar["value"] = 100
        self.timer_var.set(f"⏱️ Concluído em {elapsed}s")

        self.contracts = contracts
        self.gazettes = gazettes
        self.alerts = alerts
        self.source_statuses = statuses

        # Recarregar dados complementares do banco preservando contratos/diários/alertas recebidos
        selected_year = self.year_combo.get()
        self.expenses = load_expenses_from_db(selected_year)
        self.servants = load_servants_from_db()
        self.advertising_expenses = load_advertising_expenses_from_db(selected_year)
        self.diarias = load_diarias_from_db()
        self.obras = load_obras_from_db()
        self.convenios = load_convenios_from_db()
        self.veiculos = load_veiculos_from_db()
        self.emendas = load_emendas_from_db()

        self.displayed_servants = self.servants
        self.displayed_advertising = self.advertising_expenses
        self.displayed_diarias = self.diarias
        self.displayed_obras = self.obras
        self.displayed_convenios = self.convenios
        self.displayed_veiculos = self.veiculos
        self.displayed_emendas = self.emendas

        self.apply_filters()
        self.render_alerts()
        self.render_gazettes()
        self.render_source_status()
        self.apply_servant_filters()
        self.apply_advertising_filters()
        self.apply_diarias_filters()
        self.apply_obras_filters()
        self.apply_convenios_filters()
        self.apply_veiculos_filters()
        self.apply_emendas_filters()
        if hasattr(self, "tree_shows"):
            self.refresh_shows_tab(live_fetch=False)

        total_val = sum(c.get("amount") or 0.0 for c in self.contracts if c.get("amount") is not None)
        self.kpi_contratos_var.set(f"{len(self.contracts)} Registros")
        self.kpi_valor_var.set(format_amount(total_val) if total_val > 0 else "R$ 0,00")
        self.kpi_alertas_var.set(f"{len(self.alerts)} Sinais de Atenção")

        if self.cancel_requested:
            self.status_var.set("Coleta interrompida pelo usuário. Registros obtidos foram preservados.")
        else:
            self.status_var.set(
                f"Coleta concluída em {elapsed}s: {len(self.contracts)} contratos, {len(self.gazettes)} diários, {len(self.emendas)} emendas e {len(self.alerts)} sinais identificados."
            )

        if alerts:
            self.notebook.select(self.tab_alertas)

    def error_collection(self, error_msg, generation, tb_text=""):
        if generation != self.generation:
            return

        self.is_running = False
        self.btn_collect.config(state="normal")
        self.btn_cancel.config(state="disabled")
        elapsed = round(time.time() - self.start_time, 1)
        self.progress_bar["value"] = 0
        self.timer_var.set(f"⏱️ Falhou após {elapsed}s")
        self.status_var.set("Erro durante a execução da coleta.")
        yr = self.year_combo.get() if hasattr(self, "year_combo") else "N/A"
        report = format_diagnostic_report(
            title="Falha na Coleta de Dados",
            error_msg=error_msg,
            tb_text=tb_text,
            context_info=f"Ano base selecionado: {yr} | Tempo decorrido: {elapsed}s",
        )
        summary = (
            f"Ocorreu um erro inesperado durante a coleta de dados:\n{error_msg}\n\n"
            "Os registros já armazenados foram preservados."
        )
        show_error_log_dialog(self.root, "Falha na Coleta de Dados", summary, report)

        # Painel de Fontes Consultadas & Impostômetro
        self.build_impostometro_panel_impl = None

    def build_impostometro_tab(self):
        th = getattr(self, "theme", THEMES["modo_claro"])
        top_card = tk.Frame(
            self.tab_impostometro,
            bg=th["card_bg"],
            highlightbackground=th["card_border"],
            highlightthickness=1,
            padx=16,
            pady=12,
        )
        top_card.pack(fill="x", padx=8, pady=(8, 6))

        hdr = tk.Frame(top_card, bg=th["card_bg"])
        hdr.pack(fill="x")

        tk.Label(
            hdr,
            text=f"Impostômetro e Destinação dos Recursos — {CITY_NAME}/{CITY_UF}",
            bg=th["card_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 11, "bold"),
        ).pack(side="left")

        tk.Button(
            hdr,
            text="Abrir impostometro.com.br",
            command=lambda: webbrowser.open("https://impostometro.com.br/"),
            bg=th["card_bg"],
            fg=th["btn_primary_bg"],
            relief="flat",
            font=("Segoe UI", 9, "underline"),
            cursor="hand2",
        ).pack(side="right", padx=(10, 0))

        tk.Button(
            hdr,
            text="Atualizar Dados",
            command=self.refresh_impostometro_tab,
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=3,
            cursor="hand2",
        ).pack(side="right")

        self.imp_tab_status_var = tk.StringVar(
            value=f"Consultando arrecadação estimada de {CITY_NAME}/{CITY_UF} no Impostômetro..."
        )
        tk.Label(
            top_card,
            textvariable=self.imp_tab_status_var,
            bg=th["card_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(8, 2))

        self.imp_tab_note_var = tk.StringVar(
            value=(
                "Nota: O Impostômetro estima o total de tributos (federais, estaduais e municipais) pagos no município. "
                "A tabela abaixo mostra para onde o orçamento municipal apurado na base local está sendo revertido."
            )
        )
        tk.Label(
            top_card,
            textvariable=self.imp_tab_note_var,
            bg=th["card_bg"],
            fg=th["card_title"],
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
        ).pack(fill="x")

        self.tree_destino_impostos, self.destino_headers = self.create_treeview(
            self.tab_impostometro,
            [
                ("area", "Área de Destinação (Retorno ao Cidadão)", 260),
                ("qtd", "Qtd. Empenhos", 120),
                ("empenhado", "Valor Empenhado", 150),
                ("pago", "Valor Pago", 150),
                ("pct", "% do Total Pago", 120),
                ("principais", "Principais Credores / Aplicações", 460),
            ],
        )
        self.tree_destino_impostos.bind("<Double-1>", self.open_impostometro_area_details)

        self.refresh_impostometro_tab()

    def open_impostometro_area_details(self, event=None):
        sel = self.tree_destino_impostos.selection()
        if not sel:
            return
        vals = self.tree_destino_impostos.item(sel[0], "values")
        if not vals:
            return
        area = str(vals[0] or "").strip()
        if not area:
            return

        import auditoria_valores
        items = auditoria_valores.list_expenses_by_area(DATABASE_PATH, area, limit=500)
        total_emp = sum(float(x.get("amount_empenhado") or 0.0) for x in items)
        total_pag = sum(float(x.get("amount_pago") or 0.0) for x in items)
        portal_fallback = str(
            CITY_CONFIG.get("portal_prefeitura_base")
            or (PORTALS[0]["base_url"] if PORTALS else "https://impostometro.com.br/")
        ).strip()

        th = getattr(self, "theme", THEMES["modo_claro"])
        win = tk.Toplevel(self.root)
        win.title(f"Destino dos Impostos — {area}")
        win.geometry("1040x620")
        win.configure(bg=th["window_bg"])

        hdr = tk.Frame(
            win,
            bg=th["card_bg"],
            highlightbackground=th["card_border"],
            highlightthickness=1,
            padx=14,
            pady=10,
        )
        hdr.pack(fill="x", padx=10, pady=(10, 6))

        top_row = tk.Frame(hdr, bg=th["card_bg"])
        top_row.pack(fill="x")

        tk.Label(
            top_row,
            text=f"{area} — {len(items)} empenho(s) na base",
            bg=th["card_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 11, "bold"),
        ).pack(side="left")

        tk.Button(
            top_row,
            text="Abrir Portal da Transparência",
            command=lambda: webbrowser.open(portal_fallback),
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=10,
            pady=3,
            cursor="hand2",
        ).pack(side="right")

        tk.Label(
            hdr,
            text=(
                f"Total Empenhado: {format_amount(total_emp)}  |  Total Pago: {format_amount(total_pag)}  |  "
                "Duplo clique em qualquer empenho abaixo abre a origem oficial dos dados."
            ),
            bg=th["card_bg"],
            fg=th["card_title"],
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill="x", pady=(4, 6))

        search_row = tk.Frame(hdr, bg=th["card_bg"])
        search_row.pack(fill="x")
        tk.Label(
            search_row,
            text="Filtrar dentro da área:",
            bg=th["card_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 9),
        ).pack(side="left", padx=(0, 6))
        filter_var = tk.StringVar()
        entry_filter = tk.Entry(
            search_row,
            textvariable=filter_var,
            bg=th["window_bg"],
            fg=th["card_value"],
            relief="solid",
            bd=1,
            width=42,
            font=("Segoe UI", 9),
        )
        entry_filter.pack(side="left")

        table_container = tk.Frame(win, bg=th["window_bg"])
        table_container.pack(fill="both", expand=True, padx=10, pady=4)

        detail_tree, _ = self.create_treeview(
            table_container,
            [
                ("number", "Empenho", 100),
                ("date_text", "Data", 95),
                ("creditor", "Favorecido / Para onde foi", 280),
                ("amount_empenhado", "Empenhado", 125),
                ("amount_pago", "Pago", 125),
                ("descricao", "Finalidade / Histórico", 340),
                ("source", "Fonte de Origem", 220),
            ],
        )

        row_url_map = {}

        def _populate():
            q = (filter_var.get() or "").strip().lower()
            for child in detail_tree.get_children():
                detail_tree.delete(child)
            row_url_map.clear()
            idx_row = 0
            for it in items:
                blob = " ".join([
                    str(it.get("number") or ""),
                    str(it.get("creditor") or ""),
                    str(it.get("descricao") or ""),
                    str(it.get("historico") or ""),
                    str(it.get("source") or ""),
                ]).lower()
                if q and q not in blob:
                    continue
                fin = (it.get("descricao") or it.get("historico") or it.get("subelemento") or it.get("orgao") or "—")
                tag = "evenrow" if idx_row % 2 == 0 else "oddrow"
                iid = detail_tree.insert(
                    "",
                    "end",
                    values=(
                        it.get("number") or "S/N",
                        it.get("date_text") or it.get("year") or "—",
                        it.get("creditor") or "Não informado",
                        format_amount(it.get("amount_empenhado")),
                        format_amount(it.get("amount_pago")),
                        str(fin).strip(),
                        it.get("source") or "Portal da Transparência",
                    ),
                    tags=(tag,),
                )
                row_url_map[iid] = str(it.get("url") or "").strip()
                idx_row += 1

        filter_var.trace_add("write", lambda *_: _populate())
        _populate()

        def _open_selected_url(_ev=None):
            sel_d = detail_tree.selection()
            if not sel_d:
                messagebox.showinfo("Fonte Oficial", "Selecione um empenho na lista para abrir sua fonte oficial.", parent=win)
                return
            url = row_url_map.get(sel_d[0], "")
            if url:
                webbrowser.open(url)
            else:
                if messagebox.askyesno(
                    "Link direto ausente",
                    "Este registro não possui link direto salvo na base. Deseja abrir o Portal da Transparência do município?",
                    parent=win,
                ):
                    webbrowser.open(portal_fallback)

        detail_tree.bind("<Double-1>", _open_selected_url)

        footer = tk.Frame(win, bg=th["footer_bg"], padx=12, pady=8)
        footer.pack(fill="x")
        tk.Label(
            footer,
            text="Dica: clique duas vezes em qualquer empenho para abrir diretamente o comprovante na fonte oficial.",
            bg=th["footer_bg"],
            fg=th["footer_fg"],
            font=("Segoe UI", 9),
        ).pack(side="left")
        tk.Button(
            footer,
            text="Abrir Fonte Oficial do Empenho Selecionado",
            command=_open_selected_url,
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=4,
            cursor="hand2",
        ).pack(side="right")

    def refresh_impostometro_tab(self):
        # 1. Atualizar tabela de destinação a partir da base local SQLite
        try:
            import auditoria_valores
            summary = auditoria_valores.summarize_tax_destination(DATABASE_PATH)
            for item in self.tree_destino_impostos.get_children():
                self.tree_destino_impostos.delete(item)
            for idx, row in enumerate(summary.get("areas", [])):
                tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_destino_impostos.insert(
                    "",
                    "end",
                    values=(
                        row["area"],
                        str(row["qtd_empenhos"]),
                        format_amount(row["empenhado"]),
                        format_amount(row["pago"]),
                        f"{row['percentual']:.1f}%",
                        row["principais_destinos"],
                    ),
                    tags=(tag,),
                )
            tot_pag = format_amount(summary.get("total_pago"))
            tot_emp = format_amount(summary.get("total_empenhado"))
            self.imp_tab_note_var.set(
                f"Base local apurada — Total Empenhado: {tot_emp} | Total Pago: {tot_pag}. "
                "Clique duas vezes em qualquer área abaixo para ver os empenhos detalhados e abrir a fonte oficial."
            )
        except Exception as exc:
            logger.warning(f"Falha ao resumir destinação de impostos: {exc}")

        # 2. Atualizar contador do Impostômetro em segundo plano
        def _worker():
            try:
                import auditoria_valores
                data = auditoria_valores.fetch_impostometro_data(CITY_NAME, CITY_UF)
                if data.get("ok"):
                    mun_txt = format_amount(data.get("municipio_valor"))
                    inc_mun = format_amount(data.get("municipio_incremento_seg"))
                    est_txt = format_amount(data.get("estado_valor"))
                    ref = data.get("data_referencia") or "agora"
                    msg = (
                        f"Arrecadação acumulada no ano em {CITY_NAME}/{CITY_UF}: {mun_txt} "
                        f"(ritmo: +{inc_mun}/seg)  |  Estado ({CITY_UF}): {est_txt}  |  Ref.: {ref}"
                    )
                else:
                    msg = f"Impostômetro indisponível no momento: {data.get('erro') or 'sem resposta'}"
            except Exception as exc:
                msg = f"Não foi possível consultar o Impostômetro: {exc}"
            try:
                self.root.after(0, lambda m=msg: self.imp_tab_status_var.set(m))
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def build_shows_tab(self):
        th = getattr(self, "theme", THEMES["modo_claro"])
        self.shows_items_cache = []
        self.shows_filtered_rows = []
        self.shows_cmp_cache = []
        self.shows_cmp_rows = []
        self.shows_sort = {"col": None, "desc": False}
        self.shows_cmp_sort = {"col": "diff_pct", "desc": True}

        # Barra superior única e enxuta (1 linha apenas para deixar quase 100% da altura às tabelas)
        self.shows_card = tk.Frame(
            self.tab_shows,
            bg=th["card_bg"],
            highlightbackground=th["card_border"],
            highlightthickness=1,
            padx=12,
            pady=6,
        )
        self.shows_card.pack(fill="x", padx=6, pady=(6, 4))

        self.shows_hdr = tk.Frame(self.shows_card, bg=th["card_bg"])
        self.shows_hdr.pack(fill="x")

        self.shows_search_lbl = tk.Label(
            self.shows_hdr,
            text="Buscar:",
            bg=th["card_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 9, "bold"),
        )
        self.shows_search_lbl.pack(side="left", padx=(0, 6))

        self.shows_search_var = tk.StringVar()
        ent_search = tk.Entry(
            self.shows_hdr,
            textvariable=self.shows_search_var,
            bg=th["window_bg"],
            fg=th["card_value"],
            highlightbackground=th["card_border"],
            highlightthickness=1,
            relief="flat",
            width=24,
            font=("Segoe UI", 9),
        )
        ent_search.pack(side="left", padx=(0, 12), ipady=2)
        if hasattr(self, "theme_text_entries"):
            self.theme_text_entries.append(ent_search)
        self.shows_search_var.trace_add("write", lambda *_: (self.render_shows_cmp(), self.filter_shows_tree()))

        self.shows_summary_var = tk.StringVar(value="Carregando comparativo de shows...")
        self.shows_summary_lbl = tk.Label(
            self.shows_hdr,
            textvariable=self.shows_summary_var,
            bg=th["card_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        )
        self.shows_summary_lbl.pack(side="left", fill="x", expand=True)

        self.shows_btn_refresh = tk.Button(
            self.shows_hdr,
            text="Atualizar Cidades Similares",
            command=lambda: self.refresh_shows_tab(live_fetch=True),
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=4,
            cursor="hand2",
        )
        self.shows_btn_refresh.pack(side="right", padx=(8, 0))

        # Dois espaços amplos em sub-abas (tela cheia para leitura confortável)
        self.nb_shows = FluidRoundedNotebook(self.tab_shows, style="Sub.TNotebook", theme=th, app_ref=self)
        self.nb_shows.pack(fill="both", expand=True, padx=4, pady=(0, 4))

        self.tab_shows_cmp = ttk.Frame(self.nb_shows)
        self.tab_shows_all = ttk.Frame(self.nb_shows)
        self.nb_shows.add(self.tab_shows_cmp, text=f"  Mesmo Artista ({CITY_NAME} x Outras Cidades)  ")
        self.nb_shows.add(self.tab_shows_all, text=f"  Artistas em {CITY_NAME} & Cidades Similares  ")

        # --- Espaço 1: Comparativo Mesmo Artista x Outras Cidades (com opção de exibir todos na mesma tela) ---
        self.shows_cmp_bar = tk.Frame(
            self.tab_shows_cmp,
            bg=th["card_bg"],
            highlightbackground=th["card_border"],
            highlightthickness=1,
            padx=10,
            pady=4,
        )
        self.shows_cmp_bar.pack(fill="x", padx=4, pady=(4, 4))

        self.shows_cmp_bar_lbl = tk.Label(
            self.shows_cmp_bar,
            text="Exibir:",
            bg=th["card_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 9, "bold"),
        )
        self.shows_cmp_bar_lbl.pack(side="left", padx=(0, 6))

        self.shows_cmp_mode_var = tk.StringVar(value="Somente com comparação encontrada")
        self.shows_cmp_mode_combo = ttk.Combobox(
            self.shows_cmp_bar,
            textvariable=self.shows_cmp_mode_var,
            state="readonly",
            width=40,
            values=[
                "Somente com comparação encontrada",
                f"Todos os artistas de {CITY_NAME} (mesma tela)",
            ],
        )
        self.shows_cmp_mode_combo.pack(side="left")
        self.shows_cmp_mode_combo.bind("<<ComboboxSelected>>", lambda *_: self.render_shows_cmp())

        self.shows_cmp_hint_lbl = tk.Label(
            self.shows_cmp_bar,
            text="Clique no título de qualquer coluna para ordenar. Duplo clique na linha abre a ficha completa e o link oficial.",
            bg=th["card_bg"],
            fg=th["card_title"],
            font=("Segoe UI", 8),
        )
        self.shows_cmp_hint_lbl.pack(side="right")

        self.tree_shows_cmp, self.shows_cmp_headers = self.create_treeview(
            self.tab_shows_cmp,
            [
                ("artista", "Artista", 180),
                ("ano_local", f"Ano {CITY_NAME}", 75),
                ("valor_local", f"Pago em {CITY_NAME}", 120),
                ("per_capita_local", f"R$/hab. {CITY_NAME}", 95),
                ("cidade", "Outra Cidade", 150),
                ("populacao", "Pop. IBGE", 80),
                ("ano_cidade", "Ano Cidade", 75),
                ("valor_cidade", "Pago na Cidade", 120),
                ("per_capita_cidade", "R$/hab. Cidade", 95),
                ("diff_valor", "Diferença (R$)", 120),
                ("diff_pct", "Diferença (%)", 90),
                ("veredito", "Resultado", 280),
            ],
            sort_callback=self.on_sort_shows_cmp,
        )
        self.tree_shows_cmp.bind("<Double-1>", self.open_show_cmp_details)

        # --- Espaço 2: Artistas na cidade-base e shows das cidades similares ---
        self.shows_all_bar = tk.Frame(
            self.tab_shows_all,
            bg=th["card_bg"],
            highlightbackground=th["card_border"],
            highlightthickness=1,
            padx=10,
            pady=4,
        )
        self.shows_all_bar.pack(fill="x", padx=4, pady=(4, 4))

        self.shows_all_bar_lbl = tk.Label(
            self.shows_all_bar,
            text="Visualização:",
            bg=th["card_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 9, "bold"),
        )
        self.shows_all_bar_lbl.pack(side="left", padx=(0, 6))

        self.shows_scope_var = tk.StringVar(value="Todos (Base + Similares)")
        self.shows_scope_combo = ttk.Combobox(
            self.shows_all_bar,
            textvariable=self.shows_scope_var,
            state="readonly",
            width=30,
            values=[
                "Todos (Base + Similares)",
                f"Somente {CITY_NAME}/{CITY_UF}",
                "Somente Cidades Similares",
            ],
        )
        self.shows_scope_combo.pack(side="left")
        self.shows_scope_combo.bind("<<ComboboxSelected>>", self.filter_shows_tree)

        self.shows_all_hint_lbl = tk.Label(
            self.shows_all_bar,
            text="Clique na coluna para ordenar. Duplo clique abre a ficha e a fonte oficial.",
            bg=th["card_bg"],
            fg=th["card_title"],
            font=("Segoe UI", 8),
        )
        self.shows_all_hint_lbl.pack(side="right")

        self.tree_shows, self.shows_headers = self.create_treeview(
            self.tab_shows_all,
            [
                ("origem_label", "Origem", 115),
                ("cidade", "Município / UF", 150),
                ("populacao", "Pop. IBGE", 90),
                ("ano", "Ano", 55),
                ("artista", "Artista / Evento", 210),
                ("fornecedor", "Produtora / Fornecedor", 190),
                ("valor", "Valor (R$)", 125),
                ("per_capita", "R$ / Hab.", 90),
                ("comparativo", "Sinal / Comparativo", 260),
                ("fonte", "Fonte Oficial", 150),
            ],
            sort_callback=self.on_sort_shows,
        )
        self.tree_shows.bind("<Double-1>", self.open_show_details)

        self.refresh_shows_tab(live_fetch=False)

    _SHOWS_NUMERIC_COLS = {
        "populacao", "valor", "per_capita", "ano", "ano_local", "ano_cidade",
        "valor_local", "valor_cidade", "diff_valor", "diff_pct",
        "per_capita_local", "per_capita_cidade",
    }

    def _shows_sort_key(self, item, col):
        if col in self._SHOWS_NUMERIC_COLS:
            try:
                return float(str(item.get(col) or 0).replace(",", "."))
            except (TypeError, ValueError):
                return 0.0
        return normalize(str(item.get(col) or ""))

    def on_sort_shows(self, col):
        st = self.shows_sort
        st["desc"] = (not st["desc"]) if st["col"] == col else False
        st["col"] = col
        self.update_tree_headers(self.tree_shows, self.shows_headers, st["col"], st["desc"])
        self.filter_shows_tree()

    def on_sort_shows_cmp(self, col):
        st = self.shows_cmp_sort
        st["desc"] = (not st["desc"]) if st["col"] == col else False
        st["col"] = col
        self.update_tree_headers(self.tree_shows_cmp, self.shows_cmp_headers, st["col"], st["desc"])
        self.render_shows_cmp()

    def _apply_shows_report(self, report):
        if not report or not hasattr(self, "tree_shows"):
            return
        self.shows_items_cache = list(report.get("items") or [])
        self.shows_cmp_cache = list(report.get("artist_comparison") or [])
        summary = report.get("summary") or {}
        target = report.get("target") or {}
        target_pop_txt = f"{int(target.get('pop') or 0):,}".replace(",", ".")

        self.shows_summary_var.set(
            f"{CITY_NAME}/{CITY_UF} ({target_pop_txt} hab.): {summary.get('local_count', 0)} show(s) = "
            f"{format_amount(summary.get('local_total'))} ({format_amount(summary.get('local_per_capita'))}/hab.)  |  "
            f"Comparações mesmo artista: {summary.get('artist_matches', 0)} ({summary.get('artists_compared', 0)} artistas) — "
            f"{CITY_NAME} pagou + em {summary.get('paid_more_here', 0)} e - em {summary.get('paid_less_here', 0)}"
        )
        if hasattr(self, "nb_shows"):
            try:
                self.nb_shows.tab(self.tab_shows_cmp, text=f"  Mesmo Artista ({len(self.shows_cmp_cache)})  ")
                self.nb_shows.tab(self.tab_shows_all, text=f"  Artistas em {CITY_NAME} & Similares ({len(self.shows_items_cache)})  ")
            except Exception:
                pass
        self.render_shows_cmp()
        self.filter_shows_tree()

    def render_shows_cmp(self):
        if not hasattr(self, "tree_shows_cmp"):
            return
        q = normalize(self.shows_search_var.get() if hasattr(self, "shows_search_var") else "")
        mode = self.shows_cmp_mode_var.get() if hasattr(self, "shows_cmp_mode_var") else "Somente com comparação encontrada"
        include_all_local = mode.startswith("Todos os artistas")

        source_rows = list(getattr(self, "shows_cmp_cache", []))
        if include_all_local:
            matched_local = {
                (normalize(r.get("artista")), str(r.get("ano_local") or ""), round(float(r.get("valor_local") or 0.0), 2))
                for r in source_rows
            }
            for sh in getattr(self, "shows_items_cache", []):
                if sh.get("origem") != "local":
                    continue
                sig_a = (normalize(sh.get("artista")), str(sh.get("ano") or ""), round(float(sh.get("valor") or 0.0), 2))
                sig_b = (normalize(sh.get("artista_busca")), str(sh.get("ano") or ""), round(float(sh.get("valor") or 0.0), 2))
                if sig_a in matched_local or sig_b in matched_local:
                    continue
                source_rows.append({
                    "artista": sh.get("artista") or "",
                    "ano_local": sh.get("ano") or "—",
                    "valor_local": sh.get("valor") or 0.0,
                    "per_capita_local": sh.get("per_capita") or 0.0,
                    "cidade": "—",
                    "populacao": 0,
                    "ano_cidade": "—",
                    "valor_cidade": 0.0,
                    "per_capita_cidade": 0.0,
                    "diff_valor": 0.0,
                    "diff_pct": 0.0,
                    "veredito": sh.get("comparativo") or "Sem outro município localizado",
                    "_local_row": sh,
                })

        rows = []
        for item in source_rows:
            if q:
                blob = normalize(" ".join([
                    str(item.get("artista") or ""), str(item.get("cidade") or ""),
                    str(item.get("veredito") or ""), str(item.get("fornecedor") or ""),
                ]))
                if q not in blob:
                    continue
            rows.append(item)
        col = self.shows_cmp_sort.get("col")
        if col:
            rows.sort(key=lambda r: self._shows_sort_key(r, col), reverse=bool(self.shows_cmp_sort.get("desc")))
        self.shows_cmp_rows = rows
        self.tree_shows_cmp.delete(*self.tree_shows_cmp.get_children())
        for idx, it in enumerate(rows):
            tag = "evenrow" if idx % 2 == 0 else "oddrow"
            has_peer = str(it.get("cidade") or "—") != "—"
            diff = float(it.get("diff_valor") or 0.0)
            sign = "+" if diff > 0 else ("-" if diff < 0 else "")
            self.tree_shows_cmp.insert(
                "",
                "end",
                iid=str(idx),
                tags=(tag,),
                values=(
                    it.get("artista") or "",
                    it.get("ano_local") or "—",
                    format_amount(it.get("valor_local")),
                    format_amount(it.get("per_capita_local")),
                    it.get("cidade") or "—",
                    f"{int(it.get('populacao') or 0):,}".replace(",", ".") if has_peer else "—",
                    it.get("ano_cidade") or "—",
                    format_amount(it.get("valor_cidade")) if has_peer else "—",
                    format_amount(it.get("per_capita_cidade")) if has_peer else "—",
                    f"{sign}{format_amount(abs(diff))}" if has_peer else "—",
                    f"{float(it.get('diff_pct') or 0.0):+.0f}%" if has_peer else "—",
                    it.get("veredito") or "",
                ),
            )

    def filter_shows_tree(self, *args):
        if not hasattr(self, "tree_shows"):
            return
        scope = self.shows_scope_var.get() if hasattr(self, "shows_scope_var") else "Todos (Base + Similares)"
        q = normalize(self.shows_search_var.get() if hasattr(self, "shows_search_var") else "")

        rows = []
        for item in getattr(self, "shows_items_cache", []):
            if scope.startswith("Somente ") and scope != "Somente Cidades Similares":
                if item.get("origem") != "local":
                    continue
            elif scope == "Somente Cidades Similares":
                if item.get("origem") != "similar":
                    continue
            if q:
                blob = normalize(" ".join([
                    str(item.get("cidade") or ""),
                    str(item.get("artista") or ""),
                    str(item.get("fornecedor") or ""),
                    str(item.get("objeto") or ""),
                    str(item.get("comparativo") or ""),
                ]))
                if q not in blob:
                    continue
            rows.append(item)

        col = self.shows_sort.get("col")
        if col:
            rows.sort(key=lambda r: self._shows_sort_key(r, col), reverse=bool(self.shows_sort.get("desc")))

        self.shows_filtered_rows = rows
        self.tree_shows.delete(*self.tree_shows.get_children())
        for idx, item in enumerate(rows):
            tag = "evenrow" if idx % 2 == 0 else "oddrow"
            pop_txt = f"{int(item.get('populacao') or 0):,}".replace(",", ".")
            self.tree_shows.insert(
                "",
                "end",
                iid=str(idx),
                tags=(tag,),
                values=(
                    item.get("origem_label") or ("Município Base" if item.get("origem") == "local" else "Cidade Similar"),
                    item.get("cidade") or "",
                    pop_txt,
                    item.get("ano") or "—",
                    item.get("artista") or "",
                    item.get("fornecedor") or "",
                    format_amount(item.get("valor")),
                    format_amount(item.get("per_capita")),
                    item.get("comparativo") or "",
                    item.get("fonte") or "",
                ),
            )

    def refresh_shows_tab(self, live_fetch=False):
        if not hasattr(self, "tree_shows"):
            return
        if not live_fetch:
            try:
                import auditoria_shows
                report = auditoria_shows.build_shows_comparison_report(
                    str(DATABASE_PATH),
                    city_ibge=CITY_IBGE,
                    city_name=CITY_NAME,
                    city_uf=CITY_UF,
                )
                self._apply_shows_report(report)
            except Exception as exc:
                logger.warning(f"Falha ao carregar comparativo local de shows: {exc}")
            return

        if hasattr(self, "shows_btn_refresh"):
            self.shows_btn_refresh.configure(state="disabled", text="Consultando Diários Oficiais...")
        self.shows_summary_var.set(f"Consultando cidades similares a {CITY_NAME}/{CITY_UF} e pesquisando cada artista nos Diários Oficiais...")

        def _worker():
            try:
                import auditoria_shows

                def _prog(msg):
                    try:
                        self.root.after(0, lambda m=msg: self.shows_summary_var.set(m))
                    except Exception:
                        pass

                report = auditoria_shows.refresh_peer_shows_cache(
                    str(DATABASE_PATH),
                    city_ibge=CITY_IBGE,
                    city_name=CITY_NAME,
                    city_uf=CITY_UF,
                    max_cities=8,
                    max_details_per_city=5,
                    progress_cb=_prog,
                )
                err = ""
            except Exception as exc:
                report = None
                err = str(exc)

            def _done():
                if hasattr(self, "shows_btn_refresh"):
                    self.shows_btn_refresh.configure(
                        state="normal",
                        text="Atualizar Cidades Similares",
                    )
                if report:
                    self._apply_shows_report(report)
                    try:
                        all_c = load_contracts_from_db(ALL_YEARS)
                        all_g = load_gazettes_from_db(ALL_YEARS)
                        new_alerts = generate_explainable_alerts(all_c, all_g)
                        replace_alerts(new_alerts)
                        self.alerts = new_alerts
                        self.render_alerts()
                        self.kpi_alertas_var.set(f"{len(self.alerts)} Sinais de Atenção")
                    except Exception:
                        pass
                else:
                    self.shows_summary_var.set(f"Não foi possível consultar agora: {err}")

            try:
                self.root.after(0, _done)
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def open_show_cmp_details(self, event=None):
        sel = self.tree_shows_cmp.selection() if hasattr(self, "tree_shows_cmp") else ()
        if not sel:
            return
        try:
            it = self.shows_cmp_rows[int(sel[0])]
        except Exception:
            return
        if it.get("_local_row"):
            self.open_show_details(row=it["_local_row"])
            return
        row = {
            "origem_label": f"Cidade Similar (comparação com {CITY_NAME})",
            "cidade": it.get("cidade"),
            "populacao": it.get("populacao"),
            "ano": it.get("ano_cidade"),
            "date_text": it.get("date_text"),
            "artista": it.get("artista"),
            "fornecedor": it.get("fornecedor"),
            "cnpj": it.get("cnpj"),
            "modalidade": it.get("modalidade"),
            "valor": it.get("valor_cidade"),
            "per_capita": it.get("per_capita_cidade"),
            "comparativo": (
                f"{it.get('veredito')} | {CITY_NAME} ({it.get('ano_local')}): {format_amount(it.get('valor_local'))} "
                f"= {format_amount(it.get('per_capita_local'))}/hab."
            ),
            "fonte": it.get("fonte"),
            "objeto": it.get("objeto"),
            "url": it.get("url"),
        }
        self.open_show_details(row=row)

    def open_show_details(self, event=None, row=None):
        if row is None:
            sel = self.tree_shows.selection() if hasattr(self, "tree_shows") else ()
            if not sel:
                return
            try:
                row = self.shows_filtered_rows[int(sel[0])]
            except Exception:
                return

        th = getattr(self, "theme", THEMES["modo_claro"])
        win = tk.Toplevel(self.root)
        win.title(f"Ficha de Show — {row.get('artista') or 'Atração'}")
        win.geometry("760x520")
        win.configure(bg=th["window_bg"])

        box = tk.Frame(
            win,
            bg=th["card_bg"],
            highlightbackground=th["card_border"],
            highlightthickness=1,
            padx=16,
            pady=14,
        )
        box.pack(fill="both", expand=True, padx=12, pady=12)

        tk.Label(
            box,
            text=f"{row.get('artista') or 'Atração'} — {row.get('cidade') or ''}",
            bg=th["card_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 12, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        pop_txt = f"{int(row.get('populacao') or 0):,}".replace(",", ".")
        fields = [
            ("Origem", row.get("origem_label") or ""),
            ("Município / População (IBGE)", f"{row.get('cidade')} ({pop_txt} habitantes)"),
            ("Ano / Data", f"{row.get('ano') or '—'} | {row.get('date_text') or '—'}"),
            ("Produtora / Contratada", f"{row.get('fornecedor') or '—'} (CNPJ: {row.get('cnpj') or 'Não informado'})"),
            ("Modalidade", row.get("modalidade") or "—"),
            ("Valor Contratado", f"{format_amount(row.get('valor'))} ({format_amount(row.get('per_capita'))} por habitante)"),
            ("Análise Comparativa", row.get("comparativo") or "—"),
            ("Fonte Oficial", row.get("fonte") or "—"),
            ("Objeto do Contrato / Extrato", row.get("objeto") or "—"),
            ("URL Oficial", row.get("url") or "Não informada"),
        ]

        txt = tk.Text(
            box,
            wrap="word",
            height=16,
            bg=th["window_bg"],
            fg=th["card_value"],
            relief="solid",
            bd=1,
            font=("Segoe UI", 9),
            padx=10,
            pady=8,
        )
        for k, v in fields:
            txt.insert("end", f"{k}: {v}\n\n")
        txt.configure(state="disabled")
        txt.pack(fill="both", expand=True, pady=(0, 10))

        foot = tk.Frame(box, bg=th["card_bg"])
        foot.pack(fill="x")
        url_val = str(row.get("url") or "").strip()
        tk.Button(
            foot,
            text="Abrir Fonte Oficial no Navegador",
            command=lambda u=url_val: webbrowser.open(u) if u.startswith("http") else messagebox.showinfo("Fonte Oficial", "Este registro não possui URL direta.", parent=win),
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=5,
            cursor="hand2",
        ).pack(side="right")
        tk.Button(
            foot,
            text="Fechar",
            command=win.destroy,
            bg=th["btn_cancel_bg"],
            fg=th["btn_cancel_fg"],
            relief="flat",
            font=("Segoe UI", 9),
            padx=12,
            pady=5,
            cursor="hand2",
        ).pack(side="right", padx=(0, 8))

    def build_impostometro_panel(self, parent):
        th = getattr(self, "theme", THEMES["modo_claro"])
        box = tk.Frame(
            parent,
            bg=th["card_bg"],
            highlightbackground=th["card_border"],
            highlightthickness=1,
            padx=14,
            pady=10,
        )
        box.pack(fill="x", padx=8, pady=(0, 8))

        top = tk.Frame(box, bg=th["card_bg"])
        top.pack(fill="x")

        tk.Label(
            top,
            text=f"Impostômetro Municipal — {CITY_NAME}/{CITY_UF} (impostometro.com.br)",
            bg=th["card_bg"],
            fg=th["card_value"],
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

        btn_open = tk.Button(
            top,
            text="Abrir impostometro.com.br",
            command=lambda: webbrowser.open("https://impostometro.com.br/"),
            bg=th["card_bg"],
            fg=th["btn_primary_bg"],
            relief="flat",
            font=("Segoe UI", 9, "underline"),
            cursor="hand2",
        )
        btn_open.pack(side="right", padx=(8, 0))

        btn_refresh = tk.Button(
            top,
            text="Atualizar",
            command=self.refresh_impostometro_async,
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            relief="flat",
            font=("Segoe UI", 8, "bold"),
            padx=10,
            pady=2,
            cursor="hand2",
        )
        btn_refresh.pack(side="right")

        self.impostometro_var = tk.StringVar(
            value=f"Consultando arrecadação estimada de {CITY_NAME}/{CITY_UF} e {CITY_UF} no Impostômetro..."
        )
        tk.Label(
            box,
            textvariable=self.impostometro_var,
            bg=th["card_bg"],
            fg=th["card_title"],
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
        ).pack(fill="x", pady=(6, 0))

        self.refresh_impostometro_async()

    def refresh_impostometro_async(self):
        def _worker():
            try:
                import auditoria_valores
                data = auditoria_valores.fetch_impostometro_data(CITY_NAME, CITY_UF)
                if data.get("ok"):
                    mun_txt = format_amount(data.get("municipio_valor"))
                    inc_mun = format_amount(data.get("municipio_incremento_seg"))
                    est_txt = format_amount(data.get("estado_valor"))
                    ref = data.get("data_referencia") or "agora"
                    msg = (
                        f"Arrecadação acumulada no ano em {CITY_NAME}/{CITY_UF}: {mun_txt} "
                        f"(ritmo: {inc_mun}/seg)  |  Estado ({CITY_UF}): {est_txt}  |  Referência: {ref}"
                    )
                else:
                    msg = f"Impostômetro indisponível no momento: {data.get('erro') or 'sem resposta'}"
            except Exception as exc:
                msg = f"Não foi possível consultar o Impostômetro: {exc}"
            try:
                self.root.after(0, lambda m=msg: self.impostometro_var.set(m))
            except Exception:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def build_atricon_panel(self, parent):
        atricon_frame = tk.LabelFrame(
            parent,
            text=" ⚖️ Diagnóstico Oficial de Transparência — Radar ATRICON / PNTP (Tribunais de Contas) ",
            bg="#FFFFFF",
            fg="#102A45",
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=10,
            relief="groove",
            bd=1,
        )
        atricon_frame.pack(fill="x", padx=10, pady=(10, 8))

        intro_text = (
            "O Radar da Transparência Pública (ATRICON / TCE-MG) avalia anualmente o cumprimento da Lei de Acesso à Informação (LAI) "
            "e a qualidade dos portais públicos municipais. Abaixo estão os índices oficiais auditados de Pirapora/MG:"
        )
        tk.Label(
            atricon_frame,
            text=intro_text,
            bg="#FFFFFF",
            fg="#546E7A",
            font=("Segoe UI", 9),
            justify="left",
            wraplength=1200,
        ).pack(anchor="w", pady=(0, 8))

        cards_frame = tk.Frame(atricon_frame, bg="#FFFFFF")
        cards_frame.pack(fill="x", expand=True)

        # Card 1: Câmara Municipal de Pirapora
        card_camara = tk.Frame(cards_frame, bg="#F0F4F8", padx=12, pady=10, relief="solid", bd=1)
        card_camara.pack(side="left", fill="both", expand=True, padx=(0, 6))

        tk.Label(
            card_camara,
            text="PODER LEGISLATIVO — CÂMARA MUNICIPAL",
            bg="#F0F4F8",
            fg="#102A45",
            font=("Georgia", 10, "bold"),
        ).pack(anchor="w")

        tk.Label(
            card_camara,
            text="Índice PNTP: 61,15% | Classificação: Nível Intermediário\n"
                 "• Critérios Essenciais: 100% atendidos.\n"
                 "• Pontos de Atenção / Não Atendidos: Falta de exportação em dados abertos (CSV/JSON), "
                 "detalhamento pormenorizado de diárias de viagens e publicação integral de empenhos.",
            bg="#F0F4F8",
            fg="#37474F",
            font=("Segoe UI", 9),
            justify="left",
        ).pack(anchor="w", pady=(4, 8))

        btn_box1 = tk.Frame(card_camara, bg="#F0F4F8")
        btn_box1.pack(anchor="w")

        tk.Button(
            btn_box1,
            text="Abrir Radar ATRICON da Câmara (e=9415)",
            command=lambda: webbrowser.open(URL_ATRICON_CAMARA),
            bg="#152E24",
            fg="#FAF7F0",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
        ).pack(side="left", padx=(0, 6))

        tk.Button(
            btn_box1,
            text="Portal da Câmara (pirapora.mg.leg.br)",
            command=lambda: webbrowser.open(URL_CAMARA_PORTAL),
            bg="#E8E1D3",
            fg="#16221D",
            font=("Segoe UI", 9),
            relief="flat",
            padx=10,
            pady=4,
            cursor="hand2",
        ).pack(side="left")

        # Card 2: Prefeitura Municipal de Pirapora
        card_pref = tk.Frame(cards_frame, bg="#F0F4F8", padx=12, pady=10, relief="solid", bd=1)
        card_pref.pack(side="left", fill="both", expand=True, padx=(6, 0))

        tk.Label(
            card_pref,
            text="🏢 PODER EXECUTIVO — PREFEITURA MUNICIPAL",
            bg="#F0F4F8",
            fg="#102A45",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")

        tk.Label(
            card_pref,
            text="Índice PNTP: 62,80% | Classificação: Nível Intermediário\n"
                 "• Dimensão Crítica: Licitações, Contratos e Recursos Humanos.\n"
                 "• Pontos de Atenção / Não Atendidos: Tempestividade no PNCP, publicação completa de editais, "
                 "justificativas de dispensas e acompanhamento de aditivos.",
            bg="#F0F4F8",
            fg="#37474F",
            font=("Segoe UI", 9),
            justify="left",
        ).pack(anchor="w", pady=(4, 8))

        btn_box2 = tk.Frame(card_pref, bg="#F0F4F8")
        btn_box2.pack(anchor="w")

        tk.Button(
            btn_box2,
            text="🌐 Abrir Radar ATRICON da Prefeitura",
            command=lambda: webbrowser.open(URL_ATRICON_PREFEITURA),
            bg="#1C65B2",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
        ).pack(side="left", padx=(0, 6))

        tk.Button(
            btn_box2,
            text="🏢 Portal da Prefeitura (pirapora.mg.gov.br)",
            command=lambda: webbrowser.open(URL_PORTAL_BASE),
            bg="#ECEFF1",
            fg="#102A45",
            font=("Segoe UI", 9),
            relief="groove",
            padx=8,
            pady=3,
            cursor="hand2",
        ).pack(side="left")

    # =========================================================================
    # EIXO 4: EMENDAS IMPOSITIVAS & TRANSFEREGOV (PIX / ESTADUAL / MUNICIPAL)
    # =========================================================================

    def build_emendas_tab(self):
        """Constrói a interface completa do Eixo de Emendas Impositivas e TransfereGov."""
        parent = self.tab_emendas_todas
        th = self.theme

        # Banner Superior
        header = tk.Frame(parent, bg=th["banner_bg"], padx=12, pady=6)
        header.pack(fill="x")
        em_title = tk.Label(
            header,
            text="DESTINAÇÃO DE EMENDAS IMPOSITIVAS & TRANSFEREGOV • MUNICIPAL, ESTADUAL E FEDERAL (PIX)",
            bg=th["banner_bg"],
            fg=th["banner_fg"],
            font=("Georgia", 10, "bold"),
        )
        em_title.pack(side="left")
        self.emendas_stats_var = tk.StringVar(value="")
        em_stats = tk.Label(
            header,
            textvariable=self.emendas_stats_var,
            bg=th["banner_bg"],
            fg=th["banner_sub_fg"],
            font=("Segoe UI", 9, "bold"),
        )
        em_stats.pack(side="right")
        self.theme_tab_banners.append((header, em_title, em_stats))

        # Faixa de Mini-KPIs das Emendas
        em_kpi_frame = tk.Frame(parent, bg=th["card_bg"], padx=10, pady=4, relief="solid", bd=1, highlightbackground=th["card_border"])
        em_kpi_frame.pack(fill="x", padx=10, pady=(6, 4))

        self.kpi_em_total_var = tk.StringVar(value="0 Emendas")
        self.kpi_em_valor_var = tk.StringVar(value="R$ 0,00")
        self.kpi_em_recebido_var = tk.StringVar(value="R$ 0,00")
        self.kpi_em_pix_var = tk.StringVar(value="0 Pix Federal")
        self.kpi_em_alerta_var = tk.StringVar(value="0 com Alerta")

        em_kpis = [
            ("TOTAL DE EMENDAS", self.kpi_em_total_var, "#2563EB"),
            ("VALOR DESTINADO", self.kpi_em_valor_var, "#16A34A"),
            ("VALOR RECEBIDO", self.kpi_em_recebido_var, "#0EA5E9"),
            ("TRANSFERÊNCIAS PIX", self.kpi_em_pix_var, "#9333EA"),
            ("SINAIS DE ATENÇÃO", self.kpi_em_alerta_var, "#DC2626"),
        ]
        for lbl, var, bar_col in em_kpis:
            c = tk.Frame(em_kpi_frame, bg=th["card_bg"], relief="solid", bd=1, highlightbackground=th["card_border"])
            c.pack(side="left", fill="both", expand=True, padx=3)
            b = tk.Frame(c, bg=bar_col, width=4)
            b.pack(side="left", fill="y")
            ci = tk.Frame(c, bg=th["card_bg"], padx=6, pady=2)
            ci.pack(side="left", fill="both", expand=True)
            tk.Label(ci, text=lbl, bg=th["card_bg"], fg=th["card_title"], font=("Segoe UI", 7, "bold")).pack(anchor="w")
            tk.Label(ci, textvariable=var, bg=th["card_bg"], fg=th["card_value"], font=("Segoe UI", 9, "bold")).pack(anchor="w")

        # Barra de Pesquisa e Filtros
        search_bar = tk.Frame(parent, bg=th["filter_bar_bg"], padx=10, pady=6, relief="solid", bd=1, highlightbackground=th["filter_bar_border"])
        search_bar.pack(fill="x", padx=10, pady=(2, 6))

        row1 = tk.Frame(search_bar, bg=th["filter_bar_bg"])
        row1.pack(fill="x", pady=(0, 4))
        row2 = tk.Frame(search_bar, bg=th["filter_bar_bg"])
        row2.pack(fill="x")

        # Filtro Ano (Opcional)
        tk.Label(row1, text="Ano:", bg=th["filter_bar_bg"], font=("Segoe UI", 9, "bold"), fg=th["card_value"]).pack(side="left", padx=(0, 4))
        em_years_default = [ALL_YEARS] + [str(y) for y in range(max(CURRENT_YEAR, 2026), 2019, -1)]
        self.filtro_emenda_ano = ttk.Combobox(
            row1,
            values=em_years_default,
            width=14,
            state="readonly",
            font=("Segoe UI", 9),
        )
        self.filtro_emenda_ano.set(ALL_YEARS)
        self.filtro_emenda_ano.pack(side="left", padx=(0, 8))
        self.filtro_emenda_ano.bind("<<ComboboxSelected>>", lambda e: self.apply_emendas_filters())

        # Filtro Nível
        tk.Label(row1, text="Esfera:", bg=th["filter_bar_bg"], font=("Segoe UI", 9, "bold"), fg=th["card_value"]).pack(side="left", padx=(0, 4))
        self.filtro_emenda_nivel = ttk.Combobox(
            row1,
            values=["Todas", "Municipal (Vereadores)", "Estadual (Deputados MG)", "Federal (Deputados / Senadores / Pix)"],
            width=22,
            state="readonly",
            font=("Segoe UI", 9),
        )
        self.filtro_emenda_nivel.set("Todas")
        self.filtro_emenda_nivel.pack(side="left", padx=(0, 8))
        self.filtro_emenda_nivel.bind("<<ComboboxSelected>>", lambda e: self.apply_emendas_filters())

        # Filtro Parlamentar / Autor
        tk.Label(row1, text="Autor / Vereador:", bg=th["filter_bar_bg"], font=("Segoe UI", 9), fg=th["card_value"]).pack(side="left", padx=(4, 4))
        self.filtro_emenda_parl = tk.Entry(row1, width=20, font=("Segoe UI", 9), bg=th["window_bg"], fg=th["card_value"], relief="solid", bd=1)
        self.filtro_emenda_parl.pack(side="left", padx=(0, 8))
        self.filtro_emenda_parl.bind("<Return>", lambda e: self.apply_emendas_filters())
        self.filtro_emenda_parl.bind("<KP_Enter>", lambda e: self.apply_emendas_filters())
        self.filtro_emenda_parl.bind("<KeyRelease>", lambda e: self.apply_emendas_filters())

        # Filtro Fornecedor / Beneficiário / Objeto / Termo
        tk.Label(row1, text="Fornecedor / Objeto / Termo:", bg=th["filter_bar_bg"], font=("Segoe UI", 9), fg=th["card_value"]).pack(side="left", padx=(4, 4))
        self.filtro_emenda_termo = tk.Entry(row1, width=24, font=("Segoe UI", 9), bg=th["window_bg"], fg=th["card_value"], relief="solid", bd=1)
        self.filtro_emenda_termo.pack(side="left", padx=(0, 8))
        self.filtro_emenda_termo.bind("<Return>", lambda e: self.apply_emendas_filters())
        self.filtro_emenda_termo.bind("<KP_Enter>", lambda e: self.apply_emendas_filters())
        self.filtro_emenda_termo.bind("<KeyRelease>", lambda e: self.apply_emendas_filters())

        # Filtro Alerta
        tk.Label(row1, text="Alerta:", bg=th["filter_bar_bg"], font=("Segoe UI", 9), fg=th["card_value"]).pack(side="left", padx=(4, 4))
        self.filtro_emenda_alerta = ttk.Combobox(
            row1,
            values=["Todos", "Apenas c/ Alerta (Shows/Festas/Atenção)", "Regulares"],
            width=20,
            state="readonly",
            font=("Segoe UI", 9),
        )
        self.filtro_emenda_alerta.set("Todos")
        self.filtro_emenda_alerta.pack(side="left", padx=(0, 4))
        self.filtro_emenda_alerta.bind("<<ComboboxSelected>>", lambda e: self.apply_emendas_filters())

        self.theme_text_entries.extend([self.filtro_emenda_parl, self.filtro_emenda_termo])

        tk.Button(
            row2,
            text="Filtrar [Enter]",
            command=self.apply_emendas_filters,
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
        ).pack(side="left", padx=(0, 4))

        tk.Button(
            row2,
            text="Limpar Filtros",
            command=self.clear_emendas_filters,
            bg=th["card_bg"],
            fg=th["card_title"],
            font=("Segoe UI", 8),
            relief="solid",
            bd=1,
            highlightbackground=th["card_border"],
            padx=8,
            pady=3,
            cursor="hand2",
        ).pack(side="left", padx=4)

        tk.Button(
            row2,
            text="📊 Exportar XLSX",
            command=lambda: export_xlsx(
                self.displayed_emendas,
                self.root,
                "emendas_impositivas_pirapora.xlsx",
                title="Emendas Impositivas e Parlamentares — Pirapora/MG",
                columns=EMENDAS_EXPORT_COLUMNS,
            ),
            bg="#15803D",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
        ).pack(side="left", padx=4)

        tk.Button(
            row2,
            text="📄 Exportar PDF",
            command=lambda: export_pdf(
                self.displayed_emendas,
                self.root,
                "emendas_impositivas_pirapora.pdf",
                title="Emendas Impositivas e Parlamentares — Pirapora/MG",
                columns=EMENDAS_EXPORT_COLUMNS,
            ),
            bg="#B91C1C",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
        ).pack(side="left", padx=4)

        tk.Button(
            row2,
            text="🌐 Abrir TransfereGov Oficial",
            command=lambda: webbrowser.open("https://portaldatransparencia.gov.br/transferencias/especiais"),
            bg="#2563EB",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            padx=10,
            pady=3,
            cursor="hand2",
        ).pack(side="right", padx=4)

        # Tabela Principal de Emendas
        self.tree_emendas, self.emendas_headers = self.create_treeview(
            parent,
            [
                ("ano", "Ano", 65),
                ("nivel", "Esfera", 95),
                ("parlamentar", "Parlamentar (Autor)", 220),
                ("partido", "Partido", 80),
                ("tipo_emenda", "Tipo / Modalidade", 140),
                ("identificacao", "Nº / Identificação", 140),
                ("valor", "Valor Indicado (R$)", 135),
                ("recebido", "Recebido em Conta (R$)", 140),
                ("empenhado", "Empenhado (R$)", 135),
                ("pago", "Pago (R$)", 125),
                ("beneficiario", "Beneficiário / Fornecedor", 250),
                ("situacao", "Situação / Pagamento", 220),
                ("objeto", "Objeto / Destinação Oficial", 380),
                ("sinal", "Sinal de Auditoria / Aplicação", 230),
                ("fonte", "Fonte Primária", 190),
            ],
            sort_callback=self.on_sort_emendas,
        )
        self.tree_emendas.bind("<Double-1>", self.open_emenda_details)

        # Conectar sub-abas do eixo de emendas para filtrar automaticamente por esfera
        def on_subtab_emendas_change(event):
            try:
                selected_tab = self.nb_emendas.select()
                tab_text = self.nb_emendas.tab(selected_tab, "text").lower()
                if any(k in tab_text for k in ("municipal", "municipais", "vereador")):
                    self.filtro_emenda_nivel.set("Municipal (Vereadores)")
                elif any(k in tab_text for k in ("estadual", "estaduais", "almg")):
                    self.filtro_emenda_nivel.set("Estadual (Deputados MG)")
                elif any(k in tab_text for k in ("federal", "federais", "pix", "transferegov")):
                    self.filtro_emenda_nivel.set("Federal (Deputados / Senadores / Pix)")
                else:
                    self.filtro_emenda_nivel.set("Todas")
                self.apply_emendas_filters()
            except Exception:
                pass

        self.nb_emendas.bind("<<NotebookTabChanged>>", on_subtab_emendas_change)

    def clear_emendas_filters(self):
        if hasattr(self, "filtro_emenda_ano"):
            self.filtro_emenda_ano.set(ALL_YEARS)
        if hasattr(self, "filtro_emenda_nivel"):
            self.filtro_emenda_nivel.set("Todas")
        if hasattr(self, "filtro_emenda_parl"):
            self.filtro_emenda_parl.delete(0, tk.END)
        if hasattr(self, "filtro_emenda_alerta"):
            self.filtro_emenda_alerta.set("Todos")
        if hasattr(self, "filtro_emenda_termo"):
            self.filtro_emenda_termo.delete(0, tk.END)
        self.apply_emendas_filters()

    def on_sort_emendas(self, col):
        if getattr(self, "emenda_sort_col", None) == col:
            self.emenda_sort_desc = not getattr(self, "emenda_sort_desc", False)
        else:
            self.emenda_sort_col = col
            self.emenda_sort_desc = (col in ("valor", "recebido", "empenhado", "liquidado", "pago"))
        self.apply_emendas_filters()

    def apply_emendas_filters(self):
        all_emendas = getattr(self, "emendas", [])
        if hasattr(self, "filtro_emenda_ano"):
            avail_years = sorted(
                {str(x.get("ano") or "").strip() for x in all_emendas if str(x.get("ano") or "").strip()},
                reverse=True,
            )
            year_opts = [ALL_YEARS] + (avail_years if avail_years else [str(y) for y in range(max(CURRENT_YEAR, 2026), 2019, -1)])
            cur_year_sel = self.filtro_emenda_ano.get() or ALL_YEARS
            self.filtro_emenda_ano["values"] = year_opts
            if cur_year_sel not in year_opts:
                self.filtro_emenda_ano.set(ALL_YEARS)

        f_ano = self.filtro_emenda_ano.get() if hasattr(self, "filtro_emenda_ano") else ALL_YEARS
        f_nivel = self.filtro_emenda_nivel.get() if hasattr(self, "filtro_emenda_nivel") else "Todas"
        f_parl = normalize(self.filtro_emenda_parl.get()) if hasattr(self, "filtro_emenda_parl") else ""
        f_alerta = self.filtro_emenda_alerta.get() if hasattr(self, "filtro_emenda_alerta") else "Todos"
        f_termo = normalize(self.filtro_emenda_termo.get()) if hasattr(self, "filtro_emenda_termo") else ""

        filtered = []
        for item in all_emendas:
            if f_ano and f_ano != ALL_YEARS and str(item.get("ano") or "").strip() != str(f_ano).strip():
                continue

            item_nivel = str(item.get("nivel") or "").strip()
            if f_nivel.startswith("Municipal") and "municipal" not in item_nivel.lower():
                continue
            if f_nivel.startswith("Estadual") and "estadual" not in item_nivel.lower():
                continue
            if f_nivel.startswith("Federal") and "federal" not in item_nivel.lower() and "transferegov" not in item_nivel.lower():
                continue

            if f_parl and f_parl not in normalize(item.get("parlamentar", "")) and f_parl not in normalize(item.get("partido", "")):
                continue

            sinal = item.get("sinal") or ""
            if "Apenas c/ Alerta" in f_alerta and not sinal:
                continue
            if f_alerta == "Regulares" and sinal:
                continue

            if f_termo:
                obj_txt = normalize(
                    f"{item.get('objeto', '')} {item.get('identificacao', '')} {item.get('tipo_emenda', '')} "
                    f"{item.get('forma_repasse', '')} {item.get('executor', '')} {item.get('beneficiario', '')} "
                    f"{item.get('situacao', '')} {item.get('parlamentar', '')} {item.get('vinculos', '')}"
                )
                if f_termo not in obj_txt:
                    continue

            filtered.append(item)

        # Ordenação
        sort_col = getattr(self, "emenda_sort_col", "valor")
        sort_desc = getattr(self, "emenda_sort_desc", True)

        def sort_key(x):
            v = x.get(sort_col)
            if sort_col in ("valor", "recebido", "empenhado", "liquidado", "pago"):
                try:
                    return float(v or 0)
                except Exception:
                    return 0.0
            if sort_col == "ano":
                try:
                    return int(str(v or "0")[:4])
                except Exception:
                    return 0
            return str(v or "").lower()

        filtered.sort(key=sort_key, reverse=sort_desc)
        self.displayed_emendas = filtered

        # Atualizar KPIs
        tot_val = sum(float(x.get("valor", 0) or 0) for x in filtered)
        tot_rec = sum(float(x.get("recebido", 0) or 0) for x in filtered)
        pix_count = sum(1 for x in filtered if "pix" in str(x.get("tipo_emenda", "")).lower() or "especial" in str(x.get("tipo_emenda", "")).lower())
        alerta_count = sum(1 for x in filtered if x.get("sinal"))

        if hasattr(self, "kpi_em_total_var"):
            self.kpi_em_total_var.set(f"{len(filtered)} Registros")
            self.kpi_em_valor_var.set(format_amount(tot_val))
            self.kpi_em_recebido_var.set(format_amount(tot_rec))
            self.kpi_em_pix_var.set(f"{pix_count} Pix / Esp.")
            self.kpi_em_alerta_var.set(f"{alerta_count} Alertas")

        if hasattr(self, "emendas_stats_var"):
            self.emendas_stats_var.set(f"{len(filtered)} Emendas Exibidas • Destinado: {format_amount(tot_val)} • Recebido: {format_amount(tot_rec)}")

        # Renderizar na tabela
        if hasattr(self, "tree_emendas"):
            if hasattr(self, "emendas_headers"):
                self.update_tree_headers(self.tree_emendas, self.emendas_headers, sort_col, sort_desc)
            self.tree_emendas.delete(*self.tree_emendas.get_children())
            for idx, item in enumerate(filtered):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_emendas.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("ano", ""),
                        item.get("nivel", ""),
                        item.get("parlamentar", ""),
                        item.get("partido", ""),
                        item.get("tipo_emenda", ""),
                        item.get("identificacao", ""),
                        format_amount(item.get("valor")),
                        format_amount(item.get("recebido")),
                        format_amount(item.get("empenhado")),
                        format_amount(item.get("pago")),
                        item.get("beneficiario", "") or item.get("executor", ""),
                        item.get("situacao", ""),
                        item.get("objeto", ""),
                        item.get("sinal", "—"),
                        item.get("fonte", ""),
                    ),
                )

    # =========================================================================
    # ORDENAÇÃO E FILTRAGEM DE TODAS AS OUTRAS ABAS SECUNDÁRIAS
    # =========================================================================

    def on_sort_diarias(self, col):
        if getattr(self, "diarias_sort_col", None) == col:
            self.diarias_sort_desc = not getattr(self, "diarias_sort_desc", False)
        else:
            self.diarias_sort_col = col
            self.diarias_sort_desc = (col in ("valorpago", "quantidade"))
        self.apply_diarias_filters()

    def on_sort_obras(self, col):
        if getattr(self, "obras_sort_col", None) == col:
            self.obras_sort_desc = not getattr(self, "obras_sort_desc", False)
        else:
            self.obras_sort_col = col
            self.obras_sort_desc = (col in ("valor", "valormedicao"))
        self.apply_obras_filters()

    def on_sort_convenios(self, col):
        if getattr(self, "convenios_sort_col", None) == col:
            self.convenios_sort_desc = not getattr(self, "convenios_sort_desc", False)
        else:
            self.convenios_sort_col = col
            self.convenios_sort_desc = (col in ("valor", "dtassinatura"))
        self.apply_convenios_filters()

    def on_sort_veiculos(self, col):
        if getattr(self, "veiculos_sort_col", None) == col:
            self.veiculos_sort_desc = not getattr(self, "veiculos_sort_desc", False)
        else:
            self.veiculos_sort_col = col
            self.veiculos_sort_desc = False
        self.apply_veiculos_filters()

    def build_servidores_tab(self):
        """Aba de Consulta da Folha de Pagamentos e Remuneração dos Servidores de Pirapora."""
        parent = self.tab_servidores

        th = self.theme
        header = tk.Frame(parent, bg=th["banner_bg"], padx=12, pady=6)
        header.pack(fill="x")
        serv_title = tk.Label(
            header,
            text=f"👥 FOLHA DE PAGAMENTO E REMUNERAÇÃO DE SERVIDORES PÚBLICOS — {CITY_NAME.upper()}/{CITY_UF}",
            bg=th["banner_bg"],
            fg=th["banner_fg"],
            font=("Segoe UI", 10, "bold"),
        )
        serv_title.pack(side="left")
        self.servant_stats_var = tk.StringVar(value="")
        serv_stats = tk.Label(
            header,
            textvariable=self.servant_stats_var,
            bg=th["banner_bg"],
            fg=th["banner_sub_fg"],
            font=("Segoe UI", 9, "bold"),
        )
        serv_stats.pack(side="right")
        self.theme_tab_banners.append((header, serv_title, serv_stats))

        # Barra de Pesquisa de Servidores com ENTER
        search_bar = tk.Frame(parent, bg=th["filter_bar_bg"], padx=10, pady=6)
        search_bar.pack(fill="x", padx=10, pady=(6, 4))

        lbl_s_nome = tk.Label(search_bar, text="Nome do Servidor:", font=("Segoe UI", 9, "bold"))
        lbl_s_nome.pack(side="left", padx=(0, 4))
        self.filtro_servidor_nome = tk.Entry(search_bar, width=22, font=("Segoe UI", 9))
        self.filtro_servidor_nome.pack(side="left", padx=(0, 8))
        self.filtro_servidor_nome.bind("<Return>", lambda e: self.apply_servant_filters())
        self.filtro_servidor_nome.bind("<KP_Enter>", lambda e: self.apply_servant_filters())
        self.filtro_servidor_nome.bind("<KeyRelease>", lambda e: self.apply_servant_filters())

        lbl_s_cargo = tk.Label(search_bar, text="Cargo/Função:", font=("Segoe UI", 9))
        lbl_s_cargo.pack(side="left", padx=(4, 4))
        self.filtro_servidor_cargo = tk.Entry(search_bar, width=18, font=("Segoe UI", 9))
        self.filtro_servidor_cargo.pack(side="left", padx=(0, 8))
        self.filtro_servidor_cargo.bind("<Return>", lambda e: self.apply_servant_filters())
        self.filtro_servidor_cargo.bind("<KP_Enter>", lambda e: self.apply_servant_filters())
        self.filtro_servidor_cargo.bind("<KeyRelease>", lambda e: self.apply_servant_filters())

        lbl_s_lota = tk.Label(search_bar, text="Lotação / Secretaria:", font=("Segoe UI", 9))
        lbl_s_lota.pack(side="left", padx=(4, 4))
        self.filtro_servidor_lota = tk.Entry(search_bar, width=20, font=("Segoe UI", 9))
        self.filtro_servidor_lota.pack(side="left", padx=(0, 8))
        self.filtro_servidor_lota.bind("<Return>", lambda e: self.apply_servant_filters())
        self.filtro_servidor_lota.bind("<KP_Enter>", lambda e: self.apply_servant_filters())
        self.filtro_servidor_lota.bind("<KeyRelease>", lambda e: self.apply_servant_filters())

        btn_s_filtrar = tk.Button(
            search_bar,
            text="Buscar Servidor [Enter]",
            command=self.apply_servant_filters,
            font=("Segoe UI", 8, "bold"),
            padx=10,
            pady=3,
            cursor="hand2",
        )
        btn_s_filtrar.pack(side="left", padx=4)

        btn_s_limpar = tk.Button(
            search_bar,
            text="Limpar",
            command=self.clear_servant_filters,
            font=("Segoe UI", 8),
            padx=8,
            pady=2,
            cursor="hand2",
        )
        btn_s_limpar.pack(side="left", padx=4)

        self._register_filter_bar(
            search_bar,
            labels=(lbl_s_nome, lbl_s_cargo, lbl_s_lota),
            entries=(self.filtro_servidor_nome, self.filtro_servidor_cargo, self.filtro_servidor_lota),
            primary_btns=(btn_s_filtrar,),
            secondary_btns=(btn_s_limpar,),
        )

        self.tree_servidores, self.servant_headers = self.create_treeview(
            parent,
            [
                ("matricula", "Matrícula", 90),
                ("nome", "Nome do Servidor", 270),
                ("cargo", "Cargo / Função Pública", 240),
                ("lotacao", "Lotação / Secretaria Municipal", 280),
                ("recisao", "Situação", 100),
                ("tipocontrato", "Vínculo / Contrato", 200),
                ("salario_base", "Salário Base (R$)", 130),
                ("admissao", "Admissão", 110),
            ],
            sort_callback=self.on_sort_servants,
        )
        self.tree_servidores.bind("<Double-1>", self.open_servant_details)

    def build_publicidade_tab(self):
        """Aba de Rastreamento do Dinheiro Público até Agências, Mídia e Influencers."""
        parent = self.tab_publicidade

        th = self.theme
        header = tk.Frame(parent, bg=th["banner_bg"], padx=12, pady=6)
        header.pack(fill="x")
        ad_title = tk.Label(
            header,
            text="🕵️‍♂️ RASTRO DO DINHEIRO PÚBLICO: PUBLICIDADE, MARKETING, MÍDIA E INFLUENCERS",
            bg=th["banner_bg"],
            fg=th["banner_fg"],
            font=("Segoe UI", 10, "bold"),
        )
        ad_title.pack(side="left")
        self.ad_stats_var = tk.StringVar(value="")
        ad_stats = tk.Label(
            header,
            textvariable=self.ad_stats_var,
            bg=th["banner_bg"],
            fg=th["banner_sub_fg"],
            font=("Segoe UI", 9, "bold"),
        )
        ad_stats.pack(side="right")
        self.theme_tab_banners.append((header, ad_title, ad_stats))

        # Barra de Pesquisa de Publicidade com ENTER
        search_bar = tk.Frame(parent, bg=th["filter_bar_bg"], padx=10, pady=6)
        search_bar.pack(fill="x", padx=10, pady=(6, 4))

        lbl_ad_dest = tk.Label(search_bar, text="Destinação / Influenciador / Veículo:", font=("Segoe UI", 9, "bold"))
        lbl_ad_dest.pack(side="left", padx=(0, 4))
        self.filtro_ad_dest = tk.Entry(search_bar, width=28, font=("Segoe UI", 9))
        self.filtro_ad_dest.pack(side="left", padx=(0, 8))
        self.filtro_ad_dest.bind("<Return>", lambda e: self.apply_advertising_filters())
        self.filtro_ad_dest.bind("<KP_Enter>", lambda e: self.apply_advertising_filters())
        self.filtro_ad_dest.bind("<KeyRelease>", lambda e: self.apply_advertising_filters())

        lbl_ad_credor = tk.Label(search_bar, text="Agência / Credor:", font=("Segoe UI", 9))
        lbl_ad_credor.pack(side="left", padx=(4, 4))
        self.filtro_ad_credor = tk.Entry(search_bar, width=22, font=("Segoe UI", 9))
        self.filtro_ad_credor.pack(side="left", padx=(0, 8))
        self.filtro_ad_credor.bind("<Return>", lambda e: self.apply_advertising_filters())
        self.filtro_ad_credor.bind("<KP_Enter>", lambda e: self.apply_advertising_filters())
        self.filtro_ad_credor.bind("<KeyRelease>", lambda e: self.apply_advertising_filters())

        btn_ad_filtrar = tk.Button(
            search_bar,
            text="Rastrear [Enter]",
            command=self.apply_advertising_filters,
            font=("Segoe UI", 8, "bold"),
            padx=10,
            pady=3,
            cursor="hand2",
        )
        btn_ad_filtrar.pack(side="left", padx=4)

        btn_ad_limpar = tk.Button(
            search_bar,
            text="Limpar",
            command=self.clear_ad_filters,
            font=("Segoe UI", 8),
            padx=8,
            pady=2,
            cursor="hand2",
        )
        btn_ad_limpar.pack(side="left", padx=4)

        self._register_filter_bar(
            search_bar,
            labels=(lbl_ad_dest, lbl_ad_credor),
            entries=(self.filtro_ad_dest, self.filtro_ad_credor),
            primary_btns=(btn_ad_filtrar,),
            secondary_btns=(btn_ad_limpar,),
        )

        tk.Button(
            search_bar,
            text="Abrir Comprovante Oficial no Portal",
            command=self.open_selected_ad_url,
            bg="#16A34A",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            padx=10,
            pady=2,
            cursor="hand2",
        ).pack(side="right", padx=4)

        self.tree_publicidade, self.ad_headers = self.create_treeview(
            parent,
            [
                ("data_emiss", "Data", 95),
                ("empenho", "Nº Empenho", 100),
                ("nota_fiscal", "Nota Fiscal", 100),
                ("destinacao", "Destinação Final (Influencer / Portal / Rádio)", 290),
                ("tipo_midia", "Canal / Tipo de Mídia", 170),
                ("valor_pago", "Valor Pago (R$)", 130),
                ("credor", "Agência / Fornecedor Contratado", 260),
                ("historico", "Histórico / Objeto da Veiculação", 380),
            ],
            sort_callback=self.on_sort_advertising,
        )
        self.tree_publicidade.bind("<Double-1>", self.open_advertising_details)

    def build_diarias_tab(self):
        """Aba de Consulta das Diárias e Viagens Oficiais de Pirapora."""
        parent = self.tab_diarias

        th = self.theme
        header = tk.Frame(parent, bg=th["banner_bg"], padx=12, pady=6)
        header.pack(fill="x")
        diar_title = tk.Label(
            header,
            text=f"✈️ DIÁRIAS, PASSAGENS E VIAGENS OFICIAIS — {CITY_NAME.upper()}/{CITY_UF}",
            bg=th["banner_bg"],
            fg=th["banner_fg"],
            font=("Segoe UI", 10, "bold"),
        )
        diar_title.pack(side="left")
        self.diarias_stats_var = tk.StringVar(value="")
        diar_stats = tk.Label(
            header,
            textvariable=self.diarias_stats_var,
            bg=th["banner_bg"],
            fg=th["banner_sub_fg"],
            font=("Segoe UI", 9, "bold"),
        )
        diar_stats.pack(side="right")
        self.theme_tab_banners.append((header, diar_title, diar_stats))

        # Barra de Pesquisa de Diárias com ENTER
        search_bar = tk.Frame(parent, bg=th["filter_bar_bg"], padx=10, pady=6)
        search_bar.pack(fill="x", padx=10, pady=(6, 4))

        lbl_d_ben = tk.Label(search_bar, text="Beneficiário / Servidor:", font=("Segoe UI", 9, "bold"))
        lbl_d_ben.pack(side="left", padx=(0, 4))
        self.filtro_diaria_ben = tk.Entry(search_bar, width=25, font=("Segoe UI", 9))
        self.filtro_diaria_ben.pack(side="left", padx=(0, 8))
        self.filtro_diaria_ben.bind("<Return>", lambda e: self.apply_diarias_filters())
        self.filtro_diaria_ben.bind("<KP_Enter>", lambda e: self.apply_diarias_filters())
        self.filtro_diaria_ben.bind("<KeyRelease>", lambda e: self.apply_diarias_filters())

        lbl_d_dest = tk.Label(search_bar, text="Destino:", font=("Segoe UI", 9))
        lbl_d_dest.pack(side="left", padx=(4, 4))
        self.filtro_diaria_dest = tk.Entry(search_bar, width=18, font=("Segoe UI", 9))
        self.filtro_diaria_dest.pack(side="left", padx=(0, 8))
        self.filtro_diaria_dest.bind("<Return>", lambda e: self.apply_diarias_filters())
        self.filtro_diaria_dest.bind("<KP_Enter>", lambda e: self.apply_diarias_filters())
        self.filtro_diaria_dest.bind("<KeyRelease>", lambda e: self.apply_diarias_filters())

        btn_d_filtrar = tk.Button(
            search_bar,
            text="Filtrar Diárias [Enter]",
            command=self.apply_diarias_filters,
            font=("Segoe UI", 8, "bold"),
            padx=10,
            pady=3,
            cursor="hand2",
        )
        btn_d_filtrar.pack(side="left", padx=4)

        btn_d_limpar = tk.Button(
            search_bar,
            text="Limpar",
            command=self.clear_diarias_filters,
            font=("Segoe UI", 8),
            padx=8,
            pady=2,
            cursor="hand2",
        )
        btn_d_limpar.pack(side="left", padx=4)

        self._register_filter_bar(
            search_bar,
            labels=(lbl_d_ben, lbl_d_dest),
            entries=(self.filtro_diaria_ben, self.filtro_diaria_dest),
            primary_btns=(btn_d_filtrar,),
            secondary_btns=(btn_d_limpar,),
        )

        self.tree_diarias, self.diarias_headers = self.create_treeview(
            parent,
            [
                ("periodo", "Período da Viagem", 180),
                ("beneficiario", "Beneficiário (Servidor / Autoridade)", 260),
                ("cargofuncao", "Cargo / Função", 200),
                ("destino", "Destino", 160),
                ("quantidade", "Diárias", 80),
                ("valorpago", "Valor Pago (R$)", 120),
                ("objetivo", "Objetivo Oficial / Motivação da Viagem", 400),
            ],
            sort_callback=self.on_sort_diarias,
        )
        self.tree_diarias.bind("<Double-1>", self.open_diaria_details)

    def build_obras_convenios_tab(self):
        """Aba de Consulta de Convênios (APAC, OSCs e Repasses) e Obras Públicas de Pirapora."""
        parent = self.tab_obras_convenios

        th = self.theme
        header = tk.Frame(parent, bg=th["banner_bg"], padx=12, pady=6)
        header.pack(fill="x")
        obras_title = tk.Label(
            header,
            text=f"🤝 CONVÊNIOS, ENTIDADES FILANTRÓPICAS E OBRAS PÚBLICAS — {CITY_NAME.upper()}/{CITY_UF}",
            bg=th["banner_bg"],
            fg=th["banner_fg"],
            font=("Segoe UI", 10, "bold"),
        )
        obras_title.pack(side="left")
        self.obras_stats_var = tk.StringVar(value="")
        obras_stats = tk.Label(
            header,
            textvariable=self.obras_stats_var,
            bg=th["banner_bg"],
            fg=th["banner_sub_fg"],
            font=("Segoe UI", 9, "bold"),
        )
        obras_stats.pack(side="right")
        self.theme_tab_banners.append((header, obras_title, obras_stats))

        self.nb_obras_conv = FluidRoundedNotebook(parent, style="Sub.TNotebook", theme=th, app_ref=self)
        self.nb_obras_conv.pack(fill="both", expand=True, padx=4, pady=(4, 4))

        self.tab_convenios = ttk.Frame(self.nb_obras_conv)
        self.tab_obras = ttk.Frame(self.nb_obras_conv)
        self.nb_obras_conv.add(self.tab_convenios, text="  Convênios & Entidades (APAC/OSCs)  ")
        self.nb_obras_conv.add(self.tab_obras, text="  Obras Públicas  ")

        # --- Sub-aba 1: Convênios & Entidades Filantrópicas ---
        conv_bar = tk.Frame(self.tab_convenios, bg=th["filter_bar_bg"], padx=10, pady=6)
        conv_bar.pack(fill="x", padx=10, pady=(6, 4))

        lbl_c_tipo = tk.Label(conv_bar, text="Tipo:", font=("Segoe UI", 9, "bold"))
        lbl_c_tipo.pack(side="left", padx=(0, 4))
        self.filtro_conv_tipo = ttk.Combobox(
            conv_bar,
            values=["Todos", "Concedidos a Entidades (APAC/OSCs)", "Recebidos pela Prefeitura"],
            state="readonly",
            width=32,
            font=("Segoe UI", 9),
        )
        self.filtro_conv_tipo.set("Todos")
        self.filtro_conv_tipo.pack(side="left", padx=(0, 10))
        self.filtro_conv_tipo.bind("<<ComboboxSelected>>", lambda _e: self.apply_convenios_filters())

        lbl_c_termo = tk.Label(conv_bar, text="Entidade / Nº / Objeto:", font=("Segoe UI", 9, "bold"))
        lbl_c_termo.pack(side="left", padx=(0, 4))
        self.filtro_conv_termo = tk.Entry(conv_bar, width=28, font=("Segoe UI", 9))
        self.filtro_conv_termo.pack(side="left", padx=(0, 8))
        self.filtro_conv_termo.bind("<Return>", lambda _e: self.apply_convenios_filters())
        self.filtro_conv_termo.bind("<KP_Enter>", lambda _e: self.apply_convenios_filters())
        self.filtro_conv_termo.bind("<KeyRelease>", lambda _e: self.apply_convenios_filters())

        btn_c_filtrar = tk.Button(
            conv_bar,
            text="Filtrar [Enter]",
            command=self.apply_convenios_filters,
            font=("Segoe UI", 8, "bold"),
            padx=10,
            pady=3,
            cursor="hand2",
        )
        btn_c_filtrar.pack(side="left", padx=4)

        btn_c_limpar = tk.Button(
            conv_bar,
            text="Limpar",
            command=self.clear_convenios_filters,
            font=("Segoe UI", 8),
            padx=8,
            pady=2,
            cursor="hand2",
        )
        btn_c_limpar.pack(side="left", padx=4)

        self.convenios_stats_var = tk.StringVar(value="")
        lbl_c_stats = tk.Label(
            conv_bar,
            textvariable=self.convenios_stats_var,
            font=("Segoe UI", 8, "bold"),
        )
        lbl_c_stats.pack(side="right", padx=6)

        self._register_filter_bar(
            conv_bar,
            labels=(lbl_c_tipo, lbl_c_termo, lbl_c_stats),
            entries=(self.filtro_conv_termo,),
            primary_btns=(btn_c_filtrar,),
            secondary_btns=(btn_c_limpar,),
        )

        self.tree_convenios, self.convenios_headers = self.create_treeview(
            self.tab_convenios,
            [
                ("tipo", "Tipo", 95),
                ("numeroconvenio", "Nº Termo/Conv.", 110),
                ("beneficiario", "Entidade / Concedente", 265),
                ("tipoinstrumento", "Instrumento", 155),
                ("valor", "Valor (R$)", 120),
                ("dtassinatura", "Assinatura", 95),
                ("status", "Situação", 145),
                ("objeto", "Objeto / Finalidade", 330),
            ],
            sort_callback=self.on_sort_convenios,
        )
        self.tree_convenios.bind("<Double-1>", self.open_convenio_details)

        # --- Sub-aba 2: Obras Públicas ---
        search_bar = tk.Frame(self.tab_obras, bg=th["filter_bar_bg"], padx=10, pady=6)
        search_bar.pack(fill="x", padx=10, pady=(6, 4))

        lbl_o_termo = tk.Label(search_bar, text="Termo / Objeto / Contratado:", font=("Segoe UI", 9, "bold"))
        lbl_o_termo.pack(side="left", padx=(0, 4))
        self.filtro_obra_termo = tk.Entry(search_bar, width=32, font=("Segoe UI", 9))
        self.filtro_obra_termo.pack(side="left", padx=(0, 8))
        self.filtro_obra_termo.bind("<Return>", lambda e: self.apply_obras_filters())
        self.filtro_obra_termo.bind("<KP_Enter>", lambda e: self.apply_obras_filters())
        self.filtro_obra_termo.bind("<KeyRelease>", lambda e: self.apply_obras_filters())

        btn_o_filtrar = tk.Button(
            search_bar,
            text="Filtrar [Enter]",
            command=self.apply_obras_filters,
            font=("Segoe UI", 8, "bold"),
            padx=10,
            pady=3,
            cursor="hand2",
        )
        btn_o_filtrar.pack(side="left", padx=4)

        btn_o_limpar = tk.Button(
            search_bar,
            text="Limpar",
            command=self.clear_obras_filters,
            font=("Segoe UI", 8),
            padx=8,
            pady=2,
            cursor="hand2",
        )
        btn_o_limpar.pack(side="left", padx=4)

        self._register_filter_bar(
            search_bar,
            labels=(lbl_o_termo,),
            entries=(self.filtro_obra_termo,),
            primary_btns=(btn_o_filtrar,),
            secondary_btns=(btn_o_limpar,),
        )

        self.tree_obras, self.obras_headers = self.create_treeview(
            self.tab_obras,
            [
                ("numeroobra", "Nº Obra", 80),
                ("processo", "Processo Licitatório", 150),
                ("contratado", "Empresa Contratada", 250),
                ("valor", "Valor Total (R$)", 140),
                ("valormedicao", "Medição Realizada", 140),
                ("percentual", "Execução (%)", 100),
                ("situacao", "Situação Atual", 130),
                ("objeto", "Descrição da Obra Pública", 380),
            ],
            sort_callback=self.on_sort_obras,
        )
        self.tree_obras.bind("<Double-1>", self.open_obra_details)

    def build_veiculos_tab(self):
        """Aba de Consulta da Frota Oficial de Veículos da Prefeitura de Pirapora."""
        parent = self.tab_veiculos

        th = self.theme
        header = tk.Frame(parent, bg=th["banner_bg"], padx=12, pady=6)
        header.pack(fill="x")
        veic_title = tk.Label(
            header,
            text=f"🚗 FROTA OFICIAL DE VEÍCULOS E MÁQUINAS — {CITY_NAME.upper()}/{CITY_UF}",
            bg=th["banner_bg"],
            fg=th["banner_fg"],
            font=("Segoe UI", 10, "bold"),
        )
        veic_title.pack(side="left")
        self.veiculos_stats_var = tk.StringVar(value="")
        veic_stats = tk.Label(
            header,
            textvariable=self.veiculos_stats_var,
            bg=th["banner_bg"],
            fg=th["banner_sub_fg"],
            font=("Segoe UI", 9, "bold"),
        )
        veic_stats.pack(side="right")
        self.theme_tab_banners.append((header, veic_title, veic_stats))

        search_bar = tk.Frame(parent, bg=th["filter_bar_bg"], padx=10, pady=6)
        search_bar.pack(fill="x", padx=10, pady=(6, 4))

        lbl_v_termo = tk.Label(search_bar, text="Placa / Modelo / Secretaria:", font=("Segoe UI", 9, "bold"))
        lbl_v_termo.pack(side="left", padx=(0, 4))
        self.filtro_veiculo_termo = tk.Entry(search_bar, width=32, font=("Segoe UI", 9))
        self.filtro_veiculo_termo.pack(side="left", padx=(0, 8))
        self.filtro_veiculo_termo.bind("<Return>", lambda e: self.apply_veiculos_filters())
        self.filtro_veiculo_termo.bind("<KP_Enter>", lambda e: self.apply_veiculos_filters())
        self.filtro_veiculo_termo.bind("<KeyRelease>", lambda e: self.apply_veiculos_filters())

        btn_v_filtrar = tk.Button(
            search_bar,
            text="Filtrar Veículos [Enter]",
            command=self.apply_veiculos_filters,
            font=("Segoe UI", 8, "bold"),
            padx=10,
            pady=3,
            cursor="hand2",
        )
        btn_v_filtrar.pack(side="left", padx=4)

        btn_v_limpar = tk.Button(
            search_bar,
            text="Limpar",
            command=self.clear_veiculos_filters,
            font=("Segoe UI", 8),
            padx=8,
            pady=2,
            cursor="hand2",
        )
        btn_v_limpar.pack(side="left", padx=4)

        self._register_filter_bar(
            search_bar,
            labels=(lbl_v_termo,),
            entries=(self.filtro_veiculo_termo,),
            primary_btns=(btn_v_filtrar,),
            secondary_btns=(btn_v_limpar,),
        )

        self.tree_veiculos, self.veiculos_headers = self.create_treeview(
            parent,
            [
                ("codigo", "Código", 75),
                ("placa", "Placa", 100),
                ("descricao", "Tipo de Veículo", 180),
                ("marca", "Marca", 130),
                ("modelo", "Modelo", 160),
                ("central", "Secretaria / Central de Destinação", 300),
            ],
            sort_callback=self.on_sort_veiculos,
        )
        self.tree_veiculos.bind("<Double-1>", self.open_veiculo_details)

    # =========================================================================
    # FILTRAGEM E ORDENAÇÃO DAS NOVAS ABAS
    # =========================================================================

    def clear_servant_filters(self):
        self.filtro_servidor_nome.delete(0, tk.END)
        self.filtro_servidor_cargo.delete(0, tk.END)
        self.filtro_servidor_lota.delete(0, tk.END)
        self.apply_servant_filters()

    def clear_ad_filters(self):
        self.filtro_ad_dest.delete(0, tk.END)
        self.filtro_ad_credor.delete(0, tk.END)
        self.apply_advertising_filters()

    def clear_diarias_filters(self):
        self.filtro_diaria_ben.delete(0, tk.END)
        self.filtro_diaria_dest.delete(0, tk.END)
        self.apply_diarias_filters()

    def clear_obras_filters(self):
        self.filtro_obra_termo.delete(0, tk.END)
        self.apply_obras_filters()

    def clear_convenios_filters(self):
        if hasattr(self, "filtro_conv_tipo"):
            self.filtro_conv_tipo.set("Todos")
        if hasattr(self, "filtro_conv_termo"):
            self.filtro_conv_termo.delete(0, tk.END)
        self.apply_convenios_filters()

    def clear_veiculos_filters(self):
        self.filtro_veiculo_termo.delete(0, tk.END)
        self.apply_veiculos_filters()

    def on_sort_servants(self, col):
        if self.servant_sort_col == col:
            self.servant_sort_desc = not self.servant_sort_desc
        else:
            self.servant_sort_col = col
            self.servant_sort_desc = False
        self.apply_servant_filters()

    def on_sort_advertising(self, col):
        if self.ad_sort_col == col:
            self.ad_sort_desc = not self.ad_sort_desc
        else:
            self.ad_sort_col = col
            self.ad_sort_desc = False
        self.apply_advertising_filters()

    def apply_servant_filters(self):
        f_nome = normalize(self.filtro_servidor_nome.get()) if hasattr(self, "filtro_servidor_nome") else ""
        f_cargo = normalize(self.filtro_servidor_cargo.get()) if hasattr(self, "filtro_servidor_cargo") else ""
        f_lota = normalize(self.filtro_servidor_lota.get()) if hasattr(self, "filtro_servidor_lota") else ""

        filtered = []
        for s in getattr(self, "servants", []):
            if f_nome and f_nome not in normalize(s.get("nome", "")):
                continue
            if f_cargo and f_cargo not in normalize(s.get("cargo", "")):
                continue
            if f_lota and f_lota not in normalize(s.get("lotacao", "")):
                continue
            filtered.append(s)

        if self.servant_sort_col:
            def sort_key(item):
                v = item.get(self.servant_sort_col)
                if self.servant_sort_col == "salario_base":
                    try:
                        return float(v or 0)
                    except Exception:
                        return 0.0
                return str(v or "").lower()
            filtered.sort(key=sort_key, reverse=self.servant_sort_desc)

        self.displayed_servants = filtered
        total_salarios = sum(float(s.get("salario_base", 0) or 0) for s in filtered)
        if hasattr(self, "servant_stats_var"):
            self.servant_stats_var.set(f"{len(filtered)} Servidores • Total Salários Base: {format_amount(total_salarios)}")

        if hasattr(self, "tree_servidores"):
            self.tree_servidores.delete(*self.tree_servidores.get_children())
            for idx, item in enumerate(filtered):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_servidores.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("matricula", ""),
                        item.get("nome", ""),
                        item.get("cargo", ""),
                        item.get("lotacao", ""),
                        item.get("recisao", ""),
                        item.get("tipocontrato", ""),
                        format_amount(item.get("salario_base")),
                        item.get("admissao", ""),
                    ),
                )

    def apply_advertising_filters(self):
        f_dest = normalize(self.filtro_ad_dest.get()) if hasattr(self, "filtro_ad_dest") else ""
        f_cred = normalize(self.filtro_ad_credor.get()) if hasattr(self, "filtro_ad_credor") else ""

        filtered = []
        for a in getattr(self, "advertising_expenses", []):
            if f_dest and f_dest not in normalize(a.get("destinacao", "")) and f_dest not in normalize(a.get("historico", "")):
                continue
            if f_cred and f_cred not in normalize(a.get("credor", "")):
                continue
            filtered.append(a)

        if self.ad_sort_col:
            def sort_key(item):
                v = item.get(self.ad_sort_col)
                if self.ad_sort_col in ("valor_pago", "valor_empenhado", "valor_liquidado"):
                    try:
                        return float(v or 0)
                    except Exception:
                        return 0.0
                return str(v or "").lower()
            filtered.sort(key=sort_key, reverse=self.ad_sort_desc)

        self.displayed_advertising = filtered
        total_pago = sum(float(a.get("valor_pago", 0) or 0) for a in filtered)
        total_emp = sum(float(a.get("valor_empenhado", 0) or 0) for a in filtered)
        if hasattr(self, "ad_stats_var"):
            self.ad_stats_var.set(f"{len(filtered)} Veiculações Rastreadas • Total Pago: {format_amount(total_pago)}")

        if hasattr(self, "tree_publicidade"):
            self.tree_publicidade.delete(*self.tree_publicidade.get_children())
            for idx, item in enumerate(filtered):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_publicidade.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("data_emiss", ""),
                        item.get("empenho", ""),
                        item.get("nota_fiscal", ""),
                        item.get("destinacao", ""),
                        item.get("tipo_midia", ""),
                        format_amount(item.get("valor_pago")),
                        item.get("credor", ""),
                        item.get("historico", ""),
                    ),
                )

    def apply_diarias_filters(self):
        f_ben = normalize(self.filtro_diaria_ben.get()) if hasattr(self, "filtro_diaria_ben") else ""
        f_dest = normalize(self.filtro_diaria_dest.get()) if hasattr(self, "filtro_diaria_dest") else ""

        filtered = []
        for d in getattr(self, "diarias", []):
            if f_ben and f_ben not in normalize(d.get("beneficiario", "")):
                continue
            if f_dest and f_dest not in normalize(d.get("destino", "")):
                continue
            filtered.append(d)

        sort_col = getattr(self, "diarias_sort_col", "periodo")
        sort_desc = getattr(self, "diarias_sort_desc", True)

        def sort_key(item):
            v = item.get(sort_col)
            if sort_col in ("valorpago", "quantidade"):
                try:
                    return float(v or 0)
                except Exception:
                    return 0.0
            return str(v or "").lower()

        filtered.sort(key=sort_key, reverse=sort_desc)
        self.displayed_diarias = filtered

        total_diarias = sum(float(d.get("valorpago", 0) or 0) for d in filtered)
        if hasattr(self, "diarias_stats_var"):
            self.diarias_stats_var.set(f"{len(filtered)} Diárias Localizadas • Total Pago: {format_amount(total_diarias)}")

        if hasattr(self, "tree_diarias"):
            if hasattr(self, "diarias_headers"):
                self.update_tree_headers(self.tree_diarias, self.diarias_headers, sort_col, sort_desc)
            self.tree_diarias.delete(*self.tree_diarias.get_children())
            for idx, item in enumerate(filtered):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_diarias.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("periodo", ""),
                        item.get("beneficiario", ""),
                        item.get("cargofuncao", ""),
                        item.get("destino", ""),
                        item.get("quantidade", 1),
                        format_amount(item.get("valorpago")),
                        item.get("objetivo", ""),
                    ),
                )

    def apply_obras_filters(self):
        f_term = normalize(self.filtro_obra_termo.get()) if hasattr(self, "filtro_obra_termo") else ""
        filtered = []
        for o in getattr(self, "obras", []):
            if f_term and f_term not in normalize(o.get("objeto", "")) and f_term not in normalize(o.get("contratado", "")):
                continue
            filtered.append(o)

        sort_col = getattr(self, "obras_sort_col", "numeroobra")
        sort_desc = getattr(self, "obras_sort_desc", True)

        def sort_key(item):
            v = item.get(sort_col)
            if sort_col in ("valor", "valormedicao"):
                try:
                    return float(v or 0)
                except Exception:
                    return 0.0
            return str(v or "").lower()

        filtered.sort(key=sort_key, reverse=sort_desc)
        self.displayed_obras = filtered

        tot_val = sum(float(o.get("valor", 0) or 0) for o in filtered)
        if hasattr(self, "obras_stats_var"):
            conv_list = getattr(self, "displayed_convenios", getattr(self, "convenios", []))
            self.obras_stats_var.set(f"{len(conv_list)} Convênios • {len(filtered)} Obras ({format_amount(tot_val)})")
        if hasattr(self, "nb_obras_conv") and hasattr(self, "tab_obras"):
            try:
                self.nb_obras_conv.tab(self.tab_obras, text=f"  Obras Públicas ({len(filtered)})  ")
            except Exception:
                pass

        if hasattr(self, "tree_obras"):
            if hasattr(self, "obras_headers"):
                self.update_tree_headers(self.tree_obras, self.obras_headers, sort_col, sort_desc)
            self.tree_obras.delete(*self.tree_obras.get_children())
            for idx, item in enumerate(filtered):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_obras.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("numeroobra", ""),
                        item.get("processo", ""),
                        item.get("contratado", ""),
                        format_amount(item.get("valor")),
                        format_amount(item.get("valormedicao")),
                        item.get("percentual", ""),
                        item.get("situacao", ""),
                        item.get("objeto", ""),
                    ),
                )

    def apply_convenios_filters(self):
        tipo_sel = self.filtro_conv_tipo.get() if hasattr(self, "filtro_conv_tipo") else "Todos"
        f_term = normalize(self.filtro_conv_termo.get()) if hasattr(self, "filtro_conv_termo") else ""

        filtered = []
        for c in getattr(self, "convenios", []):
            tipo = clean_text(c.get("tipo", ""))
            if tipo_sel.startswith("Concedidos") and tipo != "Concedido":
                continue
            if tipo_sel.startswith("Recebidos") and tipo != "Recebido":
                continue

            beneficiario = clean_text(c.get("beneficiario") or c.get("instit") or "")
            if f_term:
                haystack = " ".join([
                    beneficiario,
                    clean_text(c.get("numeroconvenio", "")),
                    clean_text(c.get("objeto", "")),
                    clean_text(c.get("tipoinstrumento", "")),
                    clean_text(c.get("status", "")),
                    clean_text(c.get("secretaria_gestora", "")),
                    clean_text(c.get("emendas_resumo", "")),
                ])
                if f_term not in normalize(haystack):
                    continue
            filtered.append(c)

        sort_col = getattr(self, "convenios_sort_col", "valor")
        sort_desc = getattr(self, "convenios_sort_desc", True)

        def _date_sort_key(dtext):
            m = re.match(r"(\d{2})/(\d{2})/(\d{4})", clean_text(dtext))
            if m:
                return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
            return str(dtext or "")

        def sort_key(item):
            if sort_col == "valor":
                try:
                    return float(item.get("valor") or 0.0)
                except Exception:
                    return 0.0
            if sort_col == "dtassinatura":
                return _date_sort_key(item.get("dtassinatura", ""))
            if sort_col == "beneficiario":
                return normalize(item.get("beneficiario") or item.get("instit") or "")
            return normalize(item.get(sort_col, ""))

        filtered.sort(key=sort_key, reverse=sort_desc)
        self.displayed_convenios = filtered

        n_conc = sum(1 for x in filtered if x.get("tipo") == "Concedido")
        n_rec = sum(1 for x in filtered if x.get("tipo") == "Recebido")
        tot_val = sum(float(x.get("valor") or 0.0) for x in filtered)

        if hasattr(self, "convenios_stats_var"):
            self.convenios_stats_var.set(
                f"{len(filtered)} convênios ({n_conc} concedidos a entidades | {n_rec} recebidos) • {format_amount(tot_val)}"
            )
        if hasattr(self, "obras_stats_var"):
            tot_obras = sum(float(o.get("valor") or 0.0) for o in getattr(self, "displayed_obras", getattr(self, "obras", [])))
            n_obras = len(getattr(self, "displayed_obras", getattr(self, "obras", [])))
            self.obras_stats_var.set(f"{len(filtered)} Convênios • {n_obras} Obras ({format_amount(tot_obras)})")
        if hasattr(self, "nb_obras_conv") and hasattr(self, "tab_convenios"):
            try:
                self.nb_obras_conv.tab(self.tab_convenios, text=f"  Convênios & Entidades ({len(filtered)})  ")
            except Exception:
                pass

        if hasattr(self, "tree_convenios"):
            if hasattr(self, "convenios_headers"):
                self.update_tree_headers(self.tree_convenios, self.convenios_headers, sort_col, sort_desc)
            self.tree_convenios.delete(*self.tree_convenios.get_children())
            for idx, item in enumerate(filtered):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                ben = clean_text(item.get("beneficiario") or item.get("instit") or "") or "Não informado"
                tipo_lbl = "Concedido (OSC)" if item.get("tipo") == "Concedido" else clean_text(item.get("tipo", ""))
                inst = clean_text(item.get("tipoinstrumento", "")) or ("Convênio Recebido" if item.get("tipo") == "Recebido" else "Termo/Convênio")
                status = clean_text(item.get("status", "")) or "—"
                self.tree_convenios.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        tipo_lbl,
                        item.get("numeroconvenio", ""),
                        ben,
                        inst,
                        format_amount(item.get("valor")),
                        item.get("dtassinatura", ""),
                        status,
                        clean_text(item.get("objeto", "")),
                    ),
                )

    def apply_veiculos_filters(self):
        f_term = normalize(self.filtro_veiculo_termo.get()) if hasattr(self, "filtro_veiculo_termo") else ""
        filtered = []
        for v in getattr(self, "veiculos", []):
            if f_term and f_term not in normalize(v.get("placa", "")) and f_term not in normalize(v.get("modelo", "")) and f_term not in normalize(v.get("central", "")):
                continue
            filtered.append(v)

        sort_col = getattr(self, "veiculos_sort_col", "codigo")
        sort_desc = getattr(self, "veiculos_sort_desc", False)

        def sort_key(item):
            v = item.get(sort_col)
            return str(v or "").lower()

        filtered.sort(key=sort_key, reverse=sort_desc)
        self.displayed_veiculos = filtered

        if hasattr(self, "veiculos_stats_var"):
            self.veiculos_stats_var.set(f"{len(filtered)} Veículos na Frota")

        if hasattr(self, "tree_veiculos"):
            if hasattr(self, "veiculos_headers"):
                self.update_tree_headers(self.tree_veiculos, self.veiculos_headers, sort_col, sort_desc)
            self.tree_veiculos.delete(*self.tree_veiculos.get_children())
            for idx, item in enumerate(filtered):
                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.tree_veiculos.insert(
                    "",
                    "end",
                    iid=str(idx),
                    tags=(row_tag,),
                    values=(
                        item.get("codigo", ""),
                        item.get("placa", ""),
                        item.get("descricao", ""),
                        item.get("marca", ""),
                        item.get("modelo", ""),
                        item.get("central", ""),
                    ),
                )

    def open_selected_ad_url(self):
        if not hasattr(self, "tree_publicidade") or not self.tree_publicidade.selection():
            messagebox.showinfo("Publicidade", "Selecione um lançamento de publicidade na tabela para abrir o comprovante no portal.", parent=self.root)
            return
        idx = int(self.tree_publicidade.selection()[0])
        if idx < len(self.displayed_advertising):
            url = self.displayed_advertising[idx].get("url") or "https://transparencia.pmpirapora.contassconsultoria.com.br/despesas/getsearchdespesas"
            webbrowser.open(url)

    def investigate_in_media(self, supplier):
        if hasattr(self, "filtro_ad_credor"):
            self.filtro_ad_credor.delete(0, tk.END)
            self.filtro_ad_credor.insert(0, supplier)
            self.apply_advertising_filters()
        self.notebook.select(self.tab_publicidade)

    # =========================================================================
    # MODAIS DE DETALHAMENTO COM RESUMO, AUDITORIA E BOTÃO PARA FONTE OFICIAL
    # =========================================================================

    def open_servant_details(self, _event=None):
        if not hasattr(self, "tree_servidores") or not self.tree_servidores.selection():
            return
        idx = int(self.tree_servidores.selection()[0])
        if idx >= len(self.displayed_servants):
            return
        item = self.displayed_servants[idx]

        win = tk.Toplevel(self.root)
        win.title(f"Servidor Público: {item.get('nome', '')}")
        win.geometry("820x620")
        win.configure(bg="#F8FAFC")

        txt = ScrolledText(win, wrap="word", font=("Segoe UI", 10), bg="#FFFFFF", fg="#1E293B", padx=16, pady=14)
        txt.pack(fill="both", expand=True, padx=12, pady=10)

        txt.tag_config("h1", font=("Segoe UI", 12, "bold"), foreground="#0369A1", spacing3=6)
        txt.tag_config("b", font=("Segoe UI", 10, "bold"), foreground="#0F172A")
        txt.tag_config("v", font=("Segoe UI", 10), foreground="#334155", spacing3=4)

        txt.insert("end", "DADOS CADASTRAIS DO SERVIDOR PÚBLICO MUNICIPAL\n", "h1")
        txt.insert("end", f"Nome Completo: ", "b")
        txt.insert("end", f"{item.get('nome', '')}\n", "v")
        txt.insert("end", f"Matrícula: ", "b")
        txt.insert("end", f"{item.get('matricula', '')}\n", "v")
        txt.insert("end", f"Cargo / Função: ", "b")
        txt.insert("end", f"{item.get('cargo', '')}\n", "v")
        txt.insert("end", f"Lotação / Secretaria: ", "b")
        txt.insert("end", f"{item.get('lotacao', '')}\n", "v")
        txt.insert("end", f"Órgão / Ente: ", "b")
        txt.insert("end", f"{item.get('orgao', 'Prefeitura')}\n", "v")
        txt.insert("end", f"Situação Cadastral: ", "b")
        txt.insert("end", f"{item.get('recisao', '')}\n", "v")
        txt.insert("end", f"Tipo de Vínculo: ", "b")
        txt.insert("end", f"{item.get('tipocontrato', '')}\n", "v")
        txt.insert("end", f"Carga Horária Semanal: ", "b")
        txt.insert("end", f"{item.get('cargahoraria', '')} horas\n", "v")
        txt.insert("end", f"Data de Admissão: ", "b")
        txt.insert("end", f"{item.get('admissao', '')}\n", "v")
        txt.insert("end", f"Salário Base: ", "b")
        txt.insert("end", f"{format_amount(item.get('salario_base'))}\n\n", "v")

        txt.insert("end", "INFORMAÇÃO DE TRANSPARÊNCIA E AUDITORIA CÍVICA:\n", "h1")
        txt.insert("end", (
            "Estes dados são públicos, extraídos diretamente do Portal da Transparência de Pirapora/MG "
            "em estrita conformidade com a Lei de Acesso à Informação (Lei 12.527/2011) e jurisprudência "
            "pacífica do Supremo Tribunal Federal (STF - Tema 483 de Repercussão Geral).\n"
        ), "v")

        btn_bar = tk.Frame(win, bg="#F8FAFC", padx=12, pady=10)
        btn_bar.pack(fill="x")

        url = "https://transparencia.pmpirapora.contassconsultoria.com.br/folhadepagamentos/getsearchfolhadepagamentos"
        if "câmara" in str(item.get('orgao', '')).lower():
            url = "https://transparencia.cmpirapora.contassconsultoria.com.br/folhadepagamentos/getsearchfolhadepagamentos"

        tk.Button(
            btn_bar,
            text="🌐 Abrir Folha de Pagamento Oficial no Portal da Transparência",
            command=lambda: webbrowser.open(url),
            bg="#0369A1",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=14,
            pady=6,
            cursor="hand2",
        ).pack(side="left")

    def open_advertising_details(self, _event=None):
        if not hasattr(self, "tree_publicidade") or not self.tree_publicidade.selection():
            return
        idx = int(self.tree_publicidade.selection()[0])
        if idx >= len(self.displayed_advertising):
            return
        item = self.displayed_advertising[idx]

        win = tk.Toplevel(self.root)
        win.title(f"Rastreamento de Publicidade: {item.get('destinacao', '')}")
        win.geometry("860x650")
        win.configure(bg="#F8FAFC")

        txt = ScrolledText(win, wrap="word", font=("Segoe UI", 10), bg="#FFFFFF", fg="#1E293B", padx=16, pady=14)
        txt.pack(fill="both", expand=True, padx=12, pady=10)

        txt.tag_config("h1", font=("Segoe UI", 12, "bold"), foreground="#C2410C", spacing3=6)
        txt.tag_config("b", font=("Segoe UI", 10, "bold"), foreground="#0F172A")
        txt.tag_config("v", font=("Segoe UI", 10), foreground="#334155", spacing3=4)
        txt.tag_config("box", font=("Segoe UI", 9), foreground="#0369A1", spacing3=4)

        txt.insert("end", "RASTREAMENTO DO DINHEIRO PÚBLICO — VEICULAÇÃO DE PUBLICIDADE\n", "h1")
        txt.insert("end", f"Destinação Final / Canal: ", "b")
        txt.insert("end", f"{item.get('destinacao', '')}\n", "v")
        txt.insert("end", f"Tipo de Mídia / Veículo: ", "b")
        txt.insert("end", f"{item.get('tipo_midia', '')}\n", "v")
        txt.insert("end", f"Quem Destinou (Origem): ", "b")
        txt.insert("end", f"{item.get('quem_destinou', 'Prefeitura Municipal (Comunicação Social)')}\n", "v")
        txt.insert("end", f"Nº do Empenho: ", "b")
        txt.insert("end", f"{item.get('empenho', '')}\n", "v")
        txt.insert("end", f"Nota Fiscal (NF): ", "b")
        txt.insert("end", f"{item.get('nota_fiscal', '')}\n", "v")
        txt.insert("end", f"Data do Lançamento: ", "b")
        txt.insert("end", f"{item.get('data_emiss', '')}\n", "v")
        txt.insert("end", f"Valor Pago: ", "b")
        txt.insert("end", f"{format_amount(item.get('valor_pago'))}\n", "v")
        txt.insert("end", f"Agência / Credor Intermediário: ", "b")
        txt.insert("end", f"{item.get('credor', '')}\n\n", "v")

        txt.insert("end", "HISTÓRICO E OBJETO DETALHADO DO GASTO:\n", "h1")
        txt.insert("end", f"{item.get('historico', 'Não informado')}\n\n", "v")

        txt.insert("end", "COMO SE CHEGOU A ESTA DESTINAÇÃO FINAL (AUDITORIA CÍVICA):\n", "h1")
        txt.insert("end", (
            "1. CONTRATAÇÃO DA AGÊNCIA: O Município contrata uma agência de publicidade (ex: BRASIL84 PUBLICIDADE E PROPAGANDA LTDA) "
            "mediante licitação única anual para serviços de publicidade institucional.\n"
            "2. SUBCONTRATAÇÃO E NOTAS FISCAIS: A agência executa campanhas e distribui a veiculação entre veículos de imprensa, "
            "portais de notícias, influenciadores digitais e emissoras de rádio da região.\n"
            "3. DISCRIMINAÇÃO NA LIQUIDAÇÃO: Para que o pagamento seja autorizado, a agência apresenta cada Nota Fiscal "
            "ao setor de contabilidade da Prefeitura. O histórico da liquidação contábil discrimina expressamente o canal destinatário "
            "(ex: 'PORTAL AQUI PIRAPORA ACONTECE', 'PORTAL PEIXE PIRAPORENSE', 'RÁDIO CLUBE', 'COBERTURA FOTOGRÁFICA').\n"
            "4. RASTREIO LÍQUIDO: O 'Fiscal do Povo' lê a íntegra das liquidações, identifica o subcontratado e subtrai cancelamentos "
            "para garantir que apenas os valores reais pagos aos veículos apareçam nesta tela.\n\n"
        ), "box")

        btn_bar = tk.Frame(win, bg="#F8FAFC", padx=12, pady=10)
        btn_bar.pack(fill="x")

        url = item.get("url") or "https://transparencia.pmpirapora.contassconsultoria.com.br/despesas/getsearchdespesas"
        tk.Button(
            btn_bar,
            text="🌐 Abrir Comprovante Oficial no Portal da Transparência",
            command=lambda: webbrowser.open(url),
            bg="#EA580C",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=14,
            pady=6,
            cursor="hand2",
        ).pack(side="left")

    def open_diaria_details(self, _event=None):
        if not hasattr(self, "tree_diarias") or not self.tree_diarias.selection():
            return
        idx = int(self.tree_diarias.selection()[0])
        if idx >= len(self.displayed_diarias):
            return
        item = self.displayed_diarias[idx]

        win = tk.Toplevel(self.root)
        win.title(f"Diária de Viagem: {item.get('beneficiario', '')}")
        win.geometry("820x560")
        win.configure(bg="#F8FAFC")

        txt = ScrolledText(win, wrap="word", font=("Segoe UI", 10), bg="#FFFFFF", fg="#1E293B", padx=16, pady=14)
        txt.pack(fill="both", expand=True, padx=12, pady=10)

        txt.tag_config("h1", font=("Segoe UI", 12, "bold"), foreground="#0F766E", spacing3=6)
        txt.tag_config("b", font=("Segoe UI", 10, "bold"), foreground="#0F172A")
        txt.tag_config("v", font=("Segoe UI", 10), foreground="#334155", spacing3=4)

        txt.insert("end", "DETALHAMENTO DE DIÁRIA E VIAGEM OFICIAL\n", "h1")
        txt.insert("end", f"Beneficiário: ", "b")
        txt.insert("end", f"{item.get('beneficiario', '')}\n", "v")
        txt.insert("end", f"Cargo / Função: ", "b")
        txt.insert("end", f"{item.get('cargofuncao', '')}\n", "v")
        txt.insert("end", f"Órgão / Ente: ", "b")
        txt.insert("end", f"{item.get('orgao', 'Prefeitura')}\n", "v")
        txt.insert("end", f"Período: ", "b")
        txt.insert("end", f"{item.get('periodo', '')}\n", "v")
        txt.insert("end", f"Rota: ", "b")
        txt.insert("end", f"{item.get('origem', 'Pirapora')} ➔ {item.get('destino', '')}\n", "v")
        txt.insert("end", f"Quantidade de Diárias: ", "b")
        txt.insert("end", f"{item.get('quantidade', '')}\n", "v")
        txt.insert("end", f"Valor Pago: ", "b")
        txt.insert("end", f"{format_amount(item.get('valorpago'))}\n\n", "v")

        txt.insert("end", "OBJETIVO E JUSTIFICATIVA OFICIAL DA VIAGEM:\n", "h1")
        txt.insert("end", f"{item.get('objetivo', 'Não informado')}\n", "v")

        btn_bar = tk.Frame(win, bg="#F8FAFC", padx=12, pady=10)
        btn_bar.pack(fill="x")

        url = "https://transparencia.pmpirapora.contassconsultoria.com.br/diarias/getsearchdiarias"
        if "câmara" in str(item.get('orgao', '')).lower():
            url = "https://transparencia.cmpirapora.contassconsultoria.com.br/diarias/getsearchdiarias"

        tk.Button(
            btn_bar,
            text="🌐 Abrir Diárias no Portal da Transparência",
            command=lambda: webbrowser.open(url),
            bg="#0F766E",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=14,
            pady=6,
            cursor="hand2",
        ).pack(side="left")

    def open_convenio_details(self, _event=None):
        if not hasattr(self, "tree_convenios") or not self.tree_convenios.selection():
            return
        idx = int(self.tree_convenios.selection()[0])
        if idx >= len(self.displayed_convenios):
            return
        item = self.displayed_convenios[idx]

        th = self.theme
        win = tk.Toplevel(self.root)
        win.title(f"Convênio / Parceria: Nº {item.get('numeroconvenio', '')}")
        win.geometry("860x620")
        win.configure(bg=th["window_bg"])

        txt = ScrolledText(win, wrap="word", font=("Segoe UI", 10), bg=th["card_bg"], fg=th["card_value"], padx=16, pady=14, relief="flat", bd=1)
        txt.pack(fill="both", expand=True, padx=12, pady=10)

        txt.tag_config("h1", font=("Segoe UI", 11, "bold"), foreground=th["btn_primary_bg"], spacing3=6)
        txt.tag_config("b", font=("Segoe UI", 10, "bold"), foreground=th["card_value"])
        txt.tag_config("v", font=("Segoe UI", 10), foreground=th["card_title"], spacing3=4)

        tipo_desc = "Concedido a Entidade / OSC (Fomento / Colaboração)" if item.get("tipo") == "Concedido" else "Recebido pela Prefeitura (Convênio / Repasse)"
        ben = clean_text(item.get("beneficiario") or item.get("instit") or "Não informado")

        txt.insert("end", "DETALHAMENTO DO CONVÊNIO / PARCERIA\n", "h1")
        for label, val in (
            ("Modalidade / Fluxo: ", tipo_desc),
            ("Nº do Termo / Convênio: ", item.get("numeroconvenio", "") or "Não informado"),
            ("Entidade Beneficiária / Concedente: ", ben),
            ("Instrumento Jurídico: ", item.get("tipoinstrumento", "") or "Não informado"),
            ("Situação Atual: ", item.get("status", "") or "Não informada"),
            ("Secretaria / Unidade Gestora: ", item.get("secretaria_gestora", "") or item.get("orgao", "")),
            ("Responsável pela Assinatura: ", item.get("responsavel_assinatura", "") or "Não informado"),
            ("Data da Assinatura: ", item.get("dtassinatura", "") or "Não informada"),
            ("Vigência: ", item.get("dtvigencia", "") or "Não informada"),
            ("Valor Global / Total: ", format_amount(item.get("valor"))),
            ("Valor de Repasse: ", format_amount(item.get("valor_repasse")) if item.get("valor_repasse") else "Conforme valor global"),
            ("Contrapartida: ", format_amount(item.get("valor_contrapartida")) if item.get("valor_contrapartida") else "R$ 0,00"),
        ):
            txt.insert("end", label, "b")
            txt.insert("end", f"{val}\n", "v")

        txt.insert("end", "\nOBJETO / FINALIDADE DO PLANO DE TRABALHO:\n", "h1")
        txt.insert("end", f"{item.get('objeto', 'Não informado')}\n", "v")

        if item.get("emendas_resumo"):
            txt.insert("end", "\nEMENDAS PARLAMENTARES VINCULADAS:\n", "h1")
            for part in str(item.get("emendas_resumo")).split(" | "):
                txt.insert("end", f"• {part}\n", "v")

        if item.get("repasses_resumo"):
            txt.insert("end", "\nREPASSES E PRESTAÇÃO DE CONTAS:\n", "h1")
            txt.insert("end", f"{item.get('repasses_resumo')}\n", "v")

        if item.get("documentos_resumo"):
            txt.insert("end", "\nDOCUMENTOS / ANEXOS NO PORTAL:\n", "h1")
            for doc in str(item.get("documentos_resumo")).split(" | "):
                txt.insert("end", f"• {doc}\n", "v")

        txt.configure(state="disabled")

        btn_bar = tk.Frame(win, bg=th["window_bg"], padx=12, pady=10)
        btn_bar.pack(fill="x")

        base = portal_base_for(item.get("orgao"))
        id_col = item.get("id_coluna")
        fallback_path = f"conveniosconcedidos/moredetails/{id_col}" if item.get("tipo") == "Concedido" else f"conveniosrecebidos/moredetails/{id_col}"
        url = clean_text(item.get("url", "")) or (f"{base}/{fallback_path}" if id_col else f"{base}/conveniosconcedidos/getsearchconveniosconcedidos")

        tk.Button(
            btn_bar,
            text="Abrir no Portal da Transparência",
            command=lambda: webbrowser.open(url),
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=12,
            pady=5,
            cursor="hand2",
        ).pack(side="left")

        tk.Button(
            btn_bar,
            text="Fechar",
            command=win.destroy,
            bg=th["card_bg"],
            fg=th["card_title"],
            font=("Segoe UI", 9),
            relief="solid",
            bd=1,
            padx=12,
            pady=4,
            cursor="hand2",
        ).pack(side="right")

    def open_obra_details(self, _event=None):
        if not hasattr(self, "tree_obras") or not self.tree_obras.selection():
            return
        idx = int(self.tree_obras.selection()[0])
        if idx >= len(self.displayed_obras):
            return
        item = self.displayed_obras[idx]

        th = self.theme
        win = tk.Toplevel(self.root)
        win.title(f"Obra Pública: Nº {item.get('numeroobra', '')}")
        win.geometry("820x560")
        win.configure(bg=th["window_bg"])

        txt = ScrolledText(win, wrap="word", font=("Segoe UI", 10), bg=th["card_bg"], fg=th["card_value"], padx=16, pady=14, relief="flat", bd=1)
        txt.pack(fill="both", expand=True, padx=12, pady=10)

        txt.tag_config("h1", font=("Segoe UI", 11, "bold"), foreground=th["btn_primary_bg"], spacing3=6)
        txt.tag_config("b", font=("Segoe UI", 10, "bold"), foreground=th["card_value"])
        txt.tag_config("v", font=("Segoe UI", 10), foreground=th["card_title"], spacing3=4)

        txt.insert("end", "DETALHAMENTO DA OBRA PÚBLICA\n", "h1")
        txt.insert("end", "Nº da Obra: ", "b")
        txt.insert("end", f"{item.get('numeroobra', '')}\n", "v")
        txt.insert("end", "Processo Licitatório: ", "b")
        txt.insert("end", f"{item.get('processo', '')}\n", "v")
        txt.insert("end", "Empresa Contratada: ", "b")
        txt.insert("end", f"{item.get('contratado', '')}\n", "v")
        txt.insert("end", "Valor Total Contratado: ", "b")
        txt.insert("end", f"{format_amount(item.get('valor'))}\n", "v")
        txt.insert("end", "Valor Total Medido: ", "b")
        txt.insert("end", f"{format_amount(item.get('valormedicao'))}\n", "v")
        txt.insert("end", "Percentual de Execução: ", "b")
        txt.insert("end", f"{item.get('percentual', '')}\n", "v")
        txt.insert("end", "Situação: ", "b")
        txt.insert("end", f"{item.get('situacao', '')}\n\n", "v")

        txt.insert("end", "OBJETO DA OBRA:\n", "h1")
        txt.insert("end", f"{item.get('objeto', 'Não informado')}\n", "v")

        btn_bar = tk.Frame(win, bg=th["window_bg"], padx=12, pady=10)
        btn_bar.pack(fill="x")

        url = "https://transparencia.pmpirapora.contassconsultoria.com.br/obras/getsearchobras"
        tk.Button(
            btn_bar,
            text="Abrir Obras no Portal da Transparência",
            command=lambda: webbrowser.open(url),
            bg=th["btn_primary_bg"],
            fg=th["btn_primary_fg"],
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=14,
            pady=5,
            cursor="hand2",
        ).pack(side="left")

        tk.Button(
            btn_bar,
            text="Fechar",
            command=win.destroy,
            bg=th["card_bg"],
            fg=th["card_title"],
            font=("Segoe UI", 9),
            relief="solid",
            bd=1,
            padx=12,
            pady=4,
            cursor="hand2",
        ).pack(side="right")

    def open_veiculo_details(self, _event=None):
        if not hasattr(self, "tree_veiculos") or not self.tree_veiculos.selection():
            return
        idx = int(self.tree_veiculos.selection()[0])
        if idx >= len(self.displayed_veiculos):
            return
        item = self.displayed_veiculos[idx]

        win = tk.Toplevel(self.root)
        win.title(f"Veículo Oficial: {item.get('placa', '')} - {item.get('modelo', '')}")
        win.geometry("780x500")
        win.configure(bg="#F8FAFC")

        txt = ScrolledText(win, wrap="word", font=("Segoe UI", 10), bg="#FFFFFF", fg="#1E293B", padx=16, pady=14)
        txt.pack(fill="both", expand=True, padx=12, pady=10)

        txt.tag_config("h1", font=("Segoe UI", 12, "bold"), foreground="#1E40AF", spacing3=6)
        txt.tag_config("b", font=("Segoe UI", 10, "bold"), foreground="#0F172A")
        txt.tag_config("v", font=("Segoe UI", 10), foreground="#334155", spacing3=4)

        txt.insert("end", "DETALHAMENTO DO VEÍCULO DA FROTA PÚBLICA\n", "h1")
        txt.insert("end", f"Placa Oficial: ", "b")
        txt.insert("end", f"{item.get('placa', '')}\n", "v")
        txt.insert("end", f"Código de Patrimônio: ", "b")
        txt.insert("end", f"{item.get('codigo', '')}\n", "v")
        txt.insert("end", f"Tipo / Categoria: ", "b")
        txt.insert("end", f"{item.get('descricao', '')}\n", "v")
        txt.insert("end", f"Marca: ", "b")
        txt.insert("end", f"{item.get('marca', '')}\n", "v")
        txt.insert("end", f"Modelo: ", "b")
        txt.insert("end", f"{item.get('modelo', '')}\n", "v")
        txt.insert("end", f"Órgão / Ente: ", "b")
        txt.insert("end", f"{item.get('orgao', 'Prefeitura')}\n", "v")
        txt.insert("end", f"Central de Destinação / Secretaria: ", "b")
        txt.insert("end", f"{item.get('central', '')}\n\n", "v")

        btn_bar = tk.Frame(win, bg="#F8FAFC", padx=12, pady=10)
        btn_bar.pack(fill="x")

        url = "https://transparencia.pmpirapora.contassconsultoria.com.br/veiculos/getsearchveiculos"
        if "câmara" in str(item.get('orgao', '')).lower():
            url = "https://transparencia.cmpirapora.contassconsultoria.com.br/veiculos/getsearchveiculos"

        tk.Button(
            btn_bar,
            text="🌐 Abrir Frota de Veículos no Portal da Transparência",
            command=lambda: webbrowser.open(url),
            bg="#1E40AF",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=14,
            pady=6,
            cursor="hand2",
        ).pack(side="left")

    def open_emenda_details(self, _event=None):
        if not hasattr(self, "tree_emendas") or not self.tree_emendas.selection():
            return
        idx = int(self.tree_emendas.selection()[0])
        if idx >= len(self.displayed_emendas):
            return
        item = self.displayed_emendas[idx]

        win = tk.Toplevel(self.root)
        win.title(f"Emenda Parlamentar: {item.get('parlamentar', '')} ({item.get('nivel', '')})")
        win.geometry("900x680")
        win.configure(bg="#F8FAFC")

        txt = ScrolledText(win, wrap="word", font=("Segoe UI", 10), bg="#FFFFFF", fg="#1E293B", padx=16, pady=14)
        txt.pack(fill="both", expand=True, padx=12, pady=10)

        txt.tag_config("h1", font=("Segoe UI", 12, "bold"), foreground="#1E40AF", spacing3=6)
        txt.tag_config("alert", font=("Segoe UI", 11, "bold"), foreground="#DC2626", spacing3=6)
        txt.tag_config("b", font=("Segoe UI", 10, "bold"), foreground="#0F172A")
        txt.tag_config("v", font=("Segoe UI", 10), foreground="#334155", spacing3=4)
        txt.tag_config("box", font=("Segoe UI", 9), foreground="#0369A1", spacing3=4)

        txt.insert("end", "DESTINAÇÃO DE EMENDA PARLAMENTAR — FISCALIZAÇÃO CÍVICA\n", "h1")
        txt.insert("end", f"Parlamentar (Autor): ", "b")
        txt.insert("end", f"{item.get('parlamentar', '')} ({item.get('partido', '')})\n", "v")
        txt.insert("end", f"Esfera / Nível: ", "b")
        txt.insert("end", f"{item.get('nivel', '')}\n", "v")
        txt.insert("end", f"Tipo de Emenda: ", "b")
        txt.insert("end", f"{item.get('tipo_emenda', '')}\n", "v")
        txt.insert("end", f"Identificação / Número: ", "b")
        txt.insert("end", f"{item.get('identificacao', '')}\n", "v")
        txt.insert("end", f"Ano Base: ", "b")
        txt.insert("end", f"{item.get('ano', '')}\n", "v")
        txt.insert("end", f"Situação Oficial: ", "b")
        txt.insert("end", f"{item.get('situacao', '')}\n\n", "v")

        sinal = item.get("sinal")
        if sinal:
            txt.insert("end", "🚨 SINAL DE AUDITORIA IDENTIFICADO:\n", "alert")
            txt.insert("end", f"{sinal}\n\n", "v")

        txt.insert("end", "VALORES E EXECUÇÃO ORÇAMENTÁRIA:\n", "h1")
        txt.insert("end", f"Valor Indicado / Destinado: ", "b")
        txt.insert("end", f"{format_amount(item.get('valor'))}\n", "v")
        txt.insert("end", f"Valor Recebido em Conta (Município): ", "b")
        txt.insert("end", f"{format_amount(item.get('recebido'))}\n", "v")
        txt.insert("end", f"Valor Empenhado: ", "b")
        txt.insert("end", f"{format_amount(item.get('empenhado'))}\n", "v")
        txt.insert("end", f"Valor Liquidado: ", "b")
        txt.insert("end", f"{format_amount(item.get('liquidado'))}\n", "v")
        txt.insert("end", f"Valor Pago: ", "b")
        txt.insert("end", f"{format_amount(item.get('pago'))}\n\n", "v")

        txt.insert("end", "OBJETO E DESTINAÇÃO DA EMENDA:\n", "h1")
        txt.insert("end", f"{item.get('objeto', 'Não informado')}\n\n", "v")

        if item.get("executor"):
            txt.insert("end", "Órgão Executor: ", "b")
            txt.insert("end", f"{item.get('executor', '')}\n", "v")

        if item.get("beneficiario"):
            txt.insert("end", "Beneficiário / Fornecedor: ", "b")
            txt.insert("end", f"{item.get('beneficiario', '')}\n\n", "v")
        elif item.get("executor"):
            txt.insert("end", "\n", "v")

        if item.get("vinculos"):
            txt.insert("end", "EMPENHOS E DESPESAS VINCULADAS:\n", "h1")
            txt.insert("end", f"{item.get('vinculos', '')}\n\n", "v")

        txt.insert("end", "FONTE PRIMÁRIA DOS DADOS:\n", "h1")
        txt.insert("end", f"{item.get('fonte', 'TransfereGov / Portal da Transparência')}\n", "v")

        btn_bar = tk.Frame(win, bg="#F8FAFC", padx=12, pady=10)
        btn_bar.pack(fill="x")

        url = item.get("url") or item.get("url2") or "https://portaldatransparencia.gov.br/transferencias/especiais"
        tk.Button(
            btn_bar,
            text="🌐 Abrir Registro Oficial (TransfereGov / Portal Oficial)",
            command=lambda: webbrowser.open(url),
            bg="#1E40AF",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=14,
            pady=6,
            cursor="hand2",
        ).pack(side="left", padx=4)

    def open_contract_details(self, _event=None):
        contract_data = None
        tree = _event.widget if (_event and hasattr(_event, "widget") and isinstance(_event.widget, ttk.Treeview)) else None
        if not tree:
            for candidate in (getattr(self, "tree_contratos_pref", None), getattr(self, "tree_contratos_camara", None), getattr(self, "tree_contratos", None)):
                if candidate and candidate.selection():
                    tree = candidate
                    break
        if not tree or not tree.selection():
            return

        sel = tree.selection()[0]
        try:
            idx = int(sel)
        except Exception:
            return

        if tree == getattr(self, "tree_contratos_pref", None):
            c_list = getattr(self, "displayed_pref_contracts", [])
        elif tree == getattr(self, "tree_contratos_camara", None):
            c_list = getattr(self, "displayed_cam_contracts", [])
        else:
            c_list = getattr(self, "displayed_contracts", [])

        if idx < len(c_list):
            contract_data = c_list[idx]
        if not contract_data:
            return

        if not contract_data:
            return
        item = contract_data

        win = tk.Toplevel(self.root)
        win.title(f"Detalhes do Contrato {item.get('number', '')} ({item.get('year', '')})")
        win.geometry("820x620")
        win.minsize(600, 450)

        try:
            if hasattr(self, "app_icon_photo"):
                win.iconphoto(True, self.app_icon_photo)
        except Exception:
            pass

        # Barra superior com Botão de Abertura
        top_bar = tk.Frame(win, bg="#102A45", padx=12, pady=8)
        top_bar.pack(fill="x")
        tk.Label(
            top_bar,
            text=f"CONTRATO {item.get('number', 'S/N')} — {item.get('year', '')}",
            fg="white",
            bg="#102A45",
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left")

        url = item.get("url", "")
        if url and url.startswith(("http://", "https://")):
            tk.Button(
                top_bar,
                text="Abrir Fonte Original no Navegador",
                command=lambda: webbrowser.open(url),
                bg="#2868A8",
                fg="white",
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                padx=10,
                pady=3,
                cursor="hand2",
            ).pack(side="right")

        # Conteúdo do Contrato
        txt = tk.Text(win, wrap="word", padx=14, pady=12, font=("Segoe UI", 10))
        sbar = ttk.Scrollbar(win, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sbar.set)
        sbar.pack(side="right", fill="y")
        txt.pack(fill="both", expand=True)

        txt.tag_configure("h1", font=("Segoe UI", 12, "bold"), foreground="#102A45")
        txt.tag_configure("k", font=("Segoe UI", 10, "bold"), foreground="#333333")
        txt.tag_configure("v", font=("Segoe UI", 10), foreground="#111111")
        txt.tag_configure("warn", font=("Segoe UI", 10, "bold"), foreground="#C0392B")

        txt.insert("end", "DADOS CADASTRAIS DO CONTRATO\n\n", "h1")

        fields = [
            ("Ano do Exercício", item.get("year")),
            ("Número do Contrato", item.get("number")),
            ("Fornecedor / Razão Social", item.get("supplier")),
            ("CNPJ / CPF do Contratado", format_cnpj(item.get("cnpj"))),
            ("Modalidade de Licitação", item.get("modality")),
            ("Número do Processo Licitatório", item.get("process_number")),
            ("Valor Global Registrado", format_amount(item.get("amount"))),
            ("Data de Assinatura", item.get("date_text")),
            ("Período de Vigência", item.get("term_text")),
            ("Situação Atual", item.get("status")),
            ("Fonte dos Dados", item.get("source")),
        ]

        for label, val in fields:
            txt.insert("end", f"{label}: ", "k")
            txt.insert("end", f"{val or 'Não informado'}\n", "v")

        txt.insert("end", "\nRESUMO DO OBJETO (LEITURA RÁPIDA)\n", "h1")
        txt.insert("end", f"{summarize_contract_object(item.get('object_text', ''))}\n\n", "v")
        txt.insert("end", "OBJETO DA CONTRATAÇÃO (TEXTO OFICIAL COMPLETO NA ÍNTEGRA)\n", "h1")
        txt.insert("end", f"{item.get('object_text') or 'Não informado'}\n\n", "v")

        if item.get("additives_summary"):
            txt.insert("end", "ADITIVOS CONTRATUAIS REGISTRADOS\n", "h1")
            txt.insert("end", f"{item.get('additives_summary')}\n\n", "warn")

        if item.get("payments_summary"):
            txt.insert("end", "RESUMO DE PAGAMENTOS / EXECUÇÃO\n", "h1")
            txt.insert("end", f"{item.get('payments_summary')}\n\n", "v")

        txt.configure(state="disabled")

    def open_expense_details(self, _event=None):
        """Abre janela de detalhamento com histórico da despesa, destinação e anotações do auditor."""
        item_id = None
        tree = getattr(self, "tree_despesas", None)
        if tree and tree.selection():
            item_id = tree.selection()[0]
        elif hasattr(self, "tree_despesas_pref") and self.tree_despesas_pref.selection():
            tree = self.tree_despesas_pref
            item_id = tree.selection()[0]

        if not item_id:
            return

        try:
            exp_idx = int(item_id)
            if hasattr(self, "displayed_expenses") and exp_idx < len(self.displayed_expenses):
                data = self.displayed_expenses[exp_idx]
            else:
                return
        except Exception:
            return

        win = tk.Toplevel(self.root)
        win.title(f"Destinação do Dinheiro Público — Empenho {data.get('number', '')}")
        win.geometry("900x680")
        win.minsize(750, 520)
        win.configure(bg="#F8FAFC")

        try:
            if hasattr(self, "app_icon_photo"):
                win.iconphoto(True, self.app_icon_photo)
        except Exception:
            pass

        # Top Banner
        top_ban = tk.Frame(win, bg="#18181B", padx=16, pady=12)
        top_ban.pack(fill="x")
        tk.Label(
            top_ban,
            text=f"DESTINAÇÃO DE RECURSOS PÚBLICOS • EMPENHO Nº {data.get('number', '')}",
            bg="#18181B",
            fg="#FFFFFF",
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w")
        tk.Label(
            top_ban,
            text=f"Exercício: {data.get('year', '')} • Favorecido: {data.get('creditor', '')}",
            bg="#18181B",
            fg="#FB923C",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 0))

        # Informações Financeiras (Cartões)
        fin_frame = tk.Frame(win, bg="#FFFFFF", padx=16, pady=10, relief="solid", bd=1)
        fin_frame.pack(fill="x", padx=16, pady=10)

        cols = [
            ("VALOR EMPENHADO (Compromisso)", format_amount(data.get("amount_empenhado")), "#16A34A"),
            ("VALOR LIQUIDADO (Entrega)", format_amount(data.get("amount_liquidado")), "#2563EB"),
            ("VALOR PAGO (Transferido)", format_amount(data.get("amount_pago")), "#EA580C"),
            ("VALOR ANULADO", format_amount(data.get("amount_anulado")), "#71717A"),
        ]
        for lbl, val, col_hex in cols:
            b_box = tk.Frame(fin_frame, bg="#F8FAFC", padx=8, pady=6, relief="solid", bd=1)
            b_box.pack(side="left", fill="both", expand=True, padx=4)
            tk.Label(b_box, text=lbl, bg="#F8FAFC", fg="#71717A", font=("Segoe UI", 8)).pack(anchor="w")
            tk.Label(b_box, text=val, bg="#F8FAFC", fg=col_hex, font=("Segoe UI", 11, "bold")).pack(anchor="w")

        # Dados da Transação
        info_frame = tk.Frame(win, bg="#FFFFFF", padx=16, pady=10, relief="solid", bd=1)
        info_frame.pack(fill="x", padx=16, pady=(0, 10))

        rows_info = [
            ("Credor / Beneficiário:", data.get("creditor", "")),
            ("CNPJ / CPF:", data.get("cnpj_cpf", "") or "Não identificado"),
            ("Data de Emissão do Empenho:", data.get("date_text", "")),
            ("Fonte Oficial dos Dados:", data.get("source", "")),
        ]
        for l_lbl, l_val in rows_info:
            r_box = tk.Frame(info_frame, bg="#FFFFFF")
            r_box.pack(fill="x", pady=2)
            tk.Label(r_box, text=l_lbl, bg="#FFFFFF", fg="#71717A", font=("Segoe UI", 9, "bold"), width=25, anchor="w").pack(side="left")
            tk.Label(r_box, text=l_val, bg="#FFFFFF", fg="#18181B", font=("Segoe UI", 9), anchor="w").pack(side="left", fill="x", expand=True)

        # Caderno de Anotações do Fiscal para este Empenho
        notes_frame = tk.LabelFrame(win, text=" 📝 Minhas Anotações de Auditoria para este Empenho ", bg="#FFFFFF", padx=12, pady=8, font=("Segoe UI", 9, "bold"))
        notes_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        rec_key = data.get("record_key", "")
        existing_notes = ""
        try:
            conn = db_connection()
            r_note = conn.execute("SELECT notes FROM user_audit_notes WHERE record_key = ?", (rec_key,)).fetchone()
            if r_note and r_note[0]:
                existing_notes = r_note[0]
            conn.close()
        except Exception:
            pass

        txt_notes = scrolledtext.ScrolledText(notes_frame, wrap="word", height=6, font=("Segoe UI", 9))
        txt_notes.pack(fill="both", expand=True, pady=4)
        if existing_notes:
            txt_notes.insert("1.0", existing_notes)

        # Botões de Ação
        btn_bar = tk.Frame(win, bg="#F8FAFC", padx=16, pady=6)
        btn_bar.pack(fill="x", side="bottom")

        def save_exp_note():
            val = txt_notes.get("1.0", "end-1c").strip()
            save_user_audit_note(rec_key, "expense", "Anotado", val)
            messagebox.showinfo("Sucesso", "Anotações do empenho salvas com sucesso no banco de dados!")

        tk.Button(
            btn_bar,
            text="💾 Salvar Minhas Anotações",
            command=save_exp_note,
            bg="#EA580C",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
        ).pack(side="left")

        url_portal = data.get("url")
        if url_portal:
            tk.Button(
                btn_bar,
                text="🌐 Abrir Página Oficial do Empenho no Navegador",
                command=lambda: webbrowser.open(url_portal),
                bg="#2563EB",
                fg="white",
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                padx=12,
                pady=4,
                cursor="hand2",
            ).pack(side="left", padx=8)

        tk.Button(
            btn_bar,
            text="Fechar",
            command=win.destroy,
            bg="#E4E4E7",
            fg="#27272A",
            font=("Segoe UI", 9),
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
        ).pack(side="right")

    
    def open_alert_details(self, _event=None):
        tree = _event.widget if (_event and hasattr(_event, "widget") and isinstance(_event.widget, ttk.Treeview)) else None
        if not tree:
            for candidate in (getattr(self, "tree_alertas_pref", None), getattr(self, "tree_alertas_camara", None), getattr(self, "tree_alertas", None)):
                if candidate and candidate.selection():
                    tree = candidate
                    break
        if not tree or not tree.selection():
            return

        sel = tree.selection()[0]
        try:
            idx = int(sel)
        except Exception:
            return

        if tree == getattr(self, "tree_alertas_pref", None):
            alert_list = getattr(self, "displayed_pref_alerts", [])
        elif tree == getattr(self, "tree_alertas_camara", None):
            alert_list = getattr(self, "displayed_cam_alerts", [])
        else:
            alert_list = getattr(self, "displayed_alerts", [])

        if idx >= len(alert_list):
            return
        item = alert_list[idx]
        win = tk.Toplevel(self.root)
        win.title(f"Bancada de Auditoria — {item.get('alert_type', '')}")
        win.geometry("940x680")
        win.minsize(700, 500)
        win.configure(bg="#F8FAFC")

        # Barra Superior (Grafite Escuro e Laranja)
        top_bar = tk.Frame(win, bg="#18181B", padx=14, pady=10)
        top_bar.pack(fill="x")

        top_left = tk.Frame(top_bar, bg="#18181B")
        top_left.pack(side="left")

        tk.Label(
            top_left,
            text=f"SINAL DE ATENÇÃO: {item.get('alert_type', '').upper()}",
            fg="#FFFFFF",
            bg="#18181B",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")

        tk.Label(
            top_left,
            text=f"Entidade/Fornecedor: {item.get('entity', 'Geral')} | Nível: {item.get('level', 'Atenção')}",
            fg="#FB923C",
            bg="#18181B",
            font=("Segoe UI", 9),
        ).pack(anchor="w")

        url = item.get("url", "")
        if url and url.startswith(("http://", "https://")):
            tk.Button(
                top_bar,
                text="🌐 Abrir Evidência Original no Navegador",
                command=lambda: webbrowser.open(url),
                bg="#EA580C",
                activebackground="#C2410C",
                fg="white",
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                padx=12,
                pady=4,
                cursor="hand2",
            ).pack(side="right")

        # Notebook com 2 Abas Internas: Relatório Didático + Caderno de Anotações
        nb = FluidRoundedNotebook(win, style="TNotebook", theme=self.theme, app_ref=self)
        nb.pack(fill="both", expand=True, padx=12, pady=10)

        tab_relatorio = ttk.Frame(nb)
        tab_anotacoes = ttk.Frame(nb)

        nb.add(tab_relatorio, text="  Relatório do Alerta  ")
        nb.add(tab_anotacoes, text="  Anotações e Situação  ")

        # --- ABA 1: RELATÓRIO DIDÁTICO ---
        txt_frame = tk.Frame(tab_relatorio, bg="#FFFFFF")
        txt_frame.pack(fill="both", expand=True)

        txt = tk.Text(txt_frame, wrap="word", padx=16, pady=14, font=("Segoe UI", 10), bg="#FFFFFF", fg="#18181B")
        sbar = ttk.Scrollbar(txt_frame, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sbar.set)
        sbar.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)

        guide = get_didactic_audit_guide(
            item.get("alert_type", ""),
            item.get("entity", ""),
            item.get("rule", ""),
            item.get("reason", ""),
            item.get("evidence", ""),
        )

        content = (
            f"================================================================================\n"
            f"1. ENQUADRAMENTO JURÍDICO E CONCEITO:\n"
            f"================================================================================\n"
            f"{guide['conceito']}\n\n"
            f"================================================================================\n"
            f"2. POR QUE ESTE ALERTA FOI ACIONADO PARA ESTE CASO?\n"
            f"================================================================================\n"
            f"{guide['por_que']}\n\n"
            f"Motivo Específico Registrado:\n{item.get('reason', '')}\n\n"
            f"Regra Técnica Aplicada:\n{item.get('rule', '')}\n\n"
            f"================================================================================\n"
            f"3. CHECKLIST DO CIDADÃO (O QUE CONFERIR NO PROCESSO/PORTAL):\n"
            f"================================================================================\n"
            f"{guide['checklist']}\n\n"
            f"================================================================================\n"
            f"4. EVIDÊNCIAS E REGISTROS RELACIONADOS NA AMOSTRA:\n"
            f"================================================================================\n"
            f"{item.get('evidence', 'Sem evidências adicionais anexadas.')}\n\n"
            f"Link da Fonte Primária: {item.get('url', 'Não disponível')}\n\n"
            f"================================================================================\n"
            f"5. LIMITAÇÕES METODOLÓGICAS DA ANÁLISE:\n"
            f"================================================================================\n"
            f"{item.get('limitations', '')}\n\n"
            f"NOTA DE ISENÇÃO CÍVICA: Os alertas gerados pelo Fiscal do Povo representam sinais descritivos "
            f"para orientar a conferência documental independente. Não constituem acusação de ilegalidade, "
            f"nem juízo definitivo de irregularidade."
        )
        txt.insert("1.0", content)
        txt.config(state="disabled")

        # --- ABA 2: MEU CADERNO DE ANOTAÇÕES E SITUAÇÃO ---
        anot_frame = tk.Frame(tab_anotacoes, bg="#FFFFFF", padx=18, pady=16)
        anot_frame.pack(fill="both", expand=True)

        tk.Label(
            anot_frame,
            text="CADERNO DE AUDITORIA DO FISCAL",
            bg="#FFFFFF",
            fg="#EA580C",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w")

        tk.Label(
            anot_frame,
            text="Utilize este espaço para registrar suas anotações pessoais, protocolos de pedidos via e-SIC/Ouvidoria, "
                 "conclusões da conferência de notas fiscais e definir a situação atual deste caso.",
            bg="#FFFFFF",
            fg="#71717A",
            font=("Segoe UI", 9),
            wraplength=850,
            justify="left",
        ).pack(anchor="w", pady=(2, 14))

        # Linha de Seleção da Situação
        sit_box = tk.Frame(anot_frame, bg="#FFFFFF")
        sit_box.pack(fill="x", pady=(0, 12))

        tk.Label(
            sit_box,
            text="Situação da Análise:",
            bg="#FFFFFF",
            fg="#18181B",
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left", padx=(0, 10))

        status_options = [
            "Pendente de Conferência",
            "Em Análise / Documentos Solicitados",
            "Conferido — Justificativa e Preço Regulares",
            "Documentação Incompleta / Omissão de Anexos",
            "Requer Pedido via e-SIC / Ouvidoria",
            "Indício de Irregularidade / Encaminhar ao MP/TCE",
        ]

        current_user_status = item.get("user_status") or "Pendente de Conferência"
        combo_status = ttk.Combobox(
            sit_box,
            values=status_options,
            state="readonly",
            width=45,
            font=("Segoe UI", 10),
        )
        combo_status.set(current_user_status)
        combo_status.pack(side="left")

        # Timestamp de última atualização
        lbl_updated = tk.Label(
            sit_box,
            text=f"Última alteração: {item.get('user_updated_at') or 'Ainda não anotado'}",
            bg="#FFFFFF",
            fg="#A1A1AA",
            font=("Segoe UI", 9, "italic"),
        )
        lbl_updated.pack(side="right", padx=6)

        # Campo de Anotações Multilinha
        tk.Label(
            anot_frame,
            text="Minhas Anotações e Observações do Caso:",
            bg="#FFFFFF",
            fg="#18181B",
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        txt_notes = tk.Text(anot_frame, wrap="word", height=14, font=("Segoe UI", 10), bg="#FFF7ED", fg="#18181B", relief="solid", bd=1, highlightbackground="#FDBA74")
        txt_notes.pack(fill="both", expand=True, pady=(0, 12))
        txt_notes.insert("1.0", item.get("user_notes") or "")

        # Barra Inferior com Botão Salvar e Status
        save_bar = tk.Frame(anot_frame, bg="#FFFFFF")
        save_bar.pack(fill="x")

        feedback_var = tk.StringVar(value="")
        lbl_feedback = tk.Label(save_bar, textvariable=feedback_var, bg="#FFFFFF", fg="#16A34A", font=("Segoe UI", 10, "bold"))
        lbl_feedback.pack(side="left")

        def save_action():
            new_status = combo_status.get()
            new_text = txt_notes.get("1.0", tk.END).strip()
            record_key = item.get("record_key") or item.get("rule", "")[:120]

            save_user_audit_note(record_key, "alert", new_status, new_text)

            # Atualizar no item da memória
            item["user_status"] = new_status
            item["user_notes"] = new_text
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            item["user_updated_at"] = now_str
            lbl_updated.config(text=f"Última alteração: {now_str}")

            # Re-renderizar a tabela de alertas para atualizar visualmente a coluna de situação
            self.render_alerts()

            feedback_var.set("✅ Anotações e situação salvas com sucesso no banco de dados!")
            self.root.after(4000, lambda: feedback_var.set(""))

        btn_save = tk.Button(
            save_bar,
            text="💾 Salvar Situação e Minhas Anotações",
            command=save_action,
            bg="#EA580C",
            activebackground="#C2410C",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            padx=16,
            pady=6,
            cursor="hand2",
        )
        btn_save.pack(side="right")

    def open_gazette_details(self, _event=None):
        selection = self.tree_diarios.selection()
        if not selection:
            return

        idx = int(selection[0])
        if idx >= len(self.displayed_gazettes):
            return

        item = self.displayed_gazettes[idx]
        win = tk.Toplevel(self.root)
        win.title("Publicação do Diário Oficial")
        win.geometry("780x520")

        top_bar = tk.Frame(win, bg="#102A45", padx=12, pady=8)
        top_bar.pack(fill="x")
        tk.Label(
            top_bar,
            text=f"PUBLICAÇÃO — {item.get('published', '')}",
            fg="white",
            bg="#102A45",
            font=("Segoe UI", 11, "bold"),
        ).pack(side="left")

        url = item.get("url", "")
        if url and url.startswith(("http://", "https://")):
            tk.Button(
                top_bar,
                text="Abrir Publicação Oficial",
                command=lambda: webbrowser.open(url),
                bg="#2868A8",
                fg="white",
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                padx=10,
                pady=3,
                cursor="hand2",
            ).pack(side="right")

        txt = tk.Text(win, wrap="word", padx=14, pady=12, font=("Segoe UI", 10))
        sbar = ttk.Scrollbar(win, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sbar.set)
        sbar.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)

        content = (
            f"Título: {item.get('title')}\n"
            f"Data: {item.get('published')}\n"
            f"Órgão: {item.get('organ')}\n"
            f"Termo Pesquisado: {item.get('term')}\n"
            f"Edição / Código: {item.get('edition', '')} {item.get('code', '')}\n"
            f"Fonte: {item.get('source')}\n"
            f"Link: {item.get('url')}\n\n"
            f"EXCERTO DA MATÉRIA:\n{item.get('excerpt')}\n"
        )
        txt.insert("1.0", content)
        txt.config(state="disabled")


# ============================================================
# PONTO DE ENTRADA PRINCIPAL
# ============================================================

def main():
    root = None
    try:
        initialize_database()
        root = tk.Tk()
        app = MonitoramentoApp(root)
        root.mainloop()
    except Exception as exc:
        tb_str = traceback.format_exc()
        report = format_diagnostic_report(
            title="Erro Crítico na Inicialização",
            error_msg=str(exc),
            tb_text=tb_str,
            context_info="Execução principal (main)",
        )
        try:
            err_root = root if (root is not None and root.winfo_exists()) else tk.Tk()
            err_root.withdraw()
            win = show_error_log_dialog(
                err_root,
                "Erro Crítico na Inicialização",
                f"Falha ao iniciar o S.D.P — Seguindo Dinheiro Público:\n{exc}",
                report,
                force_show=True,
            )
            if win is not None:
                err_root.wait_window(win)
        except Exception:
            pass


if __name__ == "__main__":
    main()
