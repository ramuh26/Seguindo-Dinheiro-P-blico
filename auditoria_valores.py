# -*- coding: utf-8 -*-
"""
Módulo de Conferência de Valores Contratuais (Outliers & Limites Legais)
e Consulta ao Impostômetro Municipal (impostometro.com.br).

Referências normativas utilizadas nos sinais:
- Lei Federal nº 14.133/2021 (Art. 23: pesquisa de preços; Art. 75: dispensa por valor)
- Decreto Federal nº 12.807/2025 (atualização anual dos valores da Lei 14.133/2021):
  * Art. 75, I (obras e serviços de engenharia): R$ 130.984,20
  * Art. 75, II (outros serviços e compras): R$ 65.492,11
"""

import math
import statistics
import time
import unicodedata
from collections import defaultdict
from datetime import datetime
from urllib.parse import quote

import requests

# Limites vigentes da Lei 14.133/2021 atualizados pelo Decreto nº 12.807/2025
DISPENSA_LIMITE_OBRAS_ENG = 130984.20
DISPENSA_LIMITE_OUTROS = 65492.11

# Parâmetros estatísticos para sinalização de valor muito acima da média
MIN_AMOSTRA_COMPARACAO = 4
FATOR_ACIMA_MEDIA = 3.0
FATOR_ACIMA_MEDIANA = 3.0
VALOR_MINIMO_SINAL_OUTLIER = 50000.0

_IMPOSTOMETRO_CACHE = {}
_IMPOSTOMETRO_CIDADES_CACHE = {}


def _norm(text):
    if not text:
        return ""
    s = unicodedata.normalize("NFKD", str(text))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return " ".join(s.lower().split())


def _fmt_brl(val):
    if val is None:
        return "Não informado"
    try:
        v = float(val)
    except (TypeError, ValueError):
        return "Não informado"
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def classify_contract_category(object_text):
    """Agrupa objetos contratuais em famílias comparáveis para cálculo de média."""
    obj = _norm(object_text)
    if not obj:
        return "Geral"

    rules = [
        ("Obras e Engenharia", ("obra", "paviment", "asfalt", "reforma", "construcao", "engenharia", "drenagem", "calcam")),
        ("Saúde e Medicamentos", ("medicamento", "hospital", "saude", "exame", "clinica", "odontolog", "insumo hospitalar", "farmac")),
        ("Combustíveis e Lubrificantes", ("combustivel", "gasolina", "diesel", "etanol", "lubrificante", "abastecimento")),
        ("Veículos e Manutenção", ("veiculo", "automotor", "pecas", "oficina", "pneu", "manutencao de frota")),
        ("Alimentação e Merenda", ("aliment", "merenda", "genero alimenticio", "refeicao", "cesta basica", "hortifruti")),
        ("Tecnologia e Software", ("software", "sistema", "licenca de uso", "informatica", "ti ", "processamento de dados", "hospedagem")),
        ("Publicidade e Comunicação", ("publicidade", "propaganda", "midia", "divulgacao", "comunicacao")),
        ("Locação de Imóveis e Estruturas", ("locacao de imovel", "aluguel de imovel", "palco", "tenda", "sonorizacao", "evento")),
        ("Limpeza e Conservação", ("limpeza", "conservacao", "capina", "roçada", "rocada", "coleta de lixo", "residuo")),
    ]
    for label, keywords in rules:
        if any(k in obj for k in keywords):
            return label
    return "Outros Serviços e Compras"


def _norm_modality(modality_text):
    m = _norm(modality_text)
    if "pregao" in m:
        return "Pregão"
    if "dispensa" in m:
        return "Dispensa"
    if "inexigibilidade" in m:
        return "Inexigibilidade"
    if "concorrencia" in m:
        return "Concorrência"
    if "tomada" in m:
        return "Tomada de Preços"
    if "convite" in m:
        return "Convite"
    return "Outra Modalidade"


def analyze_contract_price_outliers(contracts):
    """
    Analisa contratos com valor conhecido (> 0) para identificar:
    1) Contratos com valor muito acima da média e da mediana do grupo comparável;
    2) Dispensas de licitação em valor superior ao teto legal do Art. 75 (Decreto 12.807/2025).
    """
    alerts = []
    valid = []
    for c in contracts or []:
        amt = c.get("amount")
        try:
            amt_f = float(amt) if amt is not None else 0.0
        except (TypeError, ValueError):
            amt_f = 0.0
        if amt_f > 0:
            item = dict(c)
            item["_amt"] = amt_f
            item["_cat"] = classify_contract_category(c.get("object_text", ""))
            item["_mod"] = _norm_modality(c.get("modality", ""))
            valid.append(item)

    if not valid:
        return alerts

    by_cat_mod = defaultdict(list)
    by_mod = defaultdict(list)
    for item in valid:
        by_cat_mod[(item["_cat"], item["_mod"])].append(item)
        by_mod[item["_mod"]].append(item)

    # 1. Conferência estatística de valor muito acima da média (leave-one-out)
    for idx, item in enumerate(valid):
        amt = item["_amt"]
        if amt < VALOR_MINIMO_SINAL_OUTLIER:
            continue

        group_key_label = f"{item['_cat']} ({item['_mod']})"
        pool = by_cat_mod[(item["_cat"], item["_mod"])]
        if len(pool) < MIN_AMOSTRA_COMPARACAO:
            pool = by_mod[item["_mod"]]
            group_key_label = f"Modalidade: {item['_mod']}"

        if len(pool) < MIN_AMOSTRA_COMPARACAO:
            continue

        # Exclui o próprio contrato ao calcular média e mediana de referência
        peers = [p["_amt"] for p in pool if p is not item]
        if len(peers) < MIN_AMOSTRA_COMPARACAO - 1:
            continue

        mean_ref = statistics.mean(peers)
        median_ref = statistics.median(peers)
        if mean_ref <= 0 or median_ref <= 0:
            continue

        ratio_mean = amt / mean_ref
        ratio_median = amt / median_ref

        if ratio_mean >= FATOR_ACIMA_MEDIA and ratio_median >= FATOR_ACIMA_MEDIANA:
            level = "Atenção alta" if (ratio_median >= 5.0 or amt >= 1000000.0) else "Revisar"
            alerts.append({
                "level": level,
                "alert_type": "Valor muito acima da média",
                "entity": item.get("supplier") or "Fornecedor não informado",
                "organ": item.get("organ") or "",
                "rule": (
                    f"Valor contratado {ratio_mean:.1f}x acima da média e "
                    f"{ratio_median:.1f}x acima da mediana do grupo ({group_key_label})."
                ),
                "reason": (
                    f"O contrato nº {item.get('number', 'S/N')} ({_fmt_brl(amt)}) supera expressivamente "
                    f"a média ({_fmt_brl(mean_ref)}) e a mediana ({_fmt_brl(median_ref)}) calculadas sobre "
                    f"{len(peers)} contratos comparáveis da amostra. O Art. 23 da Lei nº 14.133/2021 exige "
                    "pesquisa de preços compatível com os valores praticados no mercado."
                ),
                "evidence": (
                    f"Contrato: {item.get('number', 'S/N')} ({item.get('year', '')})\n"
                    f"Órgão: {item.get('organ') or 'Não informado'}\n"
                    f"Fornecedor: {item.get('supplier') or 'Não informado'}\n"
                    f"Valor do contrato: {_fmt_brl(amt)}\n"
                    f"Grupo de comparação: {group_key_label} ({len(peers)} pares na base)\n"
                    f"Média dos pares: {_fmt_brl(mean_ref)} ({ratio_mean:.2f}x)\n"
                    f"Mediana dos pares: {_fmt_brl(median_ref)} ({ratio_median:.2f}x)\n"
                    f"Objeto: {(item.get('object_text') or '')[:240]}"
                ),
                "limitations": (
                    "Sinal estatístico baseado na comparação de valores globais da amostra local. "
                    "Contratos plurianuais, lotes aglutinados ou obras de maior complexidade podem ter valor total "
                    "elevado sem que haja sobrepreço unitário; confira os preços unitários na planilha/edital."
                ),
                "url": item.get("url", ""),
            })

    # 2. Conferência de Dispensa de Licitação acima do teto do Art. 75 (Decreto nº 12.807/2025)
    for item in valid:
        if item["_mod"] != "Dispensa":
            continue
        amt = item["_amt"]
        is_eng = item["_cat"] == "Obras e Engenharia"
        teto = DISPENSA_LIMITE_OBRAS_ENG if is_eng else DISPENSA_LIMITE_OUTROS
        inciso = "Art. 75, inciso I (Obras e Engenharia)" if is_eng else "Art. 75, inciso II (Compras e Serviços)"

        if amt > teto:
            excesso = amt - teto
            alerts.append({
                "level": "Revisar",
                "alert_type": "Dispensa acima do teto legal (Art. 75)",
                "entity": item.get("supplier") or "Fornecedor não informado",
                "organ": item.get("organ") or "",
                "rule": (
                    f"Contrato por Dispensa ({_fmt_brl(amt)}) acima do limite de valor "
                    f"vigente para {inciso}: {_fmt_brl(teto)}."
                ),
                "reason": (
                    f"O valor supera em {_fmt_brl(excesso)} o teto atualizado pelo Decreto nº 12.807/2025 "
                    f"para dispensa por baixo valor ({inciso}). Recomenda-se verificar se o processo foi "
                    "enquadrado em outra hipótese legal do Art. 75 (ex.: emergência, ente público ou remanescente)."
                ),
                "evidence": (
                    f"Contrato: {item.get('number', 'S/N')} ({item.get('year', '')})\n"
                    f"Órgão: {item.get('organ') or 'Não informado'}\n"
                    f"Fornecedor: {item.get('supplier') or 'Não informado'}\n"
                    f"Valor contratado: {_fmt_brl(amt)}\n"
                    f"Limite de referência ({inciso}): {_fmt_brl(teto)}\n"
                    f"Objeto: {(item.get('object_text') or '')[:240]}"
                ),
                "limitations": (
                    "A Lei nº 14.133/2021 prevê outras hipóteses de dispensa no Art. 75 (como emergência no inc. VIII "
                    "ou contratação de entidade pública) que não se sujeitam ao teto dos incisos I e II."
                ),
                "url": item.get("url", ""),
            })

    return alerts


def _resolve_impostometro_slug(city_name, uf, headers, timeout=10):
    """Resolve o parâmetro oficial da cidade no Impostômetro (com cache por UF)."""
    uf_up = (uf or "MG").strip().upper()
    norm_city = _norm(city_name)

    if uf_up not in _IMPOSTOMETRO_CIDADES_CACHE:
        try:
            r = requests.get(
                f"https://impostometro.com.br/Contador/ObterNomeCidades?estado={quote(uf_up)}",
                headers=headers,
                timeout=timeout,
            )
            if r.status_code == 200:
                items = r.json()
                mapping = {}
                for it in items:
                    nome = _norm(it.get("Nome"))
                    param = it.get("Parametro") or ""
                    if nome and param:
                        mapping[nome] = param
                _IMPOSTOMETRO_CIDADES_CACHE[uf_up] = mapping
        except Exception:
            _IMPOSTOMETRO_CIDADES_CACHE[uf_up] = {}

    mapping = _IMPOSTOMETRO_CIDADES_CACHE.get(uf_up, {})
    if norm_city in mapping:
        return mapping[norm_city]

    # Fallback slug padrão
    return norm_city.replace(" ", "-")


def fetch_impostometro_data(city_name, uf="MG", cache_ttl=300):
    """
    Consulta dados públicos do Impostômetro (impostometro.com.br) para o município e seu estado.
    Retorna dicionário com valores, incremento por segundo e metadados.
    """
    uf_up = (uf or "MG").strip().upper()
    cache_key = f"{_norm(city_name)}|{uf_up}"
    now = time.time()

    cached = _IMPOSTOMETRO_CACHE.get(cache_key)
    if cached and (now - cached.get("_fetched_at", 0)) < cache_ttl:
        return dict(cached)

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": "https://impostometro.com.br/",
    }

    result = {
        "ok": False,
        "cidade": city_name,
        "uf": uf_up,
        "municipio_valor": None,
        "municipio_incremento_seg": None,
        "estado_valor": None,
        "estado_incremento_seg": None,
        "data_referencia": "",
        "fonte_url": "https://impostometro.com.br/",
        "erro": "",
        "_fetched_at": now,
    }

    try:
        slug = _resolve_impostometro_slug(city_name, uf_up, headers)
        r_mun = requests.get(
            f"https://impostometro.com.br/Contador/Municipios?estado={quote(uf_up)}&municipio={quote(slug)}",
            headers=headers,
            timeout=12,
        )
        if r_mun.status_code == 200:
            d_mun = r_mun.json()
            if float(d_mun.get("Valor") or 0) > 0:
                result["municipio_valor"] = float(d_mun.get("Valor") or 0)
                result["municipio_incremento_seg"] = float(d_mun.get("Incremento") or 0)
                result["data_referencia"] = str(d_mun.get("Data") or "")[:19].replace("T", " ")
                result["ok"] = True

        r_est = requests.get(
            f"https://impostometro.com.br/Contador/Estado?estado={quote(uf_up)}",
            headers=headers,
            timeout=12,
        )
        if r_est.status_code == 200:
            d_est = r_est.json()
            if float(d_est.get("Valor") or 0) > 0:
                result["estado_valor"] = float(d_est.get("Valor") or 0)
                result["estado_incremento_seg"] = float(d_est.get("Incremento") or 0)
                if not result["data_referencia"]:
                    result["data_referencia"] = str(d_est.get("Data") or "")[:19].replace("T", " ")
                result["ok"] = True

        if not result["ok"]:
            result["erro"] = "Impostômetro retornou valores zerados para o município informado."
    except Exception as exc:
        result["erro"] = f"Falha ao consultar Impostômetro: {exc}"

    _IMPOSTOMETRO_CACHE[cache_key] = dict(result)
    return result


def build_entity_cross_audit_evidence(
    entity_terms,
    cnpj,
    contracts_matched,
    gazettes=None,
    db_path=None,
):
    """
    Cruza automaticamente contratos/convênios, empenhos pagos (public_expenses),
    emendas e publicações no Diário Oficial (gazettes) para gerar conferência
    financeira rastreável com indicação exata da fonte e link de confirmação.
    """
    import os
    import sqlite3

    terms_norm = [_norm(t) for t in (entity_terms or []) if t]
    cnpj_clean = "".join(ch for ch in str(cnpj or "") if ch.isdigit())

    def _matches(text):
        nt = _norm(text)
        return any(t in nt for t in terms_norm)

    expenses = []
    emendas = []
    convenios = []

    if db_path and os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            like_clauses = " OR ".join(["LOWER(COALESCE(creditor, '')) LIKE ?" for _ in terms_norm])
            params = [f"%{t}%" for t in terms_norm]
            if cnpj_clean:
                like_clauses += " OR REPLACE(REPLACE(REPLACE(COALESCE(cnpj_cpf, ''), '.', ''), '/', ''), '-', '') = ?"
                params.append(cnpj_clean)
            if like_clauses:
                expenses = [
                    dict(r) for r in conn.execute(
                        f"SELECT number, year, creditor, amount_empenhado, amount_liquidado, amount_pago, source, url "
                        f"FROM public_expenses WHERE {like_clauses} ORDER BY COALESCE(amount_pago, 0) DESC",
                        params,
                    ).fetchall()
                ]

            if terms_norm:
                em_clauses = " OR ".join(["LOWER(COALESCE(executor, '') || ' ' || COALESCE(objeto, '')) LIKE ?" for _ in terms_norm])
                emendas = [
                    dict(r) for r in conn.execute(
                        f"SELECT ano, nivel, parlamentar, identificacao, valor, pago, fonte, url "
                        f"FROM emendas WHERE {em_clauses} ORDER BY COALESCE(valor, 0) DESC",
                        [f"%{t}%" for t in terms_norm],
                    ).fetchall()
                ]
                conv_clauses = " OR ".join(["LOWER(COALESCE(objeto, '') || ' ' || COALESCE(concedente, '')) LIKE ?" for _ in terms_norm])
                convenios = [
                    dict(r) for r in conn.execute(
                        f"SELECT * FROM convenios WHERE {conv_clauses}",
                        [f"%{t}%" for t in terms_norm],
                    ).fetchall()
                ]
            conn.close()
        except Exception:
            pass

    gaz_matched = []
    for g in (gazettes or []):
        blob = f"{g.get('title', '')} {g.get('excerpt', '')}"
        if _matches(blob):
            gaz_matched.append(g)

    total_emp = sum(float(e.get("amount_empenhado") or 0) for e in expenses)
    total_liq = sum(float(e.get("amount_liquidado") or 0) for e in expenses)
    total_pag = sum(float(e.get("amount_pago") or 0) for e in expenses)
    prestacoes = [
        g for g in gaz_matched
        if any(k in _norm(f"{g.get('title', '')} {g.get('excerpt', '')}") for k in ("prestacao de contas", "plano operativo", "relatorio de gestao"))
    ]

    summary_parts = [
        f"Conferência automática na base local: {len(contracts_matched)} convênios/atos em contratos",
        f"{len(expenses)} empenhos encontrados (Empenhado: {_fmt_brl(total_emp)} | Liquidado: {_fmt_brl(total_liq)} | Pago: {_fmt_brl(total_pag)})",
        f"{len(emendas)} emendas vinculadas e {len(convenios)} convênio(s) cadastrados",
        f"{len(gaz_matched)} publicações no Diário Oficial ({len(prestacoes)} mencionam prestação de contas/plano operativo).",
    ]

    lines = [
        "=== CONFERÊNCIA CRUZADA AUTOMÁTICA (FONTES E LINKS PARA CONFIRMAÇÃO) ===",
        f"• Convênios/Contratos mapeados: {len(contracts_matched)}",
        f"• Empenhos na Transparência (Contass): {len(expenses)} | Empenhado: {_fmt_brl(total_emp)} | Liquidado: {_fmt_brl(total_liq)} | Pago: {_fmt_brl(total_pag)}",
        f"• Emendas parlamentares identificadas: {len(emendas)} | Convênios diretos: {len(convenios)}",
        f"• Publicações no Diário Oficial (AMM-MG): {len(gaz_matched)} ({len(prestacoes)} com termo 'prestação de contas'/'plano operativo')",
        "",
        "--- Exemplos de Convênios/Atos (Fonte: Diário Oficial / Transparência) ---",
    ]
    for c in contracts_matched[:8]:
        lines.append(
            f"  - {c.get('number', 'S/N')} ({c.get('year', '')}) | Fonte: {c.get('source', 'Portal')} | Link: {c.get('url', '')}"
        )

    if expenses:
        lines.append("")
        lines.append("--- Maiores Empenhos Pagos (Fonte: Portal da Transparência Contass) ---")
        for e in expenses[:6]:
            lines.append(
                f"  - Empenho {e.get('number', 'S/N')} ({e.get('year', '')}) | Pago: {_fmt_brl(e.get('amount_pago'))} | Link: {e.get('url', '')}"
            )

    if emendas:
        lines.append("")
        lines.append("--- Emendas Vinculadas ---")
        for em in emendas[:5]:
            lines.append(
                f"  - {em.get('nivel', '')} {em.get('identificacao', '')} ({em.get('parlamentar', '')}) | Valor: {_fmt_brl(em.get('valor'))} | Fonte: {em.get('fonte', '')} | Link: {em.get('url', '')}"
            )

    if prestacoes:
        lines.append("")
        lines.append("--- Publicações com Prestação de Contas / Plano Operativo (AMM-MG) ---")
        for g in prestacoes[:5]:
            lines.append(
                f"  - Edição {g.get('edition', 'S/N')} ({g.get('published', '')}) | {g.get('title', '')[:80]} | Link: {g.get('url', '')}"
            )

    return {
        "summary": " | ".join(summary_parts),
        "evidence": "\n".join(lines),
        "counts": {
            "contracts": len(contracts_matched),
            "expenses": len(expenses),
            "emendas": len(emendas),
            "convenios": len(convenios),
            "gazettes": len(gaz_matched),
            "prestacoes": len(prestacoes),
        },
        "totals": {
            "empenhado": total_emp,
            "liquidado": total_liq,
            "pago": total_pag,
        },
    }


def _classify_spending_area(orgao, descricao, subelemento, creditor="", historico=""):
    """Classifica empenho/órgão/credor em área temática de retorno ao cidadão."""
    blob = _norm(f"{orgao} {creditor} {descricao} {subelemento} {historico}")
    if any(k in blob for k in ("saude", "hospital", "hospitalar", "sus", "medicamento", "farmac", "ubs", "fms", "clinica", "epidemi", "odonto", "moises magalhaes")):
        return "Saúde e Hospitalar"
    if any(k in blob for k in ("educac", "escola", "creche", "fundeb", "merenda", "ensino", "magisterio", "universidade", "faculdade")):
        return "Educação e Merenda"
    if any(k in blob for k in ("obra", "infraestrutura", "paviment", "urban", "saneamento", "saae", "copasa", "agua", "esgoto", "limpeza urbana", "construtora", "engenharia", "cemig", "energia eletrica")):
        return "Obras, Saneamento e Energia"
    if any(k in blob for k in ("assistencia social", "cras", "creas", "fmas", "crianca", "idoso", "habitac", "acao social")):
        return "Assistência Social e Habitação"
    if any(k in blob for k in ("camara municipal", "legislativo", "vereador")):
        return "Poder Legislativo (Câmara)"
    if any(k in blob for k in ("previdencia", "ipsemg", "inss", "pasep", "aposentad", "pensao", "rpps", "receita federal", "fgts")):
        return "Previdência e Encargos Sociais"
    if any(k in blob for k in ("folha", "servidor", "vencimento", "salario", "remunerac", "banco do brasil", "caixa economica", "itau", "bradesco", "santander", "sicoob")):
        return "Folha de Pessoal e Bancos"
    if any(k in blob for k in ("cultura", "esporte", "lazer", "turismo", "evento", "festa", "emutur")):
        return "Cultura, Esporte e Turismo"
    if any(k in blob for k in ("transporte", "frota", "combustivel", "posto ", "veiculo", "estrada", "auto pecas", "pneu")):
        return "Transporte, Combustível e Frota"
    if any(k in blob for k in ("seguranca", "guarda", "defesa civil", "transito", "policia")):
        return "Segurança e Trânsito"
    if any(k in blob for k in ("agricultura", "meio ambiente", "rural", "desenvolvimento")):
        return "Desenvolvimento, Rural e Meio Ambiente"
    return "Administração, Governo e Outros"


def list_expenses_by_area(db_path, area, limit=500):
    """
    Lista os empenhos que compõem uma área de destinação, com credor,
    valores, histórico e link oficial da fonte (Portal da Transparência).
    """
    import os
    import sqlite3

    if not db_path or not os.path.exists(db_path) or not area:
        return []

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT number, year, date_text, orgao, creditor, cnpj_cpf, descricao, subelemento, historico, "
            "amount_empenhado, amount_liquidado, amount_pago, source, url "
            "FROM public_expenses"
        ).fetchall()
    except Exception:
        conn.close()
        return []
    conn.close()

    result = []
    for r in rows:
        d = dict(r)
        a = _classify_spending_area(
            d.get("orgao") or "",
            d.get("descricao") or "",
            d.get("subelemento") or "",
            d.get("creditor") or "",
            d.get("historico") or "",
        )
        if a != area:
            continue
        d["area"] = a
        d["amount_pago"] = float(d.get("amount_pago") or 0.0)
        d["amount_empenhado"] = float(d.get("amount_empenhado") or 0.0)
        d["amount_liquidado"] = float(d.get("amount_liquidado") or 0.0)
        result.append(d)

    result.sort(key=lambda x: (x["amount_pago"], x["amount_empenhado"]), reverse=True)
    return result[:limit] if limit else result


def summarize_tax_destination(db_path):
    """
    Agrupa os empenhos pagos e empenhados do banco local por área de destinação
    e órgão, mostrando para onde o dinheiro público está sendo revertido.
    """
    import os
    import sqlite3

    if not db_path or not os.path.exists(db_path):
        return {"total_empenhado": 0.0, "total_pago": 0.0, "areas": []}

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT orgao, creditor, descricao, subelemento, historico, amount_empenhado, amount_pago "
            "FROM public_expenses"
        ).fetchall()
    except Exception:
        conn.close()
        return {"total_empenhado": 0.0, "total_pago": 0.0, "areas": []}
    conn.close()

    groups = defaultdict(lambda: {
        "area": "",
        "qtd_empenhos": 0,
        "empenhado": 0.0,
        "pago": 0.0,
        "credores": defaultdict(float),
    })

    total_emp = 0.0
    total_pag = 0.0
    for r in rows:
        emp = float(r["amount_empenhado"] or 0.0)
        pag = float(r["amount_pago"] or 0.0)
        area = _classify_spending_area(
            r["orgao"] or "",
            r["descricao"] or "",
            r["subelemento"] or "",
            r["creditor"] or "",
            r["historico"] or "",
        )
        g = groups[area]
        g["area"] = area
        g["qtd_empenhos"] += 1
        g["empenhado"] += emp
        g["pago"] += pag
        cred = (r["creditor"] or "Não informado").strip()
        g["credores"][cred] += (pag if pag > 0 else emp)
        total_emp += emp
        total_pag += pag

    base_total = total_pag if total_pag > 0 else total_emp
    areas = []
    for g in groups.values():
        val_ref = g["pago"] if total_pag > 0 else g["empenhado"]
        pct = (val_ref / base_total * 100.0) if base_total > 0 else 0.0
        top_creds = sorted(g["credores"].items(), key=lambda x: x[1], reverse=True)[:3]
        top_str = ", ".join(f"{name[:34]} ({_fmt_brl(v)})" for name, v in top_creds)
        areas.append({
            "area": g["area"],
            "qtd_empenhos": g["qtd_empenhos"],
            "empenhado": g["empenhado"],
            "pago": g["pago"],
            "percentual": pct,
            "principais_destinos": top_str or "Diversos",
        })

    areas.sort(key=lambda x: x["pago"] if total_pag > 0 else x["empenhado"], reverse=True)
    return {
        "total_empenhado": total_emp,
        "total_pago": total_pag,
        "areas": areas,
    }


