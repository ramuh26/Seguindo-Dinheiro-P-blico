# -*- coding: utf-8 -*-
"""
Módulo de Auditoria Cívica de Shows Artísticos e Comparativo entre Cidades Similares.

Metodologia inspirada em cruzamentos públicos de contratações por inexigibilidade
(Art. 74, inciso II, e Art. 23, § 4º, da Lei Federal nº 14.133/2021):
1. Identifica municípios do mesmo estado com porte populacional semelhante via IBGE (Censo 2022);
2. Extrai contratos locais de shows artísticos, apresentações musicais e festividades;
3. Consulta diários oficiais municipais (SIGPub / AMM-MG e portais estaduais equivalentes)
   para levantar contratações de shows nas cidades similares;
4. Compara cachês por artista semelhante, mediana de mercado entre cidades equivalentes e
   gasto por habitante (R$/hab.), gerando sinais explicáveis e rastreáveis até a fonte oficial.
"""

import hashlib
import json
import re
import sqlite3
import statistics
import time
import unicodedata
from datetime import datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

IBGE_CENSO_2022_URL = (
    "https://servicodados.ibge.gov.br/api/v3/agregados/4714/periodos/2022/variaveis/93"
)

SIGPUB_PORTALS = {
    "MG": "https://www.diariomunicipal.com.br/amm-mg",
    "PE": "https://www.diariomunicipal.com.br/amupe",
    "PB": "https://www.diariomunicipal.com.br/famup",
    "MT": "https://www.diariomunicipal.com.br/amm-mt",
    "ES": "https://www.diariomunicipal.com.br/amunes",
    "MS": "https://www.diariomunicipal.com.br/amms",
    "RN": "https://www.diariomunicipal.com.br/femurn",
    "AL": "https://www.diariomunicipal.com.br/ama",
    "PI": "https://www.diariomunicipal.com.br/appm",
    "MA": "https://www.diariomunicipal.com.br/famem",
}

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
}

# Cache em memória para evitar chamadas repetidas ao IBGE na mesma execução
_IBGE_PEERS_CACHE = {}

# Fallback offline de referência para Pirapora/MG (IBGE Censo 2022)
OFFLINE_MG_CITIES = [
    {"ibge": "3151206", "name": "Pirapora", "uf": "MG", "pop": 55606},
    {"ibge": "3169406", "name": "Três Pontas", "uf": "MG", "pop": 55255},
    {"ibge": "3125101", "name": "Extrema", "uf": "MG", "pop": 53482},
    {"ibge": "3152105", "name": "Ponte Nova", "uf": "MG", "pop": 57776},
    {"ibge": "3131901", "name": "Itabirito", "uf": "MG", "pop": 53365},
    {"ibge": "3118007", "name": "Congonhas", "uf": "MG", "pop": 52890},
    {"ibge": "3161106", "name": "São Francisco", "uf": "MG", "pop": 52762},
    {"ibge": "3127107", "name": "Frutal", "uf": "MG", "pop": 58588},
    {"ibge": "3111200", "name": "Campo Belo", "uf": "MG", "pop": 52277},
    {"ibge": "3107406", "name": "Bom Despacho", "uf": "MG", "pop": 51737},
    {"ibge": "3137205", "name": "Lagoa da Prata", "uf": "MG", "pop": 51412},
    {"ibge": "3138401", "name": "Leopoldina", "uf": "MG", "pop": 51145},
    {"ibge": "3128709", "name": "Guaxupé", "uf": "MG", "pop": 50911},
    {"ibge": "3107307", "name": "Bocaiúva", "uf": "MG", "pop": 48032},
    {"ibge": "3121605", "name": "Diamantina", "uf": "MG", "pop": 47702},
    {"ibge": "3136306", "name": "João Pinheiro", "uf": "MG", "pop": 46801},
    {"ibge": "3135209", "name": "Januária", "uf": "MG", "pop": 65150},
]

_STOPWORDS_ARTISTA = {
    "show", "shows", "artistico", "artistica", "artisticos", "artisticas",
    "musical", "musicais", "apresentacao", "apresentacoes", "atracao", "atracoes",
    "cantor", "cantora", "dupla", "banda", "grupo", "artista", "artistas", "sertaneja", "sertanejo",
    "nacional", "regional", "local", "publico", "publica", "evento", "eventos",
    "festa", "festividades", "festejos", "carnaval", "reveillon", "aniversario",
    "exposicao", "expo", "natal", "pirapora", "municipio", "prefeitura", "cidade",
    "empresa", "ltda", "eireli", "me", "epp", "s/a", "sa", "producoes", "producao",
    "entretenimento", "comercio", "servicos", "cultura", "turismo", "promocoes",
    "e", "de", "do", "da", "dos", "das", "com", "para", "em", "na", "no", "ao", "a", "o",
}


def _norm(text):
    if not text:
        return ""
    s = unicodedata.normalize("NFKD", str(text))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join(s.lower().split())


def _clean_text(text):
    return " ".join(str(text or "").split()).strip()


def _fmt_brl(val):
    if val is None:
        return "Não informado"
    try:
        v = float(val)
    except (TypeError, ValueError):
        return "Não informado"
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def _fmt_int(val):
    try:
        return f"{int(val):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


def _parse_brl_amount(raw):
    if raw is None:
        return 0.0
    if isinstance(raw, (int, float)):
        return float(raw)
    s = re.sub(r"[^\d,\.]", "", str(raw).strip())
    if not s:
        return 0.0
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _year_from_text(text):
    m = re.search(r"\b(20\d{2})\b", str(text or ""))
    return m.group(1) if m else ""


def _make_record_key(*parts):
    joined = "|".join(_norm(p) for p in parts)
    return hashlib.sha1(joined.encode("utf-8")).hexdigest()[:24]


def fetch_ibge_peer_cities(
    city_ibge="3151206",
    city_name="Pirapora",
    city_uf="MG",
    tolerance=0.30,
    max_peers=20,
    session=None,
    timeout=12,
):
    """
    Consulta o IBGE (Censo 2022 - agregado 4714, variável 93) para descobrir municípios
    da mesma UF com população dentro da faixa ±tolerance em relação à cidade pesquisada.
    """
    ibge_clean = re.sub(r"\D", "", str(city_ibge or "3151206"))
    uf_code = ibge_clean[:2] if len(ibge_clean) >= 2 else "31"
    cache_key = (ibge_clean, round(float(tolerance), 3), int(max_peers))
    if cache_key in _IBGE_PEERS_CACHE:
        return _IBGE_PEERS_CACHE[cache_key]

    http = session or requests
    url = f"{IBGE_CENSO_2022_URL}?localidades=N6[N3[{uf_code}]]"
    cities = []
    source_label = "IBGE Censo 2022 (API oficial)"

    try:
        resp = http.get(url, headers={"Accept": "application/json", "User-Agent": DEFAULT_HEADERS["User-Agent"]}, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()
        series = (payload[0].get("resultados") or [{}])[0].get("series") or []
        for item in series:
            loc = item.get("localidade") or {}
            cid = re.sub(r"\D", "", str(loc.get("id") or ""))
            raw_name = _clean_text(loc.get("nome") or "")
            cname = raw_name.split(" - ")[0].strip() if " - " in raw_name else raw_name
            cuf = raw_name.split(" - ")[-1].strip() if " - " in raw_name else (city_uf or "")
            serie = item.get("serie") or {}
            pop_val = serie.get("2022")
            try:
                pop = int(float(pop_val))
            except (TypeError, ValueError):
                pop = 0
            if cid and cname and pop > 0:
                cities.append({"ibge": cid, "name": cname, "uf": cuf or city_uf, "pop": pop})
    except Exception:
        cities = [dict(c) for c in OFFLINE_MG_CITIES] if uf_code == "31" else []
        source_label = "IBGE Censo 2022 (referência local offline)"

    target = None
    norm_target_name = _norm(city_name)
    for c in cities:
        if c["ibge"] == ibge_clean or (norm_target_name and _norm(c["name"]) == norm_target_name):
            target = dict(c)
            break

    if target is None:
        fallback_pop = 55606 if ibge_clean == "3151206" else 50000
        target = {"ibge": ibge_clean, "name": city_name, "uf": city_uf, "pop": fallback_pop}

    target_pop = max(int(target.get("pop") or 0), 1)
    peers = []
    for c in cities:
        if c["ibge"] == target["ibge"]:
            continue
        diff_pct = (c["pop"] - target_pop) / float(target_pop)
        if abs(diff_pct) <= float(tolerance):
            peers.append({
                "ibge": c["ibge"],
                "name": c["name"],
                "uf": c.get("uf") or city_uf,
                "pop": c["pop"],
                "diff_pct": round(diff_pct * 100.0, 1),
            })

    peers.sort(key=lambda item: abs(item["pop"] - target_pop))
    peers = peers[:max_peers]

    result = {
        "ok": bool(cities),
        "source": source_label,
        "target": target,
        "peers": peers,
        "cities": cities,
    }
    if cities:
        _IBGE_PEERS_CACHE[cache_key] = result
    return result


def is_show_contract(object_text, supplier="", modality=""):
    """
    Identifica contratos cujo objeto trata de show artístico, apresentação musical
    ou atração artística, evitando falsos positivos de infraestrutura isolada.
    """
    obj_n = _norm(object_text)
    sup_n = _norm(supplier)
    mod_n = _norm(modality)
    if not obj_n:
        return False

    strong_phrases = (
        "show artistico",
        "shows artisticos",
        "show musical",
        "shows musicais",
        "apresentacao artistica",
        "apresentacoes artisticas",
        "apresentacao musical",
        "apresentacoes musicais",
        "atracao artistica",
        "atracao musical",
        "atracoes musicais",
        "cache artistico",
        "show de ",
        "show do ",
        "show da ",
        "show com ",
        "espetaculo musical",
        "contratação de show",
        "contratacao de show",
        "contratacao de artista",
        "contratacao de cantor",
        "contratacao de dupla",
        "contratacao de banda",
    )
    if any(p in obj_n for p in strong_phrases):
        return True

    # Infraestrutura pura sem menção a artista/banda/cantor/show musical
    infra_only = (
        "banheiro quimico",
        "seguranca desarmada",
        "brigadista",
        "ambulancia",
        "gerador",
        "gradil",
        "tenda",
        "sonorizacao",
        "iluminacao",
        "locacao de palco",
        "montagem de palco",
        "estrutura para evento",
        "buffet",
        "coffee break",
        "cobertura fotografica",
        "filmagem",
    )
    has_artist_cue = any(
        w in obj_n
        for w in ("cantor", "cantora", "dupla", "banda", "artista", "dj ", "musico", "trios eletricos")
    )
    if has_artist_cue and any(
        ctx in obj_n or ctx in mod_n or ctx in sup_n
        for ctx in ("show", "festa", "evento", "inexigibilidade", "carnaval", "reveillon", "natal", "produc", "shows", "entretenimento")
    ):
        return True

    if "show" in obj_n and not any(inf in obj_n for inf in infra_only):
        return True

    return False


def _strip_css_noise(text):
    t = re.sub(r"\b[a-z0-9_\-\.]*\.mat\b[^\{\n]{0,180}(?:\{[^}]*\})?", " ", str(text or ""), flags=re.I)
    t = re.sub(r"\{[^{}]{0,240}\}", " ", t)
    return _clean_text(t)


def _clean_artist_candidate(raw):
    txt = _clean_text(raw)
    # Remove trechos finais comuns que descrevem local, data ou evento
    txt = re.split(
        r"\s+(?:para|durante|conforme|mediante|promovido|integrante|pelo\s+per[ií]odo|no\s+dia|nos\s+dias|na\s+festa|no\s+evento|nas\s+festividades|no\s+carnaval|no\s+reveillon|no\s+natal|em\s+comemora|em\s+pirapora|no\s+munic[ií]pio|na\s+cidade|na\s+celebra|com\s+o\s+objetivo)(?=\s|$)",
        txt,
        maxsplit=1,
        flags=re.I,
    )[0]
    txt = re.sub(r"^(?:do|da|dos|das|de|o|a|os|as)\s+", "", txt, flags=re.I)
    txt = txt.strip(" -–—:;,.\"“”'")
    # Ignora fragmentos truncados, datas soltas ou termos jurídicos
    n = _norm(txt)
    bad_markers = (
        "nos termos",
        "inciso",
        "lei 14",
        "lei nº",
        "lei n.",
        "execucao do servico",
        "prefeitura de",
        "prefeitura municipal",
        "autorizacao para",
        "table.mat",
        "contratacao de empresa",
        "inexigibilidade de licitacao",
        "apresentacao artistica",
        "apresentacao musical",
        "show artistico",
    )
    bad_prefixes = (
        "no dia ",
        "nos dias ",
        "nas festividades",
        "durante ",
        "na festa ",
        "para as ",
        "para o ",
        "para realiza",
        "para a realiza",
        "para apresenta",
        "em comemoracao",
    )
    if any(b in n for b in bad_markers) or n.startswith(bad_prefixes):
        return ""
    if len(txt) > 65:
        txt = txt[:62].rsplit(" ", 1)[0].strip() + "..."
    return txt


def extract_artist_name(object_text, supplier="", strict=False):
    """Extrai o nome provável do artista/banda do objeto contratual."""
    raw = _strip_css_noise(object_text)
    if raw:
        focused = re.sub(
            r"contrata[cç][aã]o\s+direta,?\s*(?:por\s+inexigibilidade(?:\s+de\s+licita[cç][aã]o)?)?,?\s*(?:visando\s+[àa]\s+|para\s+)?",
            "",
            raw,
            flags=re.I,
        )
        focused = re.sub(r'(["”])(para\b)', r"\1 \2", focused, flags=re.I)
        patterns = [
            # Prioridade 1: menção explícita a cantor / dupla / banda / artista / DJ
            r"(?:cantor(?:a)?|dupla(?:\s+sertaneja)?|banda|grupo(?:\s+musical)?|artista|dj)\s+(?:d[oa]s?\s+|de\s+)?([\"“A-ZÀ-ÿ0-9][^,;\(\)\n]{2,65})",
            # Prioridade 2: contratação/show/apresentação + preposição obrigatória (evita "apresentação musical no dia...")
            r"(?:show\s+art[ií]stic[oa]|show\s+musical|apresenta[cç][aã]o\s+art[ií]stica|apresenta[cç][aã]o\s+musical|contrata[cç][aã]o\s+(?:art[ií]stica|musical)|atra[cç][aã]o\s+musical)(?:\s+nacional|\s+regional)?(?:\s*[-–—:]\s*|\s+)(?:d[oa]s?\s+|de\s+|com\s+)(?:o\s+|a\s+)?(?:cantor(?:a)?\s+|dupla(?:\s+sertaneja)?\s+|banda\s+|grupo(?:\s+musical)?\s+|artista\s+|dj\s+)?([A-ZÀ-ÿ0-9\"“'][^,;\(\)\n]{2,75})",
            # Prioridade 3: "show de/do/da/com <Artista>"
            r"\bshow\s+(?:d[oa]s?|de|com)\s+(?:o\s+|a\s+)?([A-ZÀ-ÿ0-9\"“'][^,;\(\)\n]{2,65})",
        ]
        for pat in patterns:
            for m in re.finditer(pat, focused, flags=re.I):
                cand = _clean_artist_candidate(m.group(1))
                if len(cand) >= 4 and _norm(cand) not in _STOPWORDS_ARTISTA:
                    return cand

    if strict:
        return ""
    sup = _clean_text(supplier)
    if sup:
        return sup[:60]
    return raw[:60] if raw else "Atração artística"


def _artist_tokens(text):
    tokens = []
    for tok in re.findall(r"[a-z0-9]+", _norm(text)):
        if len(tok) >= 3 and tok not in _STOPWORDS_ARTISTA:
            tokens.append(tok)
    return set(tokens)


def is_same_artist(artist_a, artist_b):
    """Verifica se duas descrições de artistas provavelmente se referem à mesma atração."""
    na = _norm(artist_a)
    nb = _norm(artist_b)
    if not na or not nb:
        return False
    if len(na) >= 5 and len(nb) >= 5 and (na in nb or nb in na):
        return True
    ta = _artist_tokens(na)
    tb = _artist_tokens(nb)
    if not ta or not tb:
        return False
    common = ta & tb
    if len(common) >= 2:
        return True
    if len(common) == 1 and len(ta) == 1 and len(tb) == 1 and len(next(iter(common))) >= 5:
        return True
    return False


def extract_local_shows(contracts, city_name="Pirapora", city_uf="MG", city_ibge="3151206", target_pop=55606):
    """Filtra contratos da base local que correspondem a shows artísticos e calcula custo per capita."""
    pop = max(int(target_pop or 1), 1)
    by_sig = {}
    seen_keys = set()

    for c in contracts or []:
        obj = _clean_text(c.get("object_text") or c.get("objeto"))
        sup = _clean_text(c.get("supplier") or c.get("credor"))
        mod = _clean_text(c.get("modality") or "")
        if not is_show_contract(obj, sup, mod):
            continue

        amt = _parse_brl_amount(c.get("amount"))
        if amt <= 0:
            continue

        rec_key = str(c.get("record_key") or _make_record_key(city_ibge, c.get("number"), sup, obj, amt))
        if rec_key in seen_keys:
            continue
        seen_keys.add(rec_key)

        artist = extract_artist_name(obj, sup)
        year = str(c.get("year") or _year_from_text(c.get("date_text")) or "")
        entry = {
            "record_key": rec_key,
            "origem": "local",
            "origem_label": "Município Base",
            "cidade": f"{city_name}/{city_uf}",
            "city_ibge": str(city_ibge),
            "populacao": pop,
            "ano": year,
            "date_text": _clean_text(c.get("date_text")),
            "artista": artist,
            "artista_busca": _artist_query_from_obj(obj),
            "fornecedor": sup or "Não informado",
            "cnpj": _clean_text(c.get("cnpj")),
            "modalidade": mod or "Não informada",
            "is_inexigibilidade": "inexigibilidade" in _norm(mod) or "inexigibilidade" in _norm(obj),
            "objeto": obj,
            "valor": round(amt, 2),
            "per_capita": round(amt / float(pop), 2),
            "fonte": _clean_text(c.get("source")) or "Portal Municipal / PNCP",
            "url": _clean_text(c.get("url")),
            "number": _clean_text(c.get("number")),
        }

        # Consolida duplicatas do mesmo fornecedor + valor + ano (ex.: linha truncada do portal + registro completo)
        dedup_sig = (_norm(sup)[:24], round(amt, 2), year)
        prev = by_sig.get(dedup_sig)
        if prev is None or len(obj) > len(prev.get("objeto") or ""):
            by_sig[dedup_sig] = entry

    shows = list(by_sig.values())
    shows.sort(key=lambda r: r["valor"], reverse=True)
    return shows


def load_local_shows_from_db(db_path, city_name="Pirapora", city_uf="MG", city_ibge="3151206", target_pop=55606):
    """Lê a tabela `contracts` do SQLite e extrai os shows artísticos locais."""
    if not db_path:
        return []
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT record_key, year, number, supplier, cnpj, modality, object_text,
                   date_text, amount, source, url
            FROM contracts
            ORDER BY amount DESC
            """
        ).fetchall()
        contracts = [dict(r) for r in rows]
    except sqlite3.Error:
        contracts = []
    finally:
        conn.close()
    return extract_local_shows(contracts, city_name=city_name, city_uf=city_uf, city_ibge=city_ibge, target_pop=target_pop)


# ============================================================
# COLETOR SIGPUB (DIÁRIOS OFICIAIS MUNICIPAIS) PARA CIDADES SIMILARES
# ============================================================

def parse_sigpub_entities(html):
    """Extrai o mapeamento de entidades disponíveis no <select name='busca_avancada[entidade]'>."""
    soup = BeautifulSoup(html or "", "html.parser")
    sel = soup.find("select", attrs={"name": "busca_avancada[entidade]"})
    if not sel:
        return []
    entities = []
    for opt in sel.find_all("option"):
        val = (opt.get("value") or "").strip()
        txt = _clean_text(opt.get_text(" ", strip=True))
        if val and txt:
            entities.append({"id": val, "label": txt, "norm": _norm(txt)})
    return entities


def _match_city_to_sigpub_entity(city_name, entities):
    cn = _norm(city_name)
    if not cn:
        return None
    exact_patterns = (
        f"prefeitura de {cn}",
        f"prefeitura municipal de {cn}",
        f"prefeitura de {cn}/mg",
        f"prefeitura municipal de {cn}/mg",
        f"municipio de {cn}",
    )
    for ent in entities:
        if ent["norm"] in exact_patterns:
            return ent
    for ent in entities:
        if "prefeitura" in ent["norm"] and ent["norm"].endswith(cn):
            return ent
    return None


def parse_sigpub_search_cards(html, base_url):
    """Extrai cards de matérias do SIGPub filtrando resultados relacionados a shows."""
    soup = BeautifulSoup(html or "", "html.parser")
    cards = soup.find_all("li", class_="materia-card")
    results = []
    seen_urls = set()

    for card in cards:
        for tag in card(["style", "script"]):
            tag.decompose()
        h2 = card.find("h2", class_="materia-card__titulo")
        link_el = h2.find("a", href=True) if h2 else None
        title = _clean_text(link_el.get_text(" ", strip=True) if link_el else (h2.get_text(" ", strip=True) if h2 else ""))
        href = link_el["href"].strip() if link_el else ""
        full_url = urljoin(base_url, href) if href else base_url

        organ_el = card.find("span", class_="materia-card__orgao")
        organ = _clean_text(organ_el.get_text(" ", strip=True) if organ_el else "")
        ent_el = card.find("span", class_="materia-card__entidade")
        entity = _clean_text(ent_el.get_text(" ", strip=True) if ent_el else "")

        exc_el = card.find("p", class_="materia-card__trecho")
        excerpt = _strip_css_noise(exc_el.get_text(" ", strip=True) if exc_el else "")

        date_val = ""
        dl = card.find("dl", class_="materia-card__dados")
        if dl:
            for dt, dd in zip(dl.find_all("dt"), dl.find_all("dd")):
                lbl = _norm(dt.get_text(" ", strip=True))
                if "circulacao" in lbl or "data" in lbl:
                    date_val = _clean_text(dd.get_text(" ", strip=True))

        combined = f"{title} {excerpt}"
        if not is_show_contract(combined, organ, "inexigibilidade"):
            continue
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)

        results.append({
            "title": title,
            "organ": organ,
            "entity": entity,
            "excerpt": excerpt,
            "date_text": date_val,
            "url": full_url,
        })
    return results


def parse_sigpub_matter_detail(html, card_meta=None):
    """
    Faz parsing de uma matéria completa do Diário Oficial (SIGPub / AMM-MG),
    removendo tags <style>/<script> para evitar poluição CSS e extraindo valor, CNPJ e artista.
    """
    card_meta = card_meta or {}
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["style", "script", "noscript"]):
        tag.decompose()

    container = (
        soup.find("div", class_=re.compile(r"materia__conteudo|materia-conteudo|texto-materia|conteudo-materia", re.I))
        or soup.find("article")
        or soup.body
        or soup
    )
    text = _strip_css_noise(container.get_text(" ", strip=True))

    # Extrair valor em R$ priorizando trechos de valor global / total / contrato
    amount = 0.0
    preferred_match = re.search(
        r"valor(?:\s+global|\s+total|\s+estimado|\s+do\s+contrato|\s+da\s+contrata[cç][aã]o)?\s*[:\-]?\s*R\$\s*([\d\.]+,\d{2})",
        text,
        flags=re.I,
    )
    if preferred_match:
        amount = _parse_brl_amount(preferred_match.group(1))
    else:
        all_vals = [_parse_brl_amount(m) for m in re.findall(r"R\$\s*([\d\.]+,\d{2})", text)]
        valid_vals = [v for v in all_vals if v >= 500.0]
        if valid_vals:
            amount = max(valid_vals)

    # CNPJs: normalmente o 1º é da Prefeitura (contratante) e o 2º é da produtora/contratada
    cnpjs = re.findall(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", text)
    supplier_cnpj = cnpjs[-1] if len(cnpjs) >= 2 else (cnpjs[0] if cnpjs else "")

    # Produtora / Contratada
    supplier = ""
    m_sup = re.search(
        r"(?:contratad[ao]|favorecid[ao]|empresa(?:\s+vencedora)?)\s*[:\-]\s*([^,;\n\(\)]{4,90}?)(?:\s*[-–]?\s*CNPJ|\s*,|\s*\.|\s+inscrit[ao])",
        text,
        flags=re.I,
    )
    if m_sup:
        supplier = _clean_text(m_sup.group(1))

    # Objeto completo: priorizar campo rotulado "Objeto:" até o próximo campo do extrato
    obj_text = ""
    m_obj = re.search(
        r"\bobjeto\s*[:\-]\s*(.{15,450}?)(?=\s*\b(?:valor(?:\s+total|\s+global|\s+estimado)?\s*[:\-]|contratad[ao]\s*[:\-]|dota[cç][aã]o|vig[eê]ncia\s*[:\-]|assinatura\s*[:\-]|fundament[oa]\s*[:\-]|recurso\s*[:\-])|$)",
        text,
        flags=re.I,
    )
    if m_obj:
        obj_text = _clean_text(m_obj.group(1)).rstrip(".; ")
    elif card_meta.get("excerpt"):
        obj_text = _strip_css_noise(card_meta["excerpt"])
    else:
        obj_text = text[:280]

    # Confirma se a matéria é realmente show artístico (e não apenas estrutura/resumo genérico)
    if not is_show_contract(f"{card_meta.get('title', '')} {obj_text} {text[:900]}", supplier, "inexigibilidade"):
        return None

    artist = extract_artist_name(obj_text, "")
    if (not artist or artist == obj_text[:60]) and text:
        artist = extract_artist_name(text[:1400], supplier)
    date_text = _clean_text(card_meta.get("date_text"))
    year = _year_from_text(date_text) or _year_from_text(card_meta.get("title")) or _year_from_text(text[:500])

    modality = "Inexigibilidade (Art. 74, II)" if "inexigibilidade" in _norm(text) else "Contratação Artística"

    return {
        "title": _clean_text(card_meta.get("title")),
        "artist": artist,
        "supplier": supplier or "Empresa artística (ver edital)",
        "cnpj": supplier_cnpj,
        "modality": modality,
        "object_text": obj_text,
        "amount": round(amount, 2),
        "date_text": date_text,
        "year": year,
        "url": _clean_text(card_meta.get("url")),
        "full_text": text[:9000],
    }


def fetch_peer_city_shows(
    peers,
    city_uf="MG",
    years_back=3,
    max_cities=8,
    max_details_per_city=5,
    session=None,
    timeout=12,
    progress_cb=None,
):
    """
    Consulta shows contratados em cidades similares via portal estadual do Diário Oficial (SIGPub).
    """
    base_url = SIGPUB_PORTALS.get((city_uf or "MG").upper())
    if not base_url or not peers:
        return {"ok": False, "portal": base_url or "", "records": [], "cities_checked": 0, "errors": ["Portal SIGPub indisponível para esta UF."]}

    pesquisar_url = f"{base_url}/pesquisar"
    http = session or requests.Session()
    errors = []
    records = []

    try:
        if progress_cb:
            progress_cb("Consultando índice de municípios no Diário Oficial...")
        r_idx = _get_with_retry(http, pesquisar_url, headers=DEFAULT_HEADERS, timeout=timeout)
        r_idx.raise_for_status()
        entities = parse_sigpub_entities(r_idx.text)
    except Exception as exc:
        return {"ok": False, "portal": base_url, "records": [], "cities_checked": 0, "errors": [f"Falha ao acessar Diário Oficial ({exc})."]}

    today = datetime.now().date()
    start_year = max(2023, today.year - int(years_back) + 1)
    start_str = f"{start_year}-01-01"
    end_str = today.strftime("%Y-%m-%d")

    matched_targets = []
    for p in peers:
        ent = _match_city_to_sigpub_entity(p.get("name"), entities)
        if ent:
            matched_targets.append((p, ent))
        if len(matched_targets) >= max_cities:
            break

    cities_checked = 0
    for idx_city, (peer, ent) in enumerate(matched_targets, start=1):
        cities_checked += 1
        if progress_cb:
            progress_cb(f"Consultando shows em {peer['name']}/{peer['uf']} ({idx_city}/{len(matched_targets)})...")
        try:
            time.sleep(0.3)
            r_search = _get_with_retry(
                http,
                pesquisar_url,
                params={
                    "busca_avancada[texto]": "show inexigibilidade",
                    "busca_avancada[entidade]": ent["id"],
                    "busca_avancada[dataInicio]": start_str,
                    "busca_avancada[dataFim]": end_str,
                    "busca_avancada[ordenacao]": "recente",
                    "busca_avancada[pagina]": "1",
                },
                headers=DEFAULT_HEADERS,
                timeout=timeout,
            )
            if r_search.status_code != 200:
                errors.append(f"{peer['name']}: HTTP {r_search.status_code}")
                continue

            cards = parse_sigpub_search_cards(r_search.text, base_url)
            seen_city_keys = set()
            details_fetched = 0
            for card in cards:
                if details_fetched >= max_details_per_city:
                    break
                time.sleep(0.2)
                try:
                    r_mat = _get_with_retry(http, card["url"], headers=DEFAULT_HEADERS, timeout=timeout)
                    if r_mat.status_code != 200:
                        continue
                    details_fetched += 1
                    parsed = parse_sigpub_matter_detail(r_mat.text, card)
                    if not parsed or parsed["amount"] <= 0:
                        continue

                    dedup_sig = (_norm(parsed["artist"]), round(parsed["amount"], 2), parsed["year"])
                    if dedup_sig in seen_city_keys:
                        continue
                    seen_city_keys.add(dedup_sig)

                    rec_key = _make_record_key(peer["ibge"], parsed["url"], parsed["artist"], parsed["amount"])
                    records.append({
                        "record_key": rec_key,
                        "peer_city": peer["name"],
                        "peer_uf": peer.get("uf") or city_uf,
                        "peer_ibge": peer["ibge"],
                        "peer_pop": int(peer["pop"]),
                        "year": parsed["year"],
                        "date_text": parsed["date_text"],
                        "artist": parsed["artist"],
                        "supplier": parsed["supplier"],
                        "cnpj": parsed["cnpj"],
                        "modality": parsed["modality"],
                        "object_text": parsed["object_text"],
                        "amount": parsed["amount"],
                        "source": f"Diário Oficial ({city_uf.upper()})",
                        "url": parsed["url"],
                    })
                except Exception:
                    continue
        except Exception as exc:
            errors.append(f"{peer['name']}: {exc}")

    return {
        "ok": True,
        "portal": base_url,
        "records": records,
        "cities_checked": cities_checked,
        "errors": errors,
    }


# ============================================================
# CACHE SQLITE LOCAL (peer_shows & peer_cities_meta)
# ============================================================

def init_peer_shows_table(db_path):
    """Garante a existência das tabelas de cache de shows em cidades similares."""
    if not db_path:
        return
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS peer_shows (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                record_key TEXT UNIQUE,
                target_city_ibge TEXT,
                peer_city TEXT,
                peer_uf TEXT,
                peer_ibge TEXT,
                peer_pop INTEGER,
                year TEXT,
                date_text TEXT,
                artist TEXT,
                supplier TEXT,
                cnpj TEXT,
                modality TEXT,
                object_text TEXT,
                amount REAL,
                source TEXT,
                url TEXT,
                fetched_at TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS peer_cities_meta (
                target_city_ibge TEXT PRIMARY KEY,
                target_city_name TEXT,
                target_uf TEXT,
                target_pop INTEGER,
                peers_json TEXT,
                portal_source TEXT,
                updated_at TEXT
            )
        """)
        conn.commit()
    finally:
        conn.close()


def save_peer_shows_cache(db_path, target_info, peers, peer_records, portal_source=""):
    """Grava no SQLite os metadados de perfil IBGE e os shows encontrados nas cidades similares."""
    if not db_path:
        return
    init_peer_shows_table(db_path)
    now_iso = datetime.now().isoformat(timespec="seconds")
    target_ibge = str((target_info or {}).get("ibge") or "3151206")

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO peer_cities_meta (
                target_city_ibge, target_city_name, target_uf, target_pop,
                peers_json, portal_source, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(target_city_ibge) DO UPDATE SET
                target_city_name=excluded.target_city_name,
                target_uf=excluded.target_uf,
                target_pop=excluded.target_pop,
                peers_json=excluded.peers_json,
                portal_source=excluded.portal_source,
                updated_at=excluded.updated_at
            """,
            (
                target_ibge,
                str((target_info or {}).get("name") or ""),
                str((target_info or {}).get("uf") or ""),
                int((target_info or {}).get("pop") or 0),
                json.dumps(peers or [], ensure_ascii=False),
                str(portal_source or ""),
                now_iso,
            ),
        )

        # Limpar cache antigo dessa cidade-alvo apenas quando há nova coleta consolidada
        conn.execute("DELETE FROM peer_shows WHERE target_city_ibge = ?", (target_ibge,))
        for rec in peer_records or []:
            conn.execute(
                """
                INSERT OR REPLACE INTO peer_shows (
                    record_key, target_city_ibge, peer_city, peer_uf, peer_ibge, peer_pop,
                    year, date_text, artist, supplier, cnpj, modality, object_text,
                    amount, source, url, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec["record_key"],
                    target_ibge,
                    rec["peer_city"],
                    rec["peer_uf"],
                    rec["peer_ibge"],
                    int(rec.get("peer_pop") or 0),
                    rec.get("year") or "",
                    rec.get("date_text") or "",
                    rec.get("artist") or "",
                    rec.get("supplier") or "",
                    rec.get("cnpj") or "",
                    rec.get("modality") or "",
                    rec.get("object_text") or "",
                    float(rec.get("amount") or 0.0),
                    rec.get("source") or "",
                    rec.get("url") or "",
                    now_iso,
                ),
            )
        conn.commit()
    finally:
        conn.close()


def load_peer_shows_cache(db_path, city_ibge="3151206"):
    """Carrega rapidamente os shows de cidades similares já salvos em cache no SQLite."""
    if not db_path:
        return {"target": None, "peers": [], "records": [], "updated_at": "", "portal_source": ""}
    init_peer_shows_table(db_path)
    ibge_clean = re.sub(r"\D", "", str(city_ibge or "3151206"))
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        meta_row = conn.execute(
            "SELECT * FROM peer_cities_meta WHERE target_city_ibge = ?",
            (ibge_clean,),
        ).fetchone()
        rows = conn.execute(
            """
            SELECT record_key, peer_city, peer_uf, peer_ibge, peer_pop, year, date_text,
                   artist, supplier, cnpj, modality, object_text, amount, source, url, fetched_at
            FROM peer_shows
            WHERE target_city_ibge = ?
            ORDER BY amount DESC
            """,
            (ibge_clean,),
        ).fetchall()

        target = None
        peers = []
        updated_at = ""
        portal_source = ""
        if meta_row:
            target = {
                "ibge": meta_row["target_city_ibge"],
                "name": meta_row["target_city_name"],
                "uf": meta_row["target_uf"],
                "pop": int(meta_row["target_pop"] or 0),
            }
            updated_at = meta_row["updated_at"] or ""
            portal_source = meta_row["portal_source"] or ""
            try:
                peers = json.loads(meta_row["peers_json"] or "[]")
            except Exception:
                peers = []

        records = [dict(r) for r in rows]
        return {
            "target": target,
            "peers": peers,
            "records": records,
            "updated_at": updated_at,
            "portal_source": portal_source,
        }
    finally:
        conn.close()


def refresh_peer_shows_cache(
    db_path,
    city_ibge="3151206",
    city_name="Pirapora",
    city_uf="MG",
    max_cities=8,
    max_details_per_city=5,
    max_artists=14,
    progress_cb=None,
):
    """
    Atualiza ao vivo: (1) perfil IBGE; (2) shows recentes de cidades similares;
    (3) busca de CADA artista contratado pela cidade-base em todos os municípios do estado.
    """
    if progress_cb:
        progress_cb(f"Identificando municípios similares a {city_name}/{city_uf} no IBGE...")
    ibge_res = fetch_ibge_peer_cities(city_ibge=city_ibge, city_name=city_name, city_uf=city_uf)
    target = ibge_res["target"]
    peers = ibge_res["peers"]
    uf = target.get("uf") or city_uf

    fetch_res = fetch_peer_city_shows(
        peers=peers,
        city_uf=uf,
        max_cities=max_cities,
        max_details_per_city=max_details_per_city,
        progress_cb=progress_cb,
    )
    records = list(fetch_res.get("records") or [])
    errors = list(fetch_res.get("errors") or [])

    # Busca dirigida: mesmo artista contratado em outras cidades do estado
    try:
        local_shows = load_local_shows_from_db(
            db_path, city_name=city_name, city_uf=city_uf, city_ibge=city_ibge,
            target_pop=int(target.get("pop") or 55606),
        )
        artists = top_local_artists(local_shows, limit=max_artists)
        cities_by_norm = {_norm(c["name"]): c for c in (ibge_res.get("cities") or [])}
        art_res = fetch_same_artist_shows(
            artists,
            cities_by_norm,
            city_uf=uf,
            target_ibge=str(target.get("ibge") or city_ibge),
            progress_cb=progress_cb,
        )
        errors.extend(art_res.get("errors") or [])
        by_url = {r["url"]: r for r in records if r.get("url")}
        for r in art_res.get("records") or []:
            by_url[r["url"]] = r  # registro dirigido (nome canônico do artista) prevalece
        records = list(by_url.values()) + [r for r in records if not r.get("url")]
        fetch_res["artist_search"] = {"artists": [a["name"] for a in artists], "records": len(art_res.get("records") or [])}
    except Exception as exc:
        errors.append(f"Busca por artista: {exc}")

    fetch_res["records"] = records
    fetch_res["errors"] = errors
    if db_path and (fetch_res.get("ok") or records):
        save_peer_shows_cache(
            db_path=db_path,
            target_info=target,
            peers=peers,
            peer_records=records,
            portal_source=fetch_res.get("portal") or ibge_res.get("source") or "",
        )
    return build_shows_comparison_report(
        db_path=db_path,
        city_ibge=city_ibge,
        city_name=city_name,
        city_uf=city_uf,
        fetch_status=fetch_res,
    )


# ============================================================
# ANÁLISE COMPARATIVA E GERAÇÃO DE SINAIS EXPLICÁVEIS
# ============================================================

def _normalize_peer_rows(peer_shows):
    out = []
    for p in peer_shows or []:
        amt = float(p.get("amount") or p.get("valor") or 0.0)
        pop = max(int(p.get("peer_pop") or p.get("populacao") or 1), 1)
        city = _clean_text(p.get("peer_city") or p.get("cidade") or "")
        uf = _clean_text(p.get("peer_uf") or "")
        city_label = f"{city}/{uf}" if uf and "/" not in city else city
        out.append({
            "record_key": str(p.get("record_key") or ""),
            "origem": "similar",
            "origem_label": "Cidade Similar",
            "cidade": city_label,
            "city_ibge": str(p.get("peer_ibge") or ""),
            "populacao": pop,
            "ano": _clean_text(p.get("year") or p.get("ano")),
            "date_text": _clean_text(p.get("date_text")),
            "artista": _clean_text(p.get("artist") or p.get("artista")),
            "fornecedor": _clean_text(p.get("supplier") or p.get("fornecedor")),
            "cnpj": _clean_text(p.get("cnpj")),
            "modalidade": _clean_text(p.get("modality") or p.get("modalidade")),
            "is_inexigibilidade": True,
            "objeto": _clean_text(p.get("object_text") or p.get("objeto")),
            "valor": round(amt, 2),
            "per_capita": round(amt / float(pop), 2),
            "fonte": _clean_text(p.get("source") or p.get("fonte")) or "Diário Oficial",
            "url": _clean_text(p.get("url")),
            "comparativo": "Referência em município similar",
        })
    return out


def analyze_shows_vs_peers(local_shows, peer_shows, target_pop=55606):
    """
    Compara os shows do município pesquisado contra shows coletados de municípios similares.
    Retorna estatísticas agregadas e anota cada show local com seu sinal comparativo.
    """
    pop = max(int(target_pop or 1), 1)
    norm_peers = _normalize_peer_rows(peer_shows)
    peer_vals = [r["valor"] for r in norm_peers if r["valor"] > 0]

    peer_avg = round(statistics.mean(peer_vals), 2) if peer_vals else 0.0
    peer_median = round(statistics.median(peer_vals), 2) if peer_vals else 0.0
    peer_max = round(max(peer_vals), 2) if peer_vals else 0.0
    peer_cities_with_shows = len({r["cidade"] for r in norm_peers if r["cidade"]})

    # Média do gasto per capita por show em cidades similares
    peer_pc_vals = [r["per_capita"] for r in norm_peers if r["valor"] > 0 and r["populacao"] > 0]
    peer_avg_per_capita = round(statistics.mean(peer_pc_vals), 2) if peer_pc_vals else 0.0

    local_vals = [float(r.get("valor") or 0.0) for r in local_shows or [] if float(r.get("valor") or 0.0) > 0]
    local_total = round(sum(local_vals), 2)
    local_avg = round(statistics.mean(local_vals), 2) if local_vals else 0.0
    local_median = round(statistics.median(local_vals), 2) if local_vals else 0.0
    local_total_per_capita = round(local_total / float(pop), 2)

    annotated_local = []
    same_artist_hits = 0
    above_median_hits = 0

    for sh in local_shows or []:
        row = dict(sh)
        val = float(row.get("valor") or 0.0)
        artist = row.get("artista") or ""
        pc = round(val / float(pop), 2)
        row["per_capita"] = pc

        artist_key = row.get("artista_busca") or artist
        matches = [p for p in norm_peers if p["valor"] > 0 and is_same_artist(artist_key, p["artista"])]
        row["same_artist_matches"] = matches

        if matches:
            peer_ref = min(matches, key=lambda x: x["valor"])
            diff_ratio = ((val - peer_ref["valor"]) / peer_ref["valor"]) * 100.0 if peer_ref["valor"] > 0 else 0.0
            if diff_ratio >= 25.0:
                same_artist_hits += 1
                row["comparativo"] = f"Mesmo artista +{diff_ratio:.0f}% vs {peer_ref['cidade']} ({_fmt_brl(peer_ref['valor'])})"
                row["severity"] = "high"
            elif diff_ratio <= -20.0:
                row["comparativo"] = f"Mesmo artista {diff_ratio:.0f}% vs {peer_ref['cidade']} ({_fmt_brl(peer_ref['valor'])})"
                row["severity"] = "normal"
            else:
                row["comparativo"] = f"Mesmo artista próximo a {peer_ref['cidade']} ({_fmt_brl(peer_ref['valor'])})"
                row["severity"] = "normal"
        elif peer_median > 0 and val >= max(150000.0, peer_median * 2.5):
            above_median_hits += 1
            mult = val / peer_median
            row["comparativo"] = f"{mult:.1f}x acima da mediana similar ({_fmt_brl(peer_median)})"
            row["severity"] = "high" if mult >= 4.0 else "medium"
        elif pc >= 4.0 and val >= 200000.0:
            row["comparativo"] = f"Cachê elevado para o porte ({_fmt_brl(pc)}/hab.)"
            row["severity"] = "medium"
        else:
            row["comparativo"] = "Dentro da faixa observada" if peer_median > 0 else "Aguardando coleta de similares"
            row["severity"] = "normal"

        annotated_local.append(row)

    summary = {
        "local_count": len(annotated_local),
        "local_total": local_total,
        "local_avg": local_avg,
        "local_median": local_median,
        "local_per_capita": local_total_per_capita,
        "peer_shows_count": len(norm_peers),
        "peer_cities_with_shows": peer_cities_with_shows,
        "peer_avg": peer_avg,
        "peer_median": peer_median,
        "peer_max": peer_max,
        "peer_avg_per_capita": peer_avg_per_capita,
        "same_artist_hits": same_artist_hits,
        "above_median_hits": above_median_hits,
    }
    return {"summary": summary, "local_shows": annotated_local, "peer_shows": norm_peers}


def generate_show_peer_alerts(
    contracts,
    peer_shows=None,
    city_name="Pirapora",
    city_uf="MG",
    city_ibge="3151206",
    target_pop=55606,
):
    """
    Gera alertas explicáveis para shows artísticos cujo cachê ou custo per capita
    se destaca frente a municípios com perfil populacional semelhante.
    """
    local_shows = extract_local_shows(
        contracts,
        city_name=city_name,
        city_uf=city_uf,
        city_ibge=city_ibge,
        target_pop=target_pop,
    )
    if not local_shows:
        return []

    analysis = analyze_shows_vs_peers(local_shows, peer_shows or [], target_pop=target_pop)
    summary = analysis["summary"]
    peer_median = summary["peer_median"]
    alerts = []
    emitted_count = 0

    for sh in analysis["local_shows"]:
        if emitted_count >= 10:
            break
        val = sh["valor"]
        pc = sh["per_capita"]
        matches = sh.get("same_artist_matches") or []

        if matches:
            ref = min(matches, key=lambda x: x["valor"])
            if ref["valor"] > 0 and val >= ref["valor"] * 1.25:
                diff_pct = ((val - ref["valor"]) / ref["valor"]) * 100.0
                alerts.append({
                    "level": "Conferência prioritária",
                    "alert_type": "Show artístico acima de cidade similar",
                    "entity": sh["artista"],
                    "rule": f"Cachê em {city_name}/{city_uf} ({_fmt_brl(val)}) superou em {diff_pct:.0f}% o valor encontrado em {ref['cidade']} ({_fmt_brl(ref['valor'])}).",
                    "reason": (
                        f"Na contratação do artista/evento '{sh['artista']}' (fornecedor {sh['fornecedor']}), "
                        f"{city_name}/{city_uf} ({_fmt_int(sh['populacao'])} hab.) desembolsou {_fmt_brl(val)} "
                        f"({_fmt_brl(pc)} por habitante), enquanto {ref['cidade']} ({_fmt_int(ref['populacao'])} hab.) "
                        f"registrou {_fmt_brl(ref['valor'])} ({_fmt_brl(ref['per_capita'])} por habitante)."
                    ),
                    "evidence": (
                        f"Contrato local {sh.get('number') or 'S/N'} ({sh.get('ano') or 'S/D'}) — {sh['modalidade']} | "
                        f"Referência similar: {ref['cidade']} ({ref.get('ano') or 'S/D'}) em {ref.get('url') or ref['fonte']}."
                    ),
                    "limitations": (
                        "Valores de shows podem variar por data (alta temporada/carnaval/réveillon), inclusão de estrutura de palco/som "
                        "ou logística de deslocamento. Conferir a justificativa de preço exigida pelo Art. 74, II e Art. 23, § 4º da Lei 14.133/2021."
                    ),
                    "url": sh.get("url") or ref.get("url") or "",
                })
                emitted_count += 1
                continue

        if peer_median > 0 and val >= max(150000.0, peer_median * 2.5):
            mult = val / peer_median
            alerts.append({
                "level": "Conferência prioritária" if mult >= 4.0 else "Atenção",
                "alert_type": "Cachê de show muito acima de cidades similares",
                "entity": sh["artista"],
                "rule": f"Cachê de {_fmt_brl(val)} equivale a {mult:.1f}x a mediana dos shows apurados em cidades similares ({_fmt_brl(peer_median)}).",
                "reason": (
                    f"Contratação de '{sh['artista']}' ({sh['fornecedor']}) por {_fmt_brl(val)} representa {_fmt_brl(pc)}/habitante em {city_name}/{city_uf}. "
                    f"Nas {summary['peer_cities_with_shows']} cidades similares consultadas com registros de shows, a mediana por apresentação foi de {_fmt_brl(peer_median)}."
                ),
                "evidence": (
                    f"Contrato {sh.get('number') or 'S/N'} ({sh.get('ano') or 'S/D'}) — {sh['modalidade']} | "
                    f"Objeto: {sh['objeto'][:180]} | Fonte: {sh['fonte']}."
                ),
                "limitations": (
                    "A comparação utiliza a mediana de shows localizados nos diários oficiais das cidades similares (incluindo artistas regionais e nacionais). "
                    "Recomenda-se verificar notas fiscais anteriores do mesmo artista para validar o preço (Art. 23, § 4º da Lei 14.133/2021)."
                ),
                "url": sh.get("url") or "",
            })
            emitted_count += 1
        elif peer_median == 0 and val >= 250000.0 and pc >= 4.0:
            alerts.append({
                "level": "Atenção",
                "alert_type": "Show artístico de alto custo per capita",
                "entity": sh["artista"],
                "rule": f"Show de {_fmt_brl(val)} equivale a {_fmt_brl(pc)} por habitante em {city_name}/{city_uf}.",
                "reason": (
                    f"A apresentação '{sh['artista']}' ({sh['fornecedor']}) atingiu {_fmt_brl(val)} ({_fmt_brl(pc)}/hab. para {_fmt_int(sh['populacao'])} moradores). "
                    "Clique em 'Consultar Cidades Similares' na aba Shows & Cidades Similares para confrontar este cachê com diários oficiais de municípios de mesmo porte."
                ),
                "evidence": (
                    f"Contrato {sh.get('number') or 'S/N'} ({sh.get('ano') or 'S/D'}) — {sh['modalidade']} | Objeto: {sh['objeto'][:180]}."
                ),
                "limitations": (
                    "Sinal calculado com base no valor contratado e população oficial do Censo 2022 (IBGE). Conferir origem do recurso (Tesouro Municipal ou Emenda Pix)."
                ),
                "url": sh.get("url") or "",
            })
            emitted_count += 1

    # Resumo consolidado do gasto total em shows per capita
    if summary["local_count"] >= 3 and summary["local_total"] >= 500000.0:
        peer_pc_info = (
            f" enquanto a média individual em cidades similares ficou em {_fmt_brl(summary['peer_avg_per_capita'])}/hab. por show."
            if summary["peer_avg_per_capita"] > 0
            else "."
        )
        alerts.append({
            "level": "Conferência prioritária" if summary["local_per_capita"] >= 50.0 else "Atenção",
            "alert_type": "Gasto acumulado com shows artísticos",
            "entity": f"Shows e Eventos — {city_name}/{city_uf}",
            "rule": f"{summary['local_count']} contratos de shows somam {_fmt_brl(summary['local_total'])} ({_fmt_brl(summary['local_per_capita'])} por habitante).",
            "reason": (
                f"Foram identificados {summary['local_count']} contratos de shows e atrações artísticas na base local de {city_name}/{city_uf}, "
                f"totalizando {_fmt_brl(summary['local_total'])} ({_fmt_brl(summary['local_per_capita'])} por morador para {_fmt_int(target_pop)} habitantes){peer_pc_info}"
            ),
            "evidence": (
                f"Maior contratação: {analysis['local_shows'][0]['artista']} ({_fmt_brl(analysis['local_shows'][0]['valor'])}) | "
                f"Mediana local: {_fmt_brl(summary['local_median'])} | Amostra de similares: {summary['peer_shows_count']} registros."
            ),
            "limitations": (
                "Inclui shows contratados em diferentes exercícios financeiros presentes na base local e pode englobar parte da estrutura artística quando prevista no mesmo contrato. "
                "Verificar empenho a empenho a fonte de recursos (recursos livres, convênios estaduais/federais ou Emendas Pix)."
            ),
            "url": analysis["local_shows"][0].get("url") or "",
        })

    return alerts


def build_shows_comparison_report(
    db_path,
    city_ibge="3151206",
    city_name="Pirapora",
    city_uf="MG",
    fetch_status=None,
):
    """
    Constrói o relatório completo (JSON/dicionário) combinando shows locais + shows em cidades similares
    para consumo pela aba Desktop e pelo Portal Web (`/api/shows-comparativo`).
    """
    cache = load_peer_shows_cache(db_path, city_ibge=city_ibge)
    target = cache.get("target")
    peers = cache.get("peers") or []

    if not target or not peers:
        # Carrega perfil IBGE (usa cache em memória ou fallback offline rápido sem travar UI)
        ibge_res = fetch_ibge_peer_cities(city_ibge=city_ibge, city_name=city_name, city_uf=city_uf, timeout=6)
        target = ibge_res["target"]
        peers = ibge_res["peers"]

    target_pop = int((target or {}).get("pop") or 55606)
    local_shows = load_local_shows_from_db(
        db_path,
        city_name=city_name,
        city_uf=city_uf,
        city_ibge=city_ibge,
        target_pop=target_pop,
    )
    analysis = analyze_shows_vs_peers(local_shows, cache.get("records") or [], target_pop=target_pop)

    artist_rows = build_artist_comparison(
        analysis["local_shows"], analysis["peer_shows"], city_name=city_name
    )
    analysis["summary"].update({
        "artists_compared": len({r["artista"] for r in artist_rows}),
        "artist_matches": len(artist_rows),
        "paid_more_here": sum(1 for r in artist_rows if r["diff_valor"] > 0),
        "paid_less_here": sum(1 for r in artist_rows if r["diff_valor"] < 0),
    })

    combined = []
    for row in analysis["local_shows"]:
        item = dict(row)
        item["per_capita_fmt"] = _fmt_brl(item["per_capita"])
        item.pop("same_artist_matches", None)
        combined.append(item)
    for row in analysis["peer_shows"]:
        item = dict(row)
        item["per_capita_fmt"] = _fmt_brl(item["per_capita"])
        combined.append(item)

    return {
        "ok": True,
        "target": target,
        "peers": peers,
        "summary": analysis["summary"],
        "artist_comparison": artist_rows,
        "updated_at": cache.get("updated_at") or "",
        "portal_source": cache.get("portal_source") or SIGPUB_PORTALS.get((city_uf or "MG").upper(), ""),
        "fetch_status": fetch_status or {},
        "items": combined,
    }


# ============================================================
# BUSCA DIRIGIDA: MESMO ARTISTA EM OUTRAS CIDADES
# ============================================================

def _artist_query_from_obj(obj):
    """Nome do artista adequado para busca textual (vazio quando não confiável)."""
    nm = extract_artist_name(obj or "", "", strict=True)
    if not nm:
        return ""
    nm = re.sub(r"\s+(?:e|&)\s+banda\b.*$", "", nm, flags=re.I).strip()
    nm = re.sub(r"^(?:banda|dupla|grupo|cantor|cantora)\s+", "", nm, flags=re.I).strip()
    toks = _artist_tokens(nm)
    if not toks:
        return ""
    if len(toks) == 1 and len(next(iter(toks))) < 5:
        return ""
    if "..." in nm or len(nm) < 4:
        return ""
    return nm


def top_local_artists(local_shows, limit=14):
    """Artistas distintos da cidade-base, do maior cachê para o menor."""
    seen = set()
    out = []
    for sh in sorted(local_shows or [], key=lambda r: r.get("valor") or 0, reverse=True):
        name = sh.get("artista_busca") or _artist_query_from_obj(sh.get("objeto"))
        if not name:
            continue
        key = " ".join(sorted(_artist_tokens(name)))
        if not key or key in seen:
            continue
        seen.add(key)
        out.append({"name": name, "local_value": sh.get("valor") or 0.0})
        if len(out) >= limit:
            break
    return out


def _fold(text):
    """Minúsculas sem acentos, preservando posições (sem colapsar espaços)."""
    n = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(ch for ch in n if not unicodedata.combining(ch)).lower()


def _artist_phrase_regex(artist_name):
    toks = [t for t in re.findall(r"[a-z0-9]+", _fold(artist_name))
            if (len(t) >= 2 and t not in _STOPWORDS_ARTISTA) or t == "dj"]
    toks = [t for t in toks if t not in {"o", "a"}]
    if len(toks) > 2 and toks[0] == "dj":
        toks = toks[1:]
    if not toks:
        return None
    glue = r"(?:\W+(?:e|o|a|de|da|do|and))?\W+"
    return re.compile(r"\b" + glue.join(re.escape(t) for t in toks) + r"\b")


def _card_matches_artist(text, artist_name):
    """O nome completo do artista aparece como frase contígua (evita nome em rua/empresa)."""
    rx = _artist_phrase_regex(artist_name)
    return bool(rx and rx.search(_fold(text)))


def _card_loose_match(text, artist_name):
    """Pré-filtro barato: todas as palavras do artista aparecem no trecho do card."""
    words = set(re.findall(r"[a-z0-9]+", _fold(text)))
    toks = [t for t in re.findall(r"[a-z0-9]+", _fold(artist_name))
            if len(t) >= 3 and t not in _STOPWORDS_ARTISTA]
    return bool(toks) and all(t in words for t in toks)


def _amount_for_artist(full_text, artist_name, default_amount):
    """
    Em extratos com várias atrações (tabela de itens), usa o valor da linha do artista.
    Se houver vários valores e nenhum próximo ao nome, devolve 0 (ambíguo -> descartado).
    """
    folded = _fold(full_text)
    values = {_parse_brl_amount(v) for v in re.findall(r"R\$\s*([\d\.]+,\d{2})", full_text or "")}
    values.discard(0.0)
    if len(values) <= 1:
        return default_amount
    rx = _artist_phrase_regex(artist_name)
    m = rx.search(folded) if rx else None
    if m:
        seg = full_text[m.end(): m.end() + 260]
        near = re.search(r"R\$\s*([\d\.]+,\d{2})", seg)
        if near:
            return _parse_brl_amount(near.group(1))
    return 0.0


def _entity_to_city(entity):
    m = re.match(r"^(?:prefeitura|munic[ií]pio)\s+(?:municipal\s+)?de\s+(.+)$", _clean_text(entity), flags=re.I)
    return _clean_text(m.group(1)) if m else ""


def _get_with_retry(http, url, retries=3, base_wait=2.5, **kwargs):
    """GET com espera progressiva quando o portal limita a taxa (HTTP 429/503)."""
    resp = None
    for attempt in range(retries + 1):
        resp = http.get(url, **kwargs)
        if resp.status_code not in (429, 503):
            return resp
        time.sleep(base_wait * (attempt + 1))
    return resp


def fetch_same_artist_shows(
    artists,
    cities_by_norm,
    city_uf="MG",
    target_ibge="3151206",
    years_start=2021,
    max_details_per_artist=8,
    session=None,
    timeout=12,
    progress_cb=None,
):
    """
    Para cada artista contratado pela cidade-base, pesquisa no Diário Oficial estadual (todas as cidades)
    e coleta valor, data e link das contratações do MESMO artista em outros municípios.
    """
    base_url = SIGPUB_PORTALS.get((city_uf or "MG").upper())
    if not base_url or not artists:
        return {"records": [], "errors": []}
    http = session or requests.Session()
    pesquisar_url = f"{base_url}/pesquisar"
    end_str = datetime.now().date().strftime("%Y-%m-%d")
    records, errors, seen = [], [], set()

    for i, art in enumerate(artists, start=1):
        name = art["name"]
        if progress_cb:
            progress_cb(f"Procurando '{name}' em outras cidades ({i}/{len(artists)})...")
        try:
            time.sleep(0.35)
            r = _get_with_retry(
                http,
                pesquisar_url,
                params={
                    "busca_avancada[texto]": f"{name} show inexigibilidade",
                    "busca_avancada[dataInicio]": f"{years_start}-01-01",
                    "busca_avancada[dataFim]": end_str,
                    "busca_avancada[ordenacao]": "relevancia",
                    "busca_avancada[pagina]": "1",
                },
                headers=DEFAULT_HEADERS,
                timeout=timeout,
            )
            if r.status_code != 200:
                errors.append(f"{name}: HTTP {r.status_code}")
                continue
            cards = parse_sigpub_search_cards(r.text, base_url)
        except Exception as exc:
            errors.append(f"{name}: {exc}")
            continue

        fetched = 0
        for card in cards:
            if fetched >= max_details_per_artist:
                break
            city_name = _entity_to_city(card.get("entity"))
            city = cities_by_norm.get(_norm(city_name)) if city_name else None
            if not city or str(city["ibge"]) == str(target_ibge):
                continue
            if not _card_loose_match(f"{card.get('title', '')} {card.get('excerpt', '')}", name):
                continue
            try:
                time.sleep(0.2)
                rm = _get_with_retry(http, card["url"], headers=DEFAULT_HEADERS, timeout=timeout)
                if rm.status_code != 200:
                    continue
                fetched += 1
                parsed = parse_sigpub_matter_detail(rm.text, card)
                if not parsed or parsed["amount"] <= 0:
                    continue
                if not _card_matches_artist(f"{parsed['object_text']} {card.get('excerpt', '')} {parsed.get('full_text', '')}", name):
                    continue
                parsed["amount"] = _amount_for_artist(parsed.get("full_text", ""), name, parsed["amount"])
                if parsed["amount"] <= 0:
                    continue
                sig = (city["ibge"], _norm(name), round(parsed["amount"], 2), parsed["year"])
                if sig in seen:
                    continue
                seen.add(sig)
                records.append({
                    "record_key": _make_record_key(city["ibge"], parsed["url"], name, parsed["amount"]),
                    "peer_city": city["name"],
                    "peer_uf": city.get("uf") or city_uf,
                    "peer_ibge": city["ibge"],
                    "peer_pop": int(city["pop"]),
                    "year": parsed["year"],
                    "date_text": parsed["date_text"],
                    "artist": name,
                    "supplier": parsed["supplier"],
                    "cnpj": parsed["cnpj"],
                    "modality": parsed["modality"],
                    "object_text": parsed["object_text"],
                    "amount": parsed["amount"],
                    "source": f"Diário Oficial ({(city_uf or 'MG').upper()})",
                    "url": parsed["url"],
                })
            except Exception:
                continue
    return {"records": records, "errors": errors}


def build_artist_comparison(local_shows, peer_rows, city_name="Pirapora"):
    """Cruza cada show local com o MESMO artista contratado em outras cidades (valor e diferença)."""
    rows = []
    for sh in local_shows or []:
        val = float(sh.get("valor") or 0.0)
        if val <= 0:
            continue
        key = sh.get("artista_busca") or sh.get("artista") or ""
        for p in peer_rows or []:
            pv = float(p.get("valor") or 0.0)
            if pv <= 0 or not is_same_artist(key, p.get("artista")):
                continue
            diff = val - pv
            pct = diff / pv * 100.0
            if diff > 0:
                verdict = f"{city_name} pagou {pct:.0f}% a mais ({_fmt_brl(diff)})"
            elif diff < 0:
                verdict = f"{city_name} pagou {abs(pct):.0f}% a menos ({_fmt_brl(abs(diff))})"
            else:
                verdict = "Mesmo valor"
            rows.append({
                "artista": p.get("artista") or key,
                "ano_local": sh.get("ano") or "",
                "valor_local": round(val, 2),
                "per_capita_local": round(float(sh.get("per_capita") or 0.0), 2),
                "cidade": p.get("cidade") or "",
                "populacao": p.get("populacao") or 0,
                "ano_cidade": p.get("ano") or "",
                "valor_cidade": round(pv, 2),
                "per_capita_cidade": round(float(p.get("per_capita") or 0.0), 2),
                "diff_valor": round(diff, 2),
                "diff_pct": round(pct, 1),
                "veredito": verdict,
                "fornecedor": p.get("fornecedor") or "",
                "cnpj": p.get("cnpj") or "",
                "modalidade": p.get("modalidade") or "",
                "objeto": p.get("objeto") or "",
                "fonte": p.get("fonte") or "",
                "url": p.get("url") or "",
                "date_text": p.get("date_text") or "",
            })
    rows.sort(key=lambda r: abs(r["diff_pct"]), reverse=True)
    return rows
