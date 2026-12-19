# -*- coding: utf-8 -*-
"""
S.D.P — Seguindo Dinheiro Público (Portal Web de Consulta Pública)
Servidor Flask para consulta online dos dados coletados no banco SQLite local (fiscal_povo.db).
Compatível com qualquer município configurado via config_cidade.json.
"""

import io
import json
import os
import re
import sqlite3
import sys
import uuid
from datetime import datetime
from pathlib import Path
from flask import Flask, jsonify, render_template, request, send_file

if getattr(sys, "frozen", False):
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    EXE_DIR = Path(sys.executable).resolve().parent
    BASE_DIR = EXE_DIR if (EXE_DIR / "fiscal_povo.db").exists() else (EXE_DIR.parent if (EXE_DIR.parent / "fiscal_povo.db").exists() else EXE_DIR)
else:
    RESOURCE_DIR = Path(__file__).resolve().parent
    BASE_DIR = RESOURCE_DIR

DB_PATH = BASE_DIR / "fiscal_povo.db"
CONFIG_PATH = BASE_DIR / "config_cidade.json" if (BASE_DIR / "config_cidade.json").exists() else RESOURCE_DIR / "config_cidade.json"
ICON_PATH = RESOURCE_DIR / "app_icon.png"
ZELADORIA_MEDIA_DIR = BASE_DIR / "zeladoria_midia"
APP_VERSION = "2.5.0"
GITHUB_REPO = "ramuh26/Seguindo-Dinheiro-P-blico"

app = Flask(__name__, template_folder=str(RESOURCE_DIR / "templates"))
app.config["JSON_AS_ASCII"] = False


def load_city_info():
    """Carrega os metadados da cidade configurada em config_cidade.json."""
    default = {
        "city_name": "Pirapora",
        "city_uf": "MG",
        "city_ibge": "3151206",
        "subtitulo_app": "Auditoria cívica independente, folha de servidores, emendas e rastreamento do dinheiro público",
        "prefeitura_nome": "Prefeitura Municipal de Pirapora",
        "prefeitura_cnpj": "23539463000121",
        "camara_nome": "Câmara Municipal de Pirapora",
        "camara_cnpj": "25213679000128",
        "portal_prefeitura_base": "https://transparencia.pmpirapora.contassconsultoria.com.br",
        "portal_camara_base": "https://transparencia.cmpirapora.contassconsultoria.com.br",
    }
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                for k, v in data.items():
                    if not str(k).startswith("_") and v is not None:
                        default[k] = v
        except Exception:
            pass
    return default


def get_db():
    """Abre conexão somente leitura (ou padrão com timeout) para consultas web seguras."""
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def _table_exists(conn, name):
    r = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()
    return r is not None


def _paginate_params():
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    raw_per_page = (request.args.get("per_page") or "").strip().lower()
    if raw_per_page == "all":
        per_page = 10000
    else:
        try:
            per_page = min(10000, max(10, int(raw_per_page or 5000)))
        except ValueError:
            per_page = 5000
    return page, per_page, (page - 1) * per_page


def _query_table(table, search_cols, allowed_sort, default_sort, extra_where=None, extra_params=None):
    q = (request.args.get("q") or "").strip()
    sort_col = request.args.get("sort") or default_sort
    if sort_col not in allowed_sort:
        sort_col = default_sort
    sort_dir = "ASC" if (request.args.get("dir") or "").lower() == "asc" else "DESC"
    page, per_page, offset = _paginate_params()

    conn = get_db()
    try:
        if not _table_exists(conn, table):
            return {"items": [], "total": 0, "page": page, "per_page": per_page}

        clauses = []
        params = []
        if extra_where:
            clauses.extend(extra_where)
            params.extend(extra_params or [])

        if q and search_cols:
            like = f"%{q}%"
            or_parts = " OR ".join(f"COALESCE({c}, '') LIKE ?" for c in search_cols)
            clauses.append(f"({or_parts})")
            params.extend([like] * len(search_cols))

        where_sql = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        total = conn.execute(f"SELECT COUNT(*) FROM {table}{where_sql}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM {table}{where_sql} ORDER BY {sort_col} {sort_dir} LIMIT ? OFFSET ?",
            params + [per_page, offset],
        ).fetchall()
        return {
            "items": [dict(r) for r in rows],
            "total": total,
            "page": page,
            "per_page": per_page,
        }
    finally:
        conn.close()


@app.route("/")
def index():
    city = load_city_info()
    return render_template("index.html", city=city)


@app.route("/icon.png")
@app.route("/favicon.png")
def app_icon():
    if ICON_PATH.exists():
        return send_file(str(ICON_PATH), mimetype="image/png")
    return ("", 404)


@app.route("/api/resumo")
def api_resumo():
    city = load_city_info()
    if not DB_PATH.exists():
        return jsonify({"city": city, "counts": {}, "totals": {}, "sources": [], "years": []})

    conn = get_db()
    try:
        tables = [
            "contracts", "public_expenses", "servants", "diarias",
            "advertising_expenses", "emendas", "obras", "convenios",
            "veiculos", "gazettes", "alerts",
        ]
        counts = {}
        for t in tables:
            counts[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] if _table_exists(conn, t) else 0

        tot_contratos = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM contracts").fetchone()[0] if counts["contracts"] else 0.0
        tot_pago = conn.execute("SELECT COALESCE(SUM(amount_pago), 0) FROM public_expenses").fetchone()[0] if counts["public_expenses"] else 0.0
        tot_emendas = conn.execute("SELECT COALESCE(SUM(valor), 0) FROM emendas").fetchone()[0] if counts["emendas"] else 0.0
        tot_pub = conn.execute("SELECT COALESCE(SUM(valor_pago), 0) FROM advertising_expenses").fetchone()[0] if counts["advertising_expenses"] else 0.0

        years = []
        if counts["contracts"]:
            years = [r[0] for r in conn.execute("SELECT DISTINCT year FROM contracts WHERE year IS NOT NULL AND year != '' ORDER BY year DESC").fetchall()]

        sources = []
        if _table_exists(conn, "source_status"):
            sources = [dict(r) for r in conn.execute("SELECT * FROM source_status ORDER BY source_name").fetchall()]

        return jsonify({
            "city": city,
            "counts": counts,
            "totals": {
                "contratos": tot_contratos,
                "despesas_pagas": tot_pago,
                "emendas": tot_emendas,
                "publicidade": tot_pub,
            },
            "years": years,
            "sources": sources,
        })
    finally:
        conn.close()


@app.route("/api/contratos")
def api_contratos():
    where, params = [], []
    ano = (request.args.get("ano") or "").strip()
    orgao = (request.args.get("orgao") or "").strip()
    if ano:
        where.append("year = ?")
        params.append(ano)
    if orgao:
        where.append("COALESCE(organ_name, source, '') LIKE ?")
        params.append(f"%{orgao}%")
    return jsonify(_query_table(
        "contracts",
        ["number", "supplier", "cnpj", "object_text", "modality", "organ_name"],
        {"year", "number", "supplier", "amount", "date_text", "modality", "status"},
        "amount",
        where,
        params,
    ))


@app.route("/api/despesas")
def api_despesas():
    where, params = [], []
    ano = (request.args.get("ano") or "").strip()
    orgao = (request.args.get("orgao") or "").strip()
    if ano:
        where.append("year = ?")
        params.append(ano)
    if orgao:
        where.append("COALESCE(orgao, 'Prefeitura') = ?")
        params.append(orgao)
    return jsonify(_query_table(
        "public_expenses",
        ["number", "creditor", "cnpj_cpf", "quem_destinou", "descricao", "historico"],
        {"year", "number", "creditor", "amount_empenhado", "amount_liquidado", "amount_pago", "date_text", "quem_destinou"},
        "amount_pago",
        where,
        params,
    ))


@app.route("/api/servidores")
def api_servidores():
    where, params = [], []
    orgao = (request.args.get("orgao") or "").strip()
    if orgao:
        where.append("COALESCE(orgao, 'Prefeitura') = ?")
        params.append(orgao)
    return jsonify(_query_table(
        "servants",
        ["matricula", "nome", "cargo", "lotacao", "tipocontrato"],
        {"nome", "cargo", "lotacao", "salario_base", "admissao", "matricula"},
        "nome",
        where,
        params,
    ))


@app.route("/api/diarias")
def api_diarias():
    return jsonify(_query_table(
        "diarias",
        ["beneficiario", "cargofuncao", "destino", "objetivo", "periodo"],
        {"periodo", "beneficiario", "destino", "valorpago", "quantidade"},
        "valorpago",
    ))


@app.route("/api/publicidade")
def api_publicidade():
    return jsonify(_query_table(
        "advertising_expenses",
        ["destinacao", "tipo_midia", "credor", "empenho", "nota_fiscal", "historico", "quem_destinou"],
        {"data_emiss", "empenho", "nota_fiscal", "destinacao", "tipo_midia", "valor_pago", "credor"},
        "valor_pago",
    ))


@app.route("/api/emendas")
def api_emendas():
    where, params = [], []
    nivel = (request.args.get("nivel") or "").strip()
    alerta = (request.args.get("alerta") or "").strip()
    if nivel:
        where.append("LOWER(COALESCE(nivel, '')) LIKE ?")
        params.append(f"%{nivel.lower()}%")
    if alerta == "1":
        where.append("COALESCE(sinal, '') != ''")
    return jsonify(_query_table(
        "emendas",
        ["parlamentar", "partido", "tipo_emenda", "identificacao", "objeto", "executor", "sinal", "fonte"],
        {"ano", "nivel", "parlamentar", "valor", "recebido", "empenhado", "situacao"},
        "valor",
        where,
        params,
    ))


@app.route("/api/obras")
def api_obras():
    return jsonify(_query_table(
        "obras",
        ["numeroobra", "processo", "contratado", "objeto", "situacao"],
        {"numeroobra", "contratado", "valor", "valormedicao", "situacao"},
        "valor",
    ))


@app.route("/api/convenios")
def api_convenios():
    where, params = [], []
    tipo = (request.args.get("tipo") or "").strip()
    if tipo:
        where.append("LOWER(COALESCE(tipo, '')) = ?")
        params.append(tipo.lower())
    return jsonify(_query_table(
        "convenios",
        ["numeroconvenio", "beneficiario", "instit", "tipoinstrumento", "status", "objeto", "secretaria_gestora", "emendas_resumo"],
        {"tipo", "numeroconvenio", "beneficiario", "tipoinstrumento", "valor", "dtassinatura", "status"},
        "valor",
        where,
        params,
    ))


@app.route("/api/veiculos")
def api_veiculos():
    return jsonify(_query_table(
        "veiculos",
        ["codigo", "placa", "descricao", "marca", "modelo", "central"],
        {"codigo", "placa", "modelo", "central"},
        "codigo",
    ))


@app.route("/api/diarios")
def api_diarios():
    return jsonify(_query_table(
        "gazettes",
        ["title", "organ", "excerpt", "term", "code", "source"],
        {"published", "title", "organ", "term"},
        "published",
    ))


@app.route("/api/alertas")
def api_alertas():
    where, params = [], []
    nivel = (request.args.get("nivel") or "").strip()
    if nivel:
        where.append("level = ?")
        params.append(nivel)
    return jsonify(_query_table(
        "alerts",
        ["alert_type", "entity", "rule", "reason", "evidence"],
        {"level", "alert_type", "entity"},
        "level",
        where,
        params,
    ))


@app.route("/api/impostometro")
def api_impostometro():
    import auditoria_valores
    cfg = load_city_info()
    city = cfg.get("city_name") or "Pirapora"
    uf = cfg.get("city_uf") or "MG"
    return jsonify(auditoria_valores.fetch_impostometro_data(city, uf))


@app.route("/api/destino-impostos")
def api_destino_impostos():
    import auditoria_valores
    return jsonify(auditoria_valores.summarize_tax_destination(DB_PATH))


@app.route("/api/destino-impostos/detalhes")
def api_destino_impostos_detalhes():
    import auditoria_valores
    area = (request.args.get("area") or "").strip()
    items = auditoria_valores.list_expenses_by_area(DB_PATH, area, limit=200)
    return jsonify({"area": area, "items": items, "total": len(items)})


@app.route("/api/shows-comparativo")
def api_shows_comparativo():
    import auditoria_shows
    cfg = load_city_info()
    city = cfg.get("city_name") or "Pirapora"
    uf = cfg.get("city_uf") or "MG"
    ibge = cfg.get("city_ibge") or "3151206"
    if (request.args.get("refresh") or "").strip() == "1":
        return jsonify(
            auditoria_shows.refresh_peer_shows_cache(
                DB_PATH,
                city_ibge=ibge,
                city_name=city,
                city_uf=uf,
                max_cities=8,
                max_details_per_city=5,
            )
        )
    return jsonify(
        auditoria_shows.build_shows_comparison_report(
            DB_PATH,
            city_ibge=ibge,
            city_name=city,
            city_uf=uf,
        )
    )


@app.route("/api/shows-mesmo-artista")
def api_shows_mesmo_artista():
    import auditoria_shows
    cfg = load_city_info()
    report = auditoria_shows.build_shows_comparison_report(
        DB_PATH,
        city_ibge=cfg.get("city_ibge") or "3151206",
        city_name=cfg.get("city_name") or "Pirapora",
        city_uf=cfg.get("city_uf") or "MG",
    )
    return jsonify({
        "ok": True,
        "summary": report.get("summary"),
        "target": report.get("target"),
        "peers": report.get("peers"),
        "updated_at": report.get("updated_at"),
        "items": report.get("artist_comparison") or [],
    })


@app.route("/api/busca-global")
def api_busca_global():
    """Busca unificada instantânea (Ctrl+K) em contratos, despesas, alertas, emendas, servidores, obras e convênios."""
    q = (request.args.get("q") or "").strip()
    if len(q) < 2:
        return jsonify({"ok": True, "query": q, "results": [], "total": 0})

    try:
        limit_per_group = min(10, max(3, int(request.args.get("limit", 6))))
    except ValueError:
        limit_per_group = 6

    tokens = [t.strip() for t in q.split() if len(t.strip()) >= 2]
    if not tokens:
        tokens = [q]
    groups = [
        ("contratos", "Contrato", "contracts", ["number", "supplier", "cnpj", "object_text", "organ", "organ_name"],
         lambda d: (d.get("supplier"), f"{d.get('number') or ''} · {d.get('organ') or d.get('organ_name') or d.get('source') or ''}", d.get("amount"), d.get("cnpj") or "")),
        ("despesas", "Despesa", "public_expenses", ["number", "creditor", "cnpj_cpf", "descricao", "historico", "quem_destinou", "autoridade"],
         lambda d: (d.get("creditor") or d.get("quem_destinou"), f"{d.get('number') or ''} · {d.get('orgao') or d.get('quem_destinou') or ''}", d.get("amount_pago"), d.get("cnpj_cpf") or "")),
        ("alertas", "Alerta", "alerts", ["alert_type", "entity", "rule", "reason"],
         lambda d: (d.get("entity"), f"{d.get('level') or ''} · {d.get('rule') or ''}", 0, "")),
        ("emendas", "Emenda", "emendas", ["parlamentar", "identificacao", "objeto", "executor", "beneficiario"],
         lambda d: (d.get("parlamentar"), f"{d.get('nivel') or ''} · {d.get('objeto') or ''}", d.get("valor"), "")),
        ("servidores", "Servidor", "servants", ["nome", "cargo", "lotacao", "matricula"],
         lambda d: (d.get("nome"), f"{d.get('cargo') or ''} · {d.get('lotacao') or ''}", d.get("total_proventos") or d.get("salario_base"), d.get("matricula") or "")),
        ("diarias", "Diária", "diarias", ["beneficiario", "cargofuncao", "destino", "objetivo"],
         lambda d: (d.get("beneficiario"), f"{d.get('destino') or ''} · {d.get('cargofuncao') or ''}", d.get("totalvalorpago") or d.get("valorpago"), "")),
        ("convenios", "Convênio", "convenios", ["numeroconvenio", "beneficiario", "objeto", "secretaria_gestora", "emendas_resumo"],
         lambda d: (d.get("beneficiario") or d.get("instit"), f"{d.get('numeroconvenio') or ''} · {d.get('objeto') or ''}", d.get("valor"), "")),
        ("obras", "Obra", "obras", ["numeroobra", "contratado", "objeto", "situacao"],
         lambda d: (d.get("contratado"), f"{d.get('numeroobra') or ''} · {d.get('situacao') or ''}", d.get("valor"), "")),
    ]

    results = []
    if not DB_PATH.exists():
        return jsonify({"ok": True, "query": q, "results": [], "total": 0})

    conn = get_db()
    try:
        for tab, label, table, cols, mapper in groups:
            if not _table_exists(conn, table):
                continue
            existing_cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
            valid_cols = [c for c in cols if c in existing_cols]
            if not valid_cols:
                continue
            token_clauses = []
            params = []
            for tok in tokens:
                or_sql = " OR ".join(f"COALESCE({c}, '') LIKE ?" for c in valid_cols)
                token_clauses.append(f"({or_sql})")
                params.extend([f"%{tok}%"] * len(valid_cols))
            where_sql = " AND ".join(token_clauses)
            rows = conn.execute(
                f"SELECT * FROM {table} WHERE {where_sql} LIMIT ?",
                params + [limit_per_group],
            ).fetchall()
            for r in rows:
                d = dict(r)
                title, subtitle, value, doc = mapper(d)
                results.append({
                    "tab": tab,
                    "category": label,
                    "id": d.get("id"),
                    "title": title or "Registro sem título",
                    "subtitle": (subtitle or "").strip(" ·")[:140],
                    "value": float(value or 0),
                    "doc": doc or "",
                })
        return jsonify({"ok": True, "query": q, "results": results, "total": len(results)})
    finally:
        conn.close()


@app.route("/api/dossie")
def api_dossie():
    """Consolida contratos, despesas, alertas e convênios de uma entidade/CNPJ para o Split-View."""
    entidade = (request.args.get("entidade") or "").strip()
    doc = (request.args.get("doc") or "").strip()
    if not entidade and not doc:
        return jsonify({"ok": False, "error": "Informe entidade ou doc."}), 400

    if not DB_PATH.exists():
        return jsonify({"ok": True, "entidade": entidade, "doc": doc, "contratos": [], "despesas": [], "alertas": [], "totals": {}})

    conn = get_db()
    try:
        term_name = f"%{entidade}%" if entidade else ""
        term_doc = f"%{doc}%" if doc else ""

        def _match_clause(name_col, doc_col=None):
            parts, prms = [], []
            if doc and doc_col:
                parts.append(f"COALESCE({doc_col}, '') LIKE ?")
                prms.append(term_doc)
            if entidade:
                parts.append(f"COALESCE({name_col}, '') LIKE ?")
                prms.append(term_name)
            return "(" + " OR ".join(parts) + ")", prms

        contratos = []
        if _table_exists(conn, "contracts"):
            w, p = _match_clause("supplier", "cnpj")
            contratos = [dict(r) for r in conn.execute(
                f"SELECT * FROM contracts WHERE {w} ORDER BY amount DESC LIMIT 30",
                p,
            ).fetchall()]

        despesas = []
        if _table_exists(conn, "public_expenses"):
            parts, prms = [], []
            if doc:
                parts.append("COALESCE(cnpj_cpf, '') LIKE ?")
                prms.append(term_doc)
            if entidade:
                parts.append("COALESCE(creditor, '') LIKE ?")
                prms.append(term_name)
                existing_exp = {r[1] for r in conn.execute("PRAGMA table_info(public_expenses)").fetchall()}
                if "quem_destinou" in existing_exp:
                    parts.append("COALESCE(quem_destinou, '') LIKE ?")
                    prms.append(term_name)
            w, p = "(" + " OR ".join(parts) + ")", prms
            despesas = [dict(r) for r in conn.execute(
                f"SELECT * FROM public_expenses WHERE {w} ORDER BY amount_pago DESC LIMIT 30",
                p,
            ).fetchall()]

        alertas = []
        if _table_exists(conn, "alerts"):
            w, p = _match_clause("entity", None)
            alertas = [dict(r) for r in conn.execute(
                f"SELECT id, level, alert_type, rule, entity, reason, evidence FROM alerts WHERE {w} LIMIT 20",
                p,
            ).fetchall()]

        tot_contratos = sum(float(c.get("amount") or 0) for c in contratos)
        tot_pago = sum(float(d.get("amount_pago") or 0) for d in despesas)

        return jsonify({
            "ok": True,
            "entidade": entidade or doc,
            "doc": doc,
            "totals": {
                "contratos_qtd": len(contratos),
                "contratos_valor": tot_contratos,
                "despesas_qtd": len(despesas),
                "despesas_valor": tot_pago,
                "alertas_qtd": len(alertas),
            },
            "contratos": contratos,
            "despesas": despesas,
            "alertas": alertas,
        })
    finally:
        conn.close()


@app.route("/api/fluxo-dinheiro")
def api_fluxo_dinheiro():
    """Agrega fluxos Órgão -> Modalidade -> Fornecedor para o diagrama Sankey e grafo de conexões."""
    if not DB_PATH.exists():
        return jsonify({"ok": True, "nodes": [], "links": [], "top_suppliers": [], "total_flow": 0})

    try:
        limit = min(15, max(5, int(request.args.get("limit", 10))))
    except ValueError:
        limit = 10

    conn = get_db()
    try:
        if not _table_exists(conn, "contracts"):
            return jsonify({"ok": True, "nodes": [], "links": [], "top_suppliers": [], "total_flow": 0})

        rows = conn.execute(
            f"""
            SELECT
                COALESCE(NULLIF(TRIM({'organ' if 'organ' in {r[1] for r in conn.execute('PRAGMA table_info(contracts)').fetchall()} else 'organ_name'}), ''), COALESCE(NULLIF(TRIM(source), ''), 'Prefeitura')) AS orgao,
                COALESCE(NULLIF(TRIM(modality), ''), 'Outros / Não informado') AS modalidade,
                COALESCE(NULLIF(TRIM(supplier), ''), 'Fornecedor não identificado') AS fornecedor,
                COALESCE(cnpj, '') AS cnpj,
                SUM(COALESCE(amount, 0)) AS total_valor,
                COUNT(*) AS qtd
            FROM contracts
            WHERE COALESCE(amount, 0) > 0
            GROUP BY orgao, modalidade, fornecedor, cnpj
            ORDER BY total_valor DESC
            LIMIT 120
            """
        ).fetchall()

        if not rows:
            return jsonify({"ok": True, "nodes": [], "links": [], "top_suppliers": [], "total_flow": 0})

        # Seleciona os top fornecedores por valor total para manter o Sankey legível
        sup_totals = {}
        for r in rows:
            sup = r["fornecedor"]
            sup_totals[sup] = sup_totals.get(sup, 0.0) + float(r["total_valor"] or 0)
        top_sups = sorted(sup_totals.items(), key=lambda x: x[1], reverse=True)[:limit]
        top_sup_set = {k for k, _ in top_sups}

        links_om = {}
        links_ms = {}
        orgaos_set, mods_set = set(), set()
        total_flow = 0.0

        for r in rows:
            sup = r["fornecedor"]
            if sup not in top_sup_set:
                continue
            org = r["orgao"][:36]
            mod = r["modalidade"][:32]
            val = float(r["total_valor"] or 0)
            total_flow += val
            orgaos_set.add(org)
            mods_set.add(mod)
            links_om[(org, mod)] = links_om.get((org, mod), 0.0) + val
            links_ms[(mod, sup)] = links_ms.get((mod, sup), 0.0) + val

        nodes = []
        for o in sorted(orgaos_set):
            nodes.append({"id": f"org:{o}", "label": o, "layer": 0})
        for m in sorted(mods_set):
            nodes.append({"id": f"mod:{m}", "label": m, "layer": 1})
        for s, val in top_sups:
            nodes.append({"id": f"sup:{s}", "label": s, "layer": 2, "value": val})

        links = []
        for (o, m), v in links_om.items():
            links.append({"source": f"org:{o}", "target": f"mod:{m}", "value": v})
        for (m, s), v in links_ms.items():
            links.append({"source": f"mod:{m}", "target": f"sup:{s}", "value": v})

        return jsonify({
            "ok": True,
            "nodes": nodes,
            "links": links,
            "top_suppliers": [{"name": k, "value": v} for k, v in top_sups],
            "total_flow": total_flow,
        })
    finally:
        conn.close()


@app.route("/api/capa-cidadao")
def api_capa_cidadao():
    """Resumo em linguagem simples para o cidadão comum ('De cada R$ 100' + equivalências)."""
    import auditoria_valores

    city = load_city_info()
    tax_data = auditoria_valores.summarize_tax_destination(DB_PATH)
    areas = tax_data.get("areas") or []
    total_pago = sum(float(a.get("total_pago") or a.get("pago") or 0) for a in areas)

    breakdown = []
    for a in areas[:7]:
        val = float(a.get("total_pago") or a.get("pago") or 0)
        if val <= 0:
            continue
        pct = (val / total_pago * 100.0) if total_pago > 0 else 0.0
        breakdown.append({
            "area": a.get("area") or "Outras áreas",
            "valor": val,
            "por_100": round(pct, 1),
            "qtd": int(a.get("qtd") or a.get("count") or 0),
        })

    if total_pago > 0 and breakdown:
        shown_sum = sum(b["valor"] for b in breakdown)
        rest = max(0.0, total_pago - shown_sum)
        if rest > 0.01:
            breakdown.append({
                "area": "Demais áreas municipais",
                "valor": rest,
                "por_100": round(rest / total_pago * 100.0, 1),
                "qtd": 0,
            })

    equivalencias = []
    if total_pago > 0:
        equivalencias = [
            {"label": "Cestas básicas (ref. R$ 250)", "qtd": int(total_pago // 250), "icone": "cesta"},
            {"label": "Consultas médicas básicas (ref. R$ 150)", "qtd": int(total_pago // 150), "icone": "saude"},
            {"label": "Kits escolares anuais (ref. R$ 180)", "qtd": int(total_pago // 180), "icone": "escola"},
        ]

    highlights = {"contratos_qtd": 0, "alertas_qtd": 0, "diarias_total": 0.0, "diarias_qtd": 0, "maior_contrato": None}
    if DB_PATH.exists():
        conn = get_db()
        try:
            if _table_exists(conn, "contracts"):
                highlights["contratos_qtd"] = conn.execute("SELECT COUNT(*) FROM contracts").fetchone()[0]
                top_c = conn.execute(
                    "SELECT supplier, cnpj, amount, object_text FROM contracts ORDER BY amount DESC LIMIT 1"
                ).fetchone()
                if top_c:
                    highlights["maior_contrato"] = dict(top_c)
            if _table_exists(conn, "alerts"):
                highlights["alertas_qtd"] = conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
            if _table_exists(conn, "diarias"):
                row_d = conn.execute("SELECT COUNT(*), COALESCE(SUM(totalvalorpago), 0) FROM diarias").fetchone()
                highlights["diarias_qtd"] = int(row_d[0] or 0)
                highlights["diarias_total"] = float(row_d[1] or 0.0)
        finally:
            conn.close()

    return jsonify({
        "ok": True,
        "city": city,
        "total_pago": total_pago,
        "breakdown": breakdown,
        "equivalencias": equivalencias,
        "highlights": highlights,
    })


def _parse_date_to_iso(raw_text) -> str:
    """Normaliza datas DD/MM/YYYY, YYYY-MM-DD, MM/YYYY ou YYYY para chave ordenável YYYY-MM-DD."""
    s = str(raw_text or "").strip()
    if not s:
        return "9999-99-99"
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})", s)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    m = re.match(r"^(\d{2})/(\d{4})$", s)
    if m:
        return f"{m.group(2)}-{m.group(1)}-01"
    m = re.match(r"^(\d{4})$", s)
    if m:
        return f"{m.group(1)}-01-01"
    return "9999-99-99"


def _ensure_intel_tables_only(conn: sqlite3.Connection) -> None:
    """Garante apenas as tabelas intel_api_cache e supplier_intel sem depender de FTS5."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS intel_api_cache (
            cache_key TEXT PRIMARY KEY,
            provider TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            fetched_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS supplier_intel (
            cnpj TEXT PRIMARY KEY,
            razao_social TEXT,
            nome_fantasia TEXT,
            situacao_cadastral TEXT,
            data_inicio_atividade TEXT,
            capital_social REAL,
            porte TEXT,
            cnae_principal_codigo TEXT,
            cnae_principal_descricao TEXT,
            cep TEXT,
            municipio TEXT,
            uf TEXT,
            logradouro TEXT,
            qsa_json TEXT,
            provider TEXT,
            raw_json TEXT,
            updated_at TEXT
        )
    """)
    conn.commit()


def _load_local_supplier_profile(conn: sqlite3.Connection, cnpj: str) -> dict | None:
    if not cnpj or not _table_exists(conn, "supplier_intel"):
        return None
    row = conn.execute("SELECT * FROM supplier_intel WHERE cnpj = ?", (cnpj,)).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        qsa = json.loads(d.get("qsa_json") or "[]")
    except Exception:
        qsa = []
    return {
        "cnpj": d.get("cnpj") or cnpj,
        "razao_social": d.get("razao_social") or "",
        "nome_fantasia": d.get("nome_fantasia") or "",
        "situacao_cadastral": d.get("situacao_cadastral") or "",
        "data_inicio_atividade": d.get("data_inicio_atividade") or "",
        "capital_social": float(d.get("capital_social") or 0.0),
        "porte": d.get("porte") or "",
        "cnae_principal_codigo": d.get("cnae_principal_codigo") or "",
        "cnae_principal_descricao": d.get("cnae_principal_descricao") or "",
        "cep": d.get("cep") or "",
        "municipio": d.get("municipio") or "",
        "uf": d.get("uf") or "",
        "logradouro": d.get("logradouro") or "",
        "qsa": qsa,
        "provider": d.get("provider") or "Cache Local",
        "source_url": f"https://brasilapi.com.br/api/cnpj/v1/{cnpj}",
    }


def _find_cnpj_for_entity(conn: sqlite3.Connection, entidade: str, doc: str) -> str:
    import intel_br_apis

    clean = intel_br_apis.sanitize_cnpj(doc)
    if clean:
        return clean
    if not entidade:
        return ""
    term = f"%{entidade}%"
    if _table_exists(conn, "contracts"):
        r = conn.execute(
            "SELECT cnpj FROM contracts WHERE COALESCE(supplier, '') LIKE ? AND COALESCE(cnpj, '') != '' LIMIT 1",
            (term,),
        ).fetchone()
        if r:
            clean = intel_br_apis.sanitize_cnpj(r[0])
            if clean:
                return clean
    if _table_exists(conn, "public_expenses"):
        r = conn.execute(
            "SELECT cnpj_cpf FROM public_expenses WHERE COALESCE(creditor, '') LIKE ? AND COALESCE(cnpj_cpf, '') != '' LIMIT 1",
            (term,),
        ).fetchone()
        if r:
            clean = intel_br_apis.sanitize_cnpj(r[0])
            if clean:
                return clean
    return ""


def _collect_entity_records(conn: sqlite3.Connection, entidade: str, doc: str) -> dict:
    """Coleta contratos, despesas, diárias e alertas vinculados a uma entidade/CNPJ."""
    term_name = f"%{entidade}%" if entidade else ""
    term_doc = f"%{doc}%" if doc else ""

    def _match(name_col, doc_col=None):
        parts, prms = [], []
        if doc and doc_col:
            parts.append(f"COALESCE({doc_col}, '') LIKE ?")
            prms.append(term_doc)
        if entidade:
            parts.append(f"COALESCE({name_col}, '') LIKE ?")
            prms.append(term_name)
        return "(" + " OR ".join(parts) + ")", prms

    contratos = []
    if _table_exists(conn, "contracts"):
        w, p = _match("supplier", "cnpj")
        contratos = [dict(r) for r in conn.execute(f"SELECT * FROM contracts WHERE {w} ORDER BY amount DESC LIMIT 40", p).fetchall()]

    despesas = []
    if _table_exists(conn, "public_expenses"):
        parts, prms = [], []
        if doc:
            parts.append("COALESCE(cnpj_cpf, '') LIKE ?")
            prms.append(term_doc)
        if entidade:
            parts.append("COALESCE(creditor, '') LIKE ?")
            prms.append(term_name)
            exp_cols = {r[1] for r in conn.execute("PRAGMA table_info(public_expenses)").fetchall()}
            if "quem_destinou" in exp_cols:
                parts.append("COALESCE(quem_destinou, '') LIKE ?")
                prms.append(term_name)
        w, p = "(" + " OR ".join(parts) + ")", prms
        despesas = [dict(r) for r in conn.execute(f"SELECT * FROM public_expenses WHERE {w} ORDER BY amount_pago DESC LIMIT 40", p).fetchall()]

    alertas = []
    if _table_exists(conn, "alerts") and entidade:
        alertas = [dict(r) for r in conn.execute(
            "SELECT * FROM alerts WHERE COALESCE(entity, '') LIKE ? LIMIT 25",
            (term_name,),
        ).fetchall()]

    diarias = []
    if _table_exists(conn, "diarias") and entidade:
        diarias = [dict(r) for r in conn.execute(
            "SELECT * FROM diarias WHERE COALESCE(beneficiario, '') LIKE ? LIMIT 25",
            (term_name,),
        ).fetchall()]

    return {
        "contratos": contratos,
        "despesas": despesas,
        "alertas": alertas,
        "diarias": diarias,
        "totals": {
            "contratos_qtd": len(contratos),
            "contratos_valor": sum(float(c.get("amount") or 0) for c in contratos),
            "despesas_qtd": len(despesas),
            "despesas_valor": sum(float(d.get("amount_pago") or 0) for d in despesas),
            "alertas_qtd": len(alertas),
        },
    }


def _build_forensic_timeline(records: dict, profile: dict | None = None) -> list:
    """Monta linha do tempo forense cronológica (Abertura -> Contratos/Aditivos -> Pagamentos -> Diárias -> Alertas)."""
    events = []
    if profile and profile.get("data_inicio_atividade"):
        abertura = str(profile.get("data_inicio_atividade"))
        events.append({
            "data": abertura,
            "sort_key": _parse_date_to_iso(abertura),
            "tipo": "abertura",
            "tipo_label": "Abertura CNPJ",
            "titulo": f"Início das atividades — {profile.get('razao_social') or profile.get('cnpj')}",
            "detalhe": f"Situação: {profile.get('situacao_cadastral') or 'N/D'} · Capital: R$ {float(profile.get('capital_social') or 0):,.2f}",
            "valor": 0.0,
            "fonte": profile.get("provider") or "Receita Federal",
            "url": profile.get("source_url") or "",
        })

    for c in records.get("contratos") or []:
        dt = c.get("date_text") or c.get("year") or ""
        adit = (c.get("additives_summary") or "").strip()
        det = (c.get("object_text") or "")[:140]
        if adit:
            det = f"{det} | Aditivos: {adit[:80]}"
        events.append({
            "data": str(dt or "S/D"),
            "sort_key": _parse_date_to_iso(dt),
            "tipo": "contrato",
            "tipo_label": "Contrato",
            "titulo": f"Contrato {c.get('number') or 'S/N'} ({c.get('modality') or 'Licitação'})",
            "detalhe": det,
            "valor": float(c.get("amount") or 0.0),
            "fonte": c.get("organ") or c.get("organ_name") or c.get("source") or "Portal Oficial",
            "url": c.get("url") or c.get("source_url") or "",
        })

    for d in records.get("despesas") or []:
        dt = d.get("date_text") or d.get("year") or ""
        events.append({
            "data": str(dt or "S/D"),
            "sort_key": _parse_date_to_iso(dt),
            "tipo": "pagamento",
            "tipo_label": "Pagamento",
            "titulo": f"Empenho {d.get('number') or 'S/N'} — {d.get('orgao') or d.get('quem_destinou') or 'Despesa Pública'}",
            "detalhe": str(d.get("descricao") or d.get("historico") or "")[:140],
            "valor": float(d.get("amount_pago") or d.get("amount_empenhado") or 0.0),
            "fonte": d.get("source") or "Portal da Transparência",
            "url": d.get("url") or "",
        })

    for dr in records.get("diarias") or []:
        dt = dr.get("dtinicial") or dr.get("year") or ""
        events.append({
            "data": str(dt or "S/D"),
            "sort_key": _parse_date_to_iso(dt),
            "tipo": "diaria",
            "tipo_label": "Diária",
            "titulo": f"Viagem para {dr.get('destino') or 'Destino não informado'}",
            "detalhe": str(dr.get("objetivo") or dr.get("cargofuncao") or "")[:140],
            "valor": float(dr.get("totalvalorpago") or dr.get("valorpago") or 0.0),
            "fonte": dr.get("orgao") or "Portal de Diárias",
            "url": dr.get("url") or "",
        })

    for a in records.get("alertas") or []:
        dt = a.get("created_at") or ""
        events.append({
            "data": str(dt[:10] if dt else "Auditoria"),
            "sort_key": _parse_date_to_iso(dt) if dt else "9998-12-31",
            "tipo": "alerta",
            "tipo_label": f"Sinal ({a.get('level') or 'ATENÇÃO'})",
            "titulo": str(a.get("alert_type") or a.get("rule") or "Sinal de atenção"),
            "detalhe": str(a.get("reason") or "")[:160],
            "valor": 0.0,
            "fonte": "Radar Forense S.D.P",
            "url": a.get("url") or "",
        })

    events.sort(key=lambda e: e["sort_key"])
    return events


@app.route("/api/raio-x-cnpj")
def api_raio_x_cnpj():
    """Consulta CNPJ + QSA (BrasilAPI/ReceitaWS com cache SQLite) e cruza sócios/idade/endereço."""
    import intel_br_apis

    entidade = (request.args.get("entidade") or "").strip()
    raw_cnpj = (request.args.get("cnpj") or request.args.get("doc") or "").strip()
    force_refresh = request.args.get("refresh") in ("1", "true", "sim")

    if not DB_PATH.exists():
        return jsonify({"ok": False, "error": "Banco de dados local não encontrado."}), 404

    conn = get_db()
    try:
        _ensure_intel_tables_only(conn)
        cnpj = _find_cnpj_for_entity(conn, entidade, raw_cnpj)
        if not cnpj:
            return jsonify({
                "ok": True,
                "found": False,
                "cnpj": "",
                "message": "Nenhum CNPJ de 14 dígitos encontrado para esta entidade (pode ser pessoa física ou registro sem documento).",
                "profile": None,
                "risks": [],
                "shared_partners": [],
            })

        client = intel_br_apis.BrazilPublicIntelClient(conn=conn)
        profile = client.fetch_cnpj_profile(cnpj, force_refresh=force_refresh)
        offline_fallback = False
        if not profile:
            profile = _load_local_supplier_profile(conn, cnpj)
            offline_fallback = profile is not None

        if not profile:
            return jsonify({
                "ok": True,
                "found": False,
                "cnpj": cnpj,
                "message": "Não foi possível consultar o CNPJ na BrasilAPI/ReceitaWS agora (sem internet ou limite de requisições).",
                "profile": None,
                "risks": [],
                "shared_partners": [],
            })

        # Carrega outros perfis já em cache no banco local para cruzar sócios e endereços em comum
        all_profiles = [profile]
        if _table_exists(conn, "supplier_intel"):
            for r in conn.execute("SELECT * FROM supplier_intel WHERE cnpj != ? LIMIT 300", (cnpj,)).fetchall():
                other = _load_local_supplier_profile(conn, r["cnpj"])
                if other:
                    all_profiles.append(other)

        records = _collect_entity_records(conn, entidade or profile.get("razao_social") or "", cnpj)
        risks = intel_br_apis.analyze_supplier_risks(all_profiles, records["contratos"])

        # Calcula idade da empresa em relação ao contrato mais antigo
        age_info = None
        dt_abertura = intel_br_apis._parse_iso_or_br_date(profile.get("data_inicio_atividade") or "")
        if dt_abertura:
            today_days = max(0, (datetime.now() - dt_abertura).days)
            first_contract_days = None
            for c in records["contratos"]:
                dt_c = intel_br_apis._parse_iso_or_br_date(c.get("date_text") or "")
                if dt_c:
                    diff = (dt_c - dt_abertura).days
                    if first_contract_days is None or diff < first_contract_days:
                        first_contract_days = diff
            age_info = {
                "idade_atual_dias": today_days,
                "idade_atual_anos": round(today_days / 365.25, 1),
                "dias_ate_primeiro_contrato": first_contract_days,
                "alerta_recem_aberta": bool(first_contract_days is not None and 0 <= first_contract_days <= 180),
            }

        # Cruzamento explícito de sócios em comum com outras empresas da base
        target_partners = {
            re.sub(r"\s+", " ", (s.get("nome") or "").strip().upper())
            for s in (profile.get("qsa") or [])
            if len((s.get("nome") or "").strip()) >= 6
        }
        shared_partners = []
        for other in all_profiles[1:]:
            for s in (other.get("qsa") or []):
                sname = re.sub(r"\s+", " ", (s.get("nome") or "").strip().upper())
                if sname in target_partners:
                    shared_partners.append({
                        "socio": s.get("nome"),
                        "outra_empresa": other.get("razao_social") or other.get("cnpj"),
                        "outro_cnpj": other.get("cnpj"),
                    })

        return jsonify({
            "ok": True,
            "found": True,
            "offline_fallback": offline_fallback,
            "cnpj": cnpj,
            "profile": profile,
            "age_info": age_info,
            "risks": risks,
            "shared_partners": shared_partners,
        })
    finally:
        conn.close()


@app.route("/api/linha-tempo")
def api_linha_tempo():
    """Retorna a Linha do Tempo Forense cronológica de uma entidade/CNPJ."""
    entidade = (request.args.get("entidade") or "").strip()
    doc = (request.args.get("doc") or "").strip()
    if not entidade and not doc:
        return jsonify({"ok": False, "error": "Informe entidade ou doc."}), 400
    if not DB_PATH.exists():
        return jsonify({"ok": True, "entidade": entidade or doc, "events": []})

    conn = get_db()
    try:
        cnpj = _find_cnpj_for_entity(conn, entidade, doc)
        profile = _load_local_supplier_profile(conn, cnpj) if cnpj else None
        records = _collect_entity_records(conn, entidade, doc or cnpj)
        events = _build_forensic_timeline(records, profile=profile)
        return jsonify({
            "ok": True,
            "entidade": entidade or doc,
            "doc": doc or cnpj,
            "total": len(events),
            "events": events,
        })
    finally:
        conn.close()


@app.route("/api/boletim-civico", methods=["GET", "POST"])
def api_boletim_civico():
    """Gera e devolve para download imediato o Boletim Cívico (PNG WhatsApp/Insta, PDF Editorial ou HTML 9:16)."""
    import civic_studio
    import intel_br_apis

    payload = request.get_json(silent=True) or {}
    entidade = (payload.get("entidade") or request.args.get("entidade") or "").strip()
    doc = (payload.get("doc") or request.args.get("doc") or "").strip()
    formato = (payload.get("formato") or request.args.get("formato") or "png").strip().lower()
    if formato not in ("png", "pdf", "html"):
        formato = "png"

    city = load_city_info()
    city_label = f"{city.get('city_name', 'Município')} / {city.get('city_uf', '')}".strip(" /")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", (entidade or doc or "boletim")).strip("_").lower()[:40] or "entidade"

    dossier = {
        "entidade": entidade or doc or city_label,
        "doc": doc,
        "totals": {"contratos_qtd": 0, "contratos_valor": 0.0, "despesas_qtd": 0, "despesas_valor": 0.0, "alertas_qtd": 0},
        "contratos": [],
        "despesas": [],
        "alertas": [],
        "profile": None,
        "forensic_risks": [],
        "timeline": [],
    }

    if DB_PATH.exists():
        conn = get_db()
        try:
            cnpj = _find_cnpj_for_entity(conn, entidade, doc)
            profile = _load_local_supplier_profile(conn, cnpj) if cnpj else None
            records = _collect_entity_records(conn, entidade, doc or cnpj)
            forensic_risks = intel_br_apis.analyze_supplier_risks([profile], records["contratos"]) if profile else []
            dossier.update({
                "entidade": entidade or (profile.get("razao_social") if profile else doc) or city_label,
                "doc": doc or cnpj,
                "totals": records["totals"],
                "contratos": records["contratos"],
                "despesas": records["despesas"],
                "alertas": records["alertas"],
                "profile": profile,
                "forensic_risks": forensic_risks,
                "timeline": _build_forensic_timeline(records, profile=profile),
            })
        finally:
            conn.close()

    if formato == "pdf":
        pdf_bytes = civic_studio.build_dossier_pdf(dossier, city_label=city_label)
        return send_file(
            io.BytesIO(pdf_bytes),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=f"boletim_sdp_{slug}.pdf",
        )
    if formato == "html":
        html_data = {
            "generated_at": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "period_label": f"Dossiê — {dossier['entidade']}",
            "contracts_count": dossier["totals"]["contratos_qtd"],
            "contracts_total": dossier["totals"]["contratos_valor"],
            "emendas_count": dossier["totals"]["despesas_qtd"],
            "emendas_total": dossier["totals"]["despesas_valor"],
            "alerts_count": dossier["totals"]["alertas_qtd"] + len(dossier["forensic_risks"]),
            "gazettes_count": len(dossier["timeline"]),
            "top_contracts": dossier["contratos"][:5],
        }
        html_str = civic_studio.render_civic_reel_html(html_data, style="casino_editorial")
        return send_file(
            io.BytesIO(html_str.encode("utf-8")),
            mimetype="text/html; charset=utf-8",
            as_attachment=True,
            download_name=f"boletim_sdp_{slug}.html",
        )

    png_bytes = civic_studio.build_dossier_card_png(dossier, city_label=city_label)
    return send_file(
        io.BytesIO(png_bytes),
        mimetype="image/png",
        as_attachment=True,
        download_name=f"card_sdp_{slug}.png",
    )


@app.route("/api/rede-conexoes")
def api_rede_conexoes():
    """Monta grafo de conexões (Empresas <-> Sócios em comum / CEP compartilhado / Top Concentração)."""
    if not DB_PATH.exists():
        return jsonify({"ok": True, "nodes": [], "edges": [], "clusters": [], "stats": {}})

    conn = get_db()
    try:
        nodes = []
        edges = []
        node_ids = set()
        clusters = []

        def _add_node(nid, label, kind, value=0.0, doc=""):
            if nid in node_ids:
                return
            node_ids.add(nid)
            nodes.append({"id": nid, "label": label, "kind": kind, "value": float(value or 0.0), "doc": doc})

        # 1) Cruzamento de sócios e CEPs em supplier_intel (se existir)
        partners_map = {}
        cep_map = {}
        if _table_exists(conn, "supplier_intel"):
            for r in conn.execute("SELECT cnpj, razao_social, cep, logradouro, qsa_json FROM supplier_intel LIMIT 400").fetchall():
                cnpj = r["cnpj"] or ""
                raz = (r["razao_social"] or cnpj)[:42]
                try:
                    qsa = json.loads(r["qsa_json"] or "[]")
                except Exception:
                    qsa = []
                for s in qsa:
                    nome = re.sub(r"\s+", " ", (s.get("nome") or "").strip().upper())
                    if len(nome) >= 6:
                        partners_map.setdefault(nome, []).append((cnpj, raz))
                cep = (r["cep"] or "").strip()
                if cep:
                    cep_map.setdefault(cep, []).append((cnpj, raz))

        shared_partners_count = 0
        for socio, emps in partners_map.items():
            uniq = list({c: raz for c, raz in emps}.items())
            if len(uniq) >= 2:
                shared_partners_count += 1
                sid = f"socio:{socio}"
                _add_node(sid, socio[:32], "socio")
                clusters.append({
                    "tipo": "Sócio em comum",
                    "chave": socio,
                    "empresas": [{"cnpj": c, "nome": rz} for c, rz in uniq],
                })
                for c, rz in uniq:
                    eid = f"emp:{c}"
                    _add_node(eid, rz, "empresa", doc=c)
                    edges.append({"source": sid, "target": eid, "label": "Sócio"})

        shared_ceps_count = 0
        for cep, emps in cep_map.items():
            uniq = list({c: raz for c, raz in emps}.items())
            if len(uniq) >= 2:
                shared_ceps_count += 1
                cid = f"cep:{cep}"
                _add_node(cid, f"CEP {cep}", "endereco")
                clusters.append({
                    "tipo": "Endereço compartilhado",
                    "chave": f"CEP {cep}",
                    "empresas": [{"cnpj": c, "nome": rz} for c, rz in uniq],
                })
                for c, rz in uniq:
                    eid = f"emp:{c}"
                    _add_node(eid, rz, "empresa", doc=c)
                    edges.append({"source": cid, "target": eid, "label": "Mesmo CEP"})

        # 2) Fallback / Complemento: Top fornecedores concentrados por órgão em contracts
        if len(edges) < 4 and _table_exists(conn, "contracts"):
            cols = {r[1] for r in conn.execute("PRAGMA table_info(contracts)").fetchall()}
            org_col = "organ" if "organ" in cols else "organ_name"
            rows = conn.execute(
                f"""
                SELECT COALESCE(NULLIF(TRIM({org_col}), ''), COALESCE(NULLIF(TRIM(source), ''), 'Prefeitura')) AS orgao,
                       COALESCE(NULLIF(TRIM(supplier), ''), 'Fornecedor') AS supplier,
                       COALESCE(cnpj, '') AS cnpj,
                       SUM(COALESCE(amount, 0)) AS total_val,
                       COUNT(*) AS qtd
                FROM contracts
                WHERE COALESCE(amount, 0) > 0
                GROUP BY orgao, supplier, cnpj
                ORDER BY total_val DESC
                LIMIT 12
                """
            ).fetchall()
            for r in rows:
                org = r["orgao"][:32]
                sup = r["supplier"][:36]
                oid = f"org:{org}"
                eid = f"emp:{r['cnpj'] or sup}"
                _add_node(oid, org, "orgao")
                _add_node(eid, sup, "empresa", value=r["total_val"], doc=r["cnpj"])
                edges.append({"source": oid, "target": eid, "label": f"{r['qtd']} contrato(s)", "value": float(r["total_val"] or 0)})

        return jsonify({
            "ok": True,
            "nodes": nodes[:40],
            "edges": edges[:60],
            "clusters": clusters[:20],
            "stats": {
                "nodes": len(nodes),
                "edges": len(edges),
                "socios_em_comum": shared_partners_count,
                "ceps_compartilhados": shared_ceps_count,
            },
        })
    finally:
        conn.close()


@app.route("/api/cidade-config", methods=["GET", "POST"])
def api_cidade_config():
    """Lê ou atualiza a configuração do município (config_cidade.json) para uso multi-cidade."""
    if request.method == "GET":
        return jsonify({"ok": True, "config": load_city_info()})

    data = request.get_json(silent=True) or {}
    current = load_city_info()
    allowed_fields = (
        "city_name",
        "city_uf",
        "city_ibge",
        "subtitulo_app",
        "prefeitura_nome",
        "camara_nome",
        "portal_prefeitura_base",
        "portal_camara_base",
    )
    for field in allowed_fields:
        if field in data and str(data[field]).strip():
            val = str(data[field]).strip()
            if field == "city_uf":
                val = val.upper()[:2]
            current[field] = val

    target_path = BASE_DIR / "config_cidade.json"
    target_path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
    return jsonify({"ok": True, "config": current, "saved_to": str(target_path)})


def _extract_location_hint(text: str) -> str:
    """Extrai indicação de bairro, vila, distrito ou logradouro do texto do objeto de uma obra."""
    raw = str(text or "")
    m = re.search(
        r"\b(?:bairro|distrito|vila|conjunto|residencial|setor|loteamento|rua|avenida|av\.|praça|praca)\s+([A-ZÀ-Úa-zà-ú0-9][A-ZÀ-Úa-zà-ú0-9\s\-]{2,34})",
        raw,
        flags=re.IGNORECASE,
    )
    if not m:
        return ""
    hint = re.split(r"[,.;/\(\)\-\n]|(?:\s+(?:no|na|em|do|da|de|neste|nesta|município|municipio|para|com)\s+)", m.group(1), maxsplit=1)[0]
    return hint.strip()


@app.route("/api/mapa-obras")
def api_mapa_obras():
    """Retorna obras, convênios e contratos de infraestrutura (CEMEI, creche, PSF, UBS, reformas) para o Mapa."""
    city = load_city_info()
    city_query = f"{city.get('city_name', 'Pirapora')}, {city.get('city_uf', 'MG')}, Brasil"
    items = []
    seen_keys = set()

    work_keywords = (
        "obra", "cemei", "creche", "psf", "ubs", "unidade básica", "unidade basica",
        "pavimenta", "reforma", "constru", "amplia", "escola", "posto", "asfalt",
        "drenagem", "praça", "praca", "quadra", "engenharia", "infraestrutura", "edifica",
    )

    if DB_PATH.exists():
        conn = get_db()
        try:
            if _table_exists(conn, "obras"):
                for r in conn.execute("SELECT * FROM obras ORDER BY COALESCE(valor, 0) DESC LIMIT 150").fetchall():
                    d = dict(r)
                    titulo = d.get("objeto") or d.get("descricao") or "Obra pública municipal"
                    local = d.get("local") or d.get("bairro") or d.get("endereco") or _extract_location_hint(titulo)
                    key = ("obra", str(d.get("numeroobra") or d.get("id") or titulo[:40]))
                    seen_keys.add(key)
                    items.append({
                        "origem": "obra",
                        "id": d.get("id"),
                        "numero": d.get("numeroobra") or d.get("numero") or "S/N",
                        "titulo": titulo,
                        "empresa": d.get("contratado") or d.get("empresa") or "Não informado",
                        "cnpj": d.get("cnpj") or "",
                        "valor": float(d.get("valor") or 0.0),
                        "situacao": d.get("situacao") or d.get("status") or "Em acompanhamento",
                        "local": local,
                        "data": d.get("datainicio") or d.get("date_text") or d.get("year") or "",
                        "url": d.get("url") or "",
                        "lat": d.get("lat"),
                        "lon": d.get("lon"),
                    })

            if _table_exists(conn, "contracts"):
                like_sql = " OR ".join("LOWER(COALESCE(object_text, '')) LIKE ?" for _ in work_keywords)
                rows = conn.execute(
                    f"SELECT * FROM contracts WHERE {like_sql} ORDER BY COALESCE(amount, 0) DESC LIMIT 120",
                    [f"%{kw}%" for kw in work_keywords],
                ).fetchall()
                for r in rows:
                    d = dict(r)
                    titulo = d.get("object_text") or "Contrato de obra/infraestrutura"
                    key = ("contrato", str(d.get("number") or d.get("id") or titulo[:40]))
                    if key in seen_keys:
                        continue
                    seen_keys.add(key)
                    local = _extract_location_hint(titulo)
                    items.append({
                        "origem": "contrato_obra",
                        "id": d.get("id"),
                        "numero": d.get("number") or "S/N",
                        "titulo": titulo,
                        "empresa": d.get("supplier") or "Não informado",
                        "cnpj": d.get("cnpj") or "",
                        "valor": float(d.get("amount") or 0.0),
                        "situacao": d.get("modality") or "Contrato vigente",
                        "local": local,
                        "data": d.get("date_text") or d.get("year") or "",
                        "url": d.get("url") or d.get("source_url") or "",
                        "lat": None,
                        "lon": None,
                    })

            if _table_exists(conn, "convenios"):
                like_sql = " OR ".join("LOWER(COALESCE(objeto, '')) LIKE ?" for _ in work_keywords)
                rows = conn.execute(
                    f"SELECT * FROM convenios WHERE {like_sql} ORDER BY COALESCE(valor, 0) DESC LIMIT 60",
                    [f"%{kw}%" for kw in work_keywords],
                ).fetchall()
                for r in rows:
                    d = dict(r)
                    titulo = d.get("objeto") or "Convênio de obra/equipamento público"
                    local = _extract_location_hint(titulo)
                    items.append({
                        "origem": "convenio_obra",
                        "id": d.get("id"),
                        "numero": d.get("numeroconvenio") or "S/N",
                        "titulo": titulo,
                        "empresa": d.get("beneficiario") or d.get("instit") or "Convênio Público",
                        "cnpj": "",
                        "valor": float(d.get("valor") or 0.0),
                        "situacao": d.get("situacao") or "Convênio",
                        "local": local,
                        "data": d.get("year") or "",
                        "url": d.get("url") or "",
                        "lat": None,
                        "lon": None,
                    })
        finally:
            conn.close()

    total_valor = sum(float(it.get("valor") or 0.0) for it in items)
    return jsonify({
        "ok": True,
        "city": city,
        "city_query": city_query,
        "total": len(items),
        "total_valor": total_valor,
        "items": items,
    })


@app.route("/api/obra-dossie")
def api_obra_dossie():
    """Conecta uma obra ponta a ponta: Origem do dinheiro (emendas/convênios), empenhos, pagamentos, diário e notícias."""
    from urllib.parse import quote_plus

    titulo = (request.args.get("titulo") or "").strip()
    empresa = (request.args.get("empresa") or "").strip()
    cnpj = (request.args.get("cnpj") or "").strip()
    local = (request.args.get("local") or "").strip()
    valor_obra = float(request.args.get("valor") or 0.0)
    situacao = (request.args.get("situacao") or "Em acompanhamento").strip()

    city = load_city_info()
    city_name = city.get("city_name") or "Município"
    city_uf = city.get("city_uf") or ""
    stopwords = {"obra", "obras", "construcao", "construção", "reforma", "municipio", "município", "prefeitura", "para", "com", "dos", "das", "bairro"}
    tokens = [
        t for t in re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]{4,}", f"{titulo} {local}")
        if t.lower() not in stopwords
    ][:4]

    emendas_rel = []
    convenios_rel = []
    despesas_rel = []
    contratos_rel = []
    diarios_rel = []

    if DB_PATH.exists():
        conn = get_db()
        try:
            if empresa or cnpj:
                rec = _collect_entity_records(conn, empresa, cnpj)
                despesas_rel = rec["despesas"][:20]
                contratos_rel = rec["contratos"][:10]

            if tokens and _table_exists(conn, "emendas"):
                clauses = ["(COALESCE(objeto, '') LIKE ? OR COALESCE(beneficiario, '') LIKE ?)" for _ in tokens]
                params = []
                for tok in tokens:
                    params.extend([f"%{tok}%", f"%{tok}%"])
                emendas_rel = [dict(r) for r in conn.execute(
                    f"SELECT * FROM emendas WHERE {' OR '.join(clauses)} ORDER BY COALESCE(valor, 0) DESC LIMIT 12",
                    params,
                ).fetchall()]

            if tokens and _table_exists(conn, "convenios"):
                clauses = ["(COALESCE(objeto, '') LIKE ? OR COALESCE(emendas_resumo, '') LIKE ?)" for _ in tokens]
                params = []
                for tok in tokens:
                    params.extend([f"%{tok}%", f"%{tok}%"])
                convenios_rel = [dict(r) for r in conn.execute(
                    f"SELECT * FROM convenios WHERE {' OR '.join(clauses)} ORDER BY COALESCE(valor, 0) DESC LIMIT 10",
                    params,
                ).fetchall()]

            if (tokens or empresa) and _table_exists(conn, "gazettes"):
                search_terms = tokens[:2] + ([empresa] if empresa else [])
                clauses = ["(COALESCE(title, '') LIKE ? OR COALESCE(excerpt, '') LIKE ?)" for _ in search_terms]
                params = []
                for tok in search_terms:
                    params.extend([f"%{tok}%", f"%{tok}%"])
                diarios_rel = [dict(r) for r in conn.execute(
                    f"SELECT published, title, organ, excerpt, url FROM gazettes WHERE {' OR '.join(clauses)} ORDER BY published DESC LIMIT 8",
                    params,
                ).fetchall()]
        finally:
            conn.close()

    total_empenhado = sum(float(d.get("amount_empenhado") or 0.0) for d in despesas_rel)
    total_pago = sum(float(d.get("amount_pago") or 0.0) for d in despesas_rel)
    total_emendas = sum(float(e.get("valor") or 0.0) for e in emendas_rel)
    pct_pago = round((total_pago / valor_obra * 100.0), 1) if valor_obra > 0 else 0.0

    q_news = quote_plus(f"{titulo[:70]} {local} {city_name} {city_uf}".strip())
    portal_base = (city.get("portal_prefeitura_base") or "").strip()
    news_links = [
        {"label": f"Buscar notícias sobre esta obra em {city_name}", "url": f"https://www.google.com/search?q={q_news}&tbm=nws"},
        {"label": "Buscar no Google (site oficial da Prefeitura / web)", "url": f"https://www.google.com/search?q={q_news}"},
    ]
    if portal_base:
        news_links.append({"label": "Abrir Portal da Transparência da Prefeitura", "url": portal_base})

    return jsonify({
        "ok": True,
        "obra": {
            "titulo": titulo,
            "empresa": empresa,
            "cnpj": cnpj,
            "local": local,
            "valor": valor_obra,
            "situacao": situacao,
        },
        "financeiro": {
            "valor_obra": valor_obra,
            "total_empenhado": total_empenhado,
            "total_pago": total_pago,
            "saldo_a_pagar": max(0.0, valor_obra - total_pago) if valor_obra > 0 else 0.0,
            "pct_pago": min(100.0, pct_pago),
            "total_emendas": total_emendas,
        },
        "emendas": emendas_rel,
        "convenios": convenios_rel,
        "despesas": despesas_rel,
        "contratos": contratos_rel,
        "diarios": diarios_rel,
        "news_links": news_links,
    })


@app.route("/api/gerar-pedido-lai", methods=["POST"])
def api_gerar_pedido_lai():
    """Gera minuta formal de Pedido de Informação (LAI 12.527/2011), Ouvidoria ou Representação MP/TCE."""
    import civic_studio

    data = request.get_json(silent=True) or {}
    entidade = (data.get("entidade") or "").strip() or "Entidade/Contrato não especificado"
    doc = (data.get("doc") or "").strip()
    tipo = (data.get("tipo") or "lai").strip().lower()
    if tipo not in ("lai", "ouvidoria", "mp_tce"):
        tipo = "lai"

    city = load_city_info()
    cidade_uf = f"{city.get('city_name', 'Município')}/{city.get('city_uf', '')}".strip("/")
    prefeitura = city.get("prefeitura_nome") or f"Prefeitura Municipal de {city.get('city_name', 'Município')}"
    hoje = datetime.now().strftime("%d/%m/%Y")

    tot_contratos = 0
    val_contratos = 0.0
    tot_pago = 0.0
    fontes = []
    resumo_itens = []

    if DB_PATH.exists():
        conn = get_db()
        try:
            records = _collect_entity_records(conn, entidade, doc)
            tot_contratos = records["totals"]["contratos_qtd"]
            val_contratos = records["totals"]["contratos_valor"]
            tot_pago = records["totals"]["despesas_valor"]
            for c in records["contratos"][:5]:
                resumo_itens.append(
                    f"- Contrato {c.get('number') or 'S/N'} ({c.get('date_text') or c.get('year') or 'S/D'}): "
                    f"{civic_studio.format_brl(c.get('amount', 0))} — {str(c.get('object_text') or '')[:120]}"
                )
                if c.get("url") or c.get("source_url"):
                    fontes.append(c.get("url") or c.get("source_url"))
            for a in records["alertas"][:4]:
                resumo_itens.append(f"- Sinal de atenção [{a.get('level') or 'ATENÇÃO'}]: {a.get('rule') or ''} — {a.get('reason') or ''}")
        finally:
            conn.close()

    bloco_itens = "\n".join(resumo_itens) if resumo_itens else f"- Registro consultado: {entidade}" + (f" (CNPJ/Doc: {doc})" if doc else "")
    bloco_fontes = "\n".join(f"- {u}" for u in dict.fromkeys(fontes) if u) or f"- Portal da Transparência: {city.get('portal_prefeitura_base') or 'Portal Oficial do Município'}"

    if tipo == "ouvidoria":
        titulo = f"Manifestação à Ouvidoria Municipal — {entidade}"
        texto = (
            f"À OUVIDORIA MUNICIPAL DE {cidade_uf.upper()}\n"
            f"Data: {hoje}\n\n"
            f"Assunto: Solicitação de esclarecimentos e fiscalização — {entidade}" + (f" (CNPJ/CPF: {doc})" if doc else "") + "\n\n"
            f"Prezados(as),\n\n"
            f"No exercício do controle social assegurado pela Constituição Federal (art. 37) e pela Lei nº 13.460/2017, "
            f"solicito esclarecimentos sobre a execução, medições e comprovação da entrega dos serviços/obras vinculados a:\n\n"
            f"Entidade / Alvo: {entidade}\n"
            f"Documento: {doc or 'Não informado'}\n"
            f"Volume mapeado: {tot_contratos} contrato(s) ({civic_studio.format_brl(val_contratos)}) | Pago: {civic_studio.format_brl(tot_pago)}\n\n"
            f"REGISTROS DE REFERÊNCIA:\n{bloco_itens}\n\n"
            f"PEDIDOS OBJETIVOS:\n"
            f"1. Confirmação do andamento físico atual e fiscal responsável pela fiscalização do contrato/obra;\n"
            f"2. Disponibilização das notas fiscais, boletins de medição e eventuais termos aditivos;\n"
            f"3. Prazo previsto para conclusão ou justificativa formal em caso de atraso.\n\n"
            f"FONTES OFICIAIS CONSULTADAS:\n{bloco_fontes}\n\n"
            f"Atenciosamente,\n[SEU NOME COMPLETO]\n[SEU E-MAIL OU TELEFONE PARA RESPOSTA]\n"
        )
    elif tipo == "mp_tce":
        titulo = f"Notícia de Fato / Representação Cidadã (MP / TCE) — {entidade}"
        texto = (
            f"AO MINISTÉRIO PÚBLICO / TRIBUNAL DE CONTAS DO ESTADO ({city.get('city_uf', 'UF')})\n"
            f"Município de referência: {cidade_uf} | Data: {hoje}\n\n"
            f"Assunto: Encaminhamento de evidências públicas para verificação preliminar — {entidade}\n\n"
            f"Excelentíssimo(a) Senhor(a) Promotor(a) / Conselheiro(a),\n\n"
            f"Com fundamento no art. 5º, inciso XXXIV, alínea 'a', e art. 74, § 2º, da Constituição Federal, encaminho "
            f"para análise e eventual apuração preliminar os seguintes registros públicos coletados em fontes oficiais de {cidade_uf}:\n\n"
            f"Entidade / Fornecedor: {entidade}\n"
            f"CNPJ / Documento: {doc or 'Não informado'}\n"
            f"Totais consolidados: {tot_contratos} contrato(s) somando {civic_studio.format_brl(val_contratos)} | Pagamentos: {civic_studio.format_brl(tot_pago)}\n\n"
            f"EVIDÊNCIAS E SINAIS IDENTIFICADOS:\n{bloco_itens}\n\n"
            f"FONTES PRIMÁRIAS VERIFICÁVEIS:\n{bloco_fontes}\n\n"
            f"Ressalta-se que os dados acima são públicos e encaminhados para conferência técnica pelos órgãos de controle.\n\n"
            f"Respeitosamente,\n[SEU NOME COMPLETO / OU PROTOCOLO ANÔNIMO SE PERMITIDO PELO CANAL]\n"
        )
    else:
        titulo = f"Pedido de Acesso à Informação (LAI — Lei 12.527/2011) — {entidade}"
        texto = (
            f"PEDIDO DE ACESSO À INFORMAÇÃO (e-SIC / LEI Nº 12.527/2011)\n"
            f"Órgão destinatário: {prefeitura} ({cidade_uf})\n"
            f"Data: {hoje}\n\n"
            f"Com fundamento no art. 5º, inciso XXXIII, da Constituição Federal e nos arts. 10 e 11 da Lei nº 12.527/2011 "
            f"(Lei de Acesso à Informação), solicito, em formato aberto/digital, os documentos abaixo referentes a:\n\n"
            f"Entidade / Contratado: {entidade}\n"
            f"CNPJ / Documento: {doc or 'Não informado'}\n"
            f"Resumo na base pública: {tot_contratos} contrato(s) ({civic_studio.format_brl(val_contratos)}) | Pago: {civic_studio.format_brl(tot_pago)}\n\n"
            f"REGISTROS DE REFERÊNCIA:\n{bloco_itens}\n\n"
            f"DOCUMENTOS SOLICITADOS:\n"
            f"1. Cópia integral do processo licitatório ou justificativa de dispensa/inexigibilidade;\n"
            f"2. Cópia do contrato original e de todos os termos aditivos firmados;\n"
            f"3. Relação completa de empenhos, liquidações, notas fiscais e boletins de medição pagos;\n"
            f"4. Nome do fiscal do contrato e relatório de comprovação da entrega do objeto.\n\n"
            f"FONTES OFICIAIS CONSULTADAS:\n{bloco_fontes}\n\n"
            f"Prazo legal de resposta: até 20 (vinte) dias (art. 11, § 1º, Lei 12.527/2011).\n\n"
            f"Atenciosamente,\n[SEU NOME COMPLETO]\n[SEU E-MAIL PARA RECEBER A RESPOSTA]\n"
        )

    return jsonify({"ok": True, "tipo": tipo, "titulo": titulo, "texto": texto})


# ============================================================
# VOZ DA RUA (ZELADORIA CIDADÃ) & FILA DE MODERAÇÃO EDITORIAL
# ============================================================

ZELADORIA_CATEGORIES = {
    "buraco_asfalto": ("Buraco / Asfalto", ["asfalto", "pavimenta", "tapa-buraco", "tapa buraco", "recapeamento", "via", "rua"]),
    "mato_poda": ("Mato alto / Poda", ["limpeza", "roçagem", "rocagem", "poda", "capina", "lote", "urbana"]),
    "alagamento": ("Alagamento / Drenagem", ["drenagem", "bueiro", "galeria", "chuva", "alagamento", "esgoto"]),
    "plantio_arvore": ("Plantio de árvore / Praça", ["arboriza", "árvore", "arvore", "praça", "praca", "jardim", "meio ambiente"]),
    "iluminacao": ("Iluminação pública", ["ilumina", "poste", "lâmpada", "lampada", "led", "energia"]),
    "obra_parada": ("Obra parada / Reforma", ["obra", "constru", "reforma", "creche", "cemei", "psf", "ubs", "escola"]),
    "outros": ("Outros serviços urbanos", ["manuten", "zeladoria", "serviço", "servico"]),
}

ZELADORIA_VALID_STATUS = ("pendente", "aprovado", "publicado", "resolvido", "rejeitado")
_ZELADORIA_IMG_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
_ZELADORIA_VID_EXTS = {".mp4", ".mov", ".webm"}
_ZELADORIA_MAX_BYTES = 25 * 1024 * 1024


def _ensure_zeladoria_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS zeladoria_relatos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            protocolo TEXT UNIQUE NOT NULL,
            categoria TEXT NOT NULL,
            bairro TEXT NOT NULL,
            endereco TEXT,
            descricao TEXT NOT NULL,
            media_filename TEXT,
            media_type TEXT,
            status TEXT NOT NULL DEFAULT 'pendente',
            legenda_editorial TEXT,
            gasto_relacionado_valor REAL DEFAULT 0,
            gasto_relacionado_resumo TEXT,
            notas_moderacao TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)
    conn.commit()


def _save_zeladoria_media(file_storage) -> tuple[str, str]:
    """Salva foto (removendo EXIF/GPS via Pillow) ou vídeo curto em ZELADORIA_MEDIA_DIR."""
    if not file_storage or not getattr(file_storage, "filename", ""):
        return "", ""
    ext = Path(file_storage.filename).suffix.lower()
    if ext not in _ZELADORIA_IMG_EXTS and ext not in _ZELADORIA_VID_EXTS:
        raise ValueError("Formato de mídia não suportado. Envie JPG, PNG, WEBP, MP4, MOV ou WEBM.")

    raw_bytes = file_storage.read(_ZELADORIA_MAX_BYTES + 1)
    if len(raw_bytes) > _ZELADORIA_MAX_BYTES:
        raise ValueError("Arquivo excede o limite de 25 MB.")
    if not raw_bytes:
        return "", ""

    ZELADORIA_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = ZELADORIA_MEDIA_DIR / safe_name

    if ext in _ZELADORIA_IMG_EXTS:
        from PIL import Image

        with Image.open(io.BytesIO(raw_bytes)) as img:
            # Re-salva sem metadados EXIF/GPS para proteger o anonimato do cidadão
            clean_img = img.convert("RGB") if ext in (".jpg", ".jpeg") and img.mode != "RGB" else img.copy()
            fmt = "JPEG" if ext in (".jpg", ".jpeg") else ("PNG" if ext == ".png" else "WEBP")
            clean_img.save(dest, format=fmt, optimize=True)
        return safe_name, "image"

    dest.write_bytes(raw_bytes)
    return safe_name, "video"


def _cross_zeladoria_with_budget(conn: sqlite3.Connection, categoria: str, bairro: str) -> tuple[float, str]:
    """Cruza a categoria/bairro do relato com contratos públicos na base local."""
    import civic_studio

    _, keywords = ZELADORIA_CATEGORIES.get(categoria, ZELADORIA_CATEGORIES["outros"])
    if not _table_exists(conn, "contracts"):
        return 0.0, "Sem tabela de contratos carregada na base local."

    clauses = ["LOWER(COALESCE(object_text, '')) LIKE ?" for _ in keywords]
    params = [f"%{kw}%" for kw in keywords]
    if bairro and len(bairro.strip()) >= 4:
        clauses.append("LOWER(COALESCE(object_text, '')) LIKE ?")
        params.append(f"%{bairro.strip().lower()}%")

    rows = conn.execute(
        f"SELECT number, supplier, amount, object_text FROM contracts WHERE {' OR '.join(clauses)} ORDER BY COALESCE(amount, 0) DESC LIMIT 20",
        params,
    ).fetchall()
    if not rows:
        return 0.0, "Nenhum contrato específico localizado com essas palavras-chave na base."

    total = sum(float(r["amount"] or 0.0) for r in rows)
    top = rows[0]
    resumo = (
        f"{len(rows)} contrato(s) relacionado(s) somando {civic_studio.format_brl(total)}. "
        f"Maior: {top['number'] or 'S/N'} ({top['supplier'] or 'Fornecedor'}) — {civic_studio.format_brl(top['amount'] or 0)}."
    )
    return total, resumo


def _build_zeladoria_caption(
    city: dict,
    protocolo: str,
    categoria_label: str,
    bairro: str,
    endereco: str,
    descricao: str,
    gasto_val: float,
    gasto_resumo: str,
) -> str:
    import civic_studio

    cidade = city.get("city_name") or "Município"
    uf = city.get("city_uf") or ""
    tag_cidade = re.sub(r"[^A-Za-z0-9]", "", cidade)
    local_str = f"Bairro {bairro}" + (f" ({endereco})" if endereco else "")
    bloco_gasto = (
        f"No Portal da Transparência constam {civic_studio.format_brl(gasto_val)} em contratos ligados à área ({gasto_resumo})"
        if gasto_val > 0
        else "Aguardando esclarecimentos e previsão de atendimento no Portal da Transparência."
    )
    return (
        f"[{categoria_label.upper()}] {local_str} — {cidade}/{uf}\n\n"
        f"Relato anônimo recebido pela comunidade ({protocolo}):\n"
        f"\"{descricao.strip()}\"\n\n"
        f"Cruzamento S.D.P.: {bloco_gasto}\n\n"
        f"Utilidade pública: registro encaminhado para revisão editorial antes da publicação.\n"
        f"#SeguindoDinheiroPublico #{tag_cidade} #ZeladoriaUrbana #TransparenciaCidada"
    )


def _serialize_zeladoria_row(row: sqlite3.Row) -> dict:
    d = dict(row)
    cat_key = d.get("categoria") or "outros"
    d["categoria_label"] = ZELADORIA_CATEGORIES.get(cat_key, ZELADORIA_CATEGORIES["outros"])[0]
    fname = d.get("media_filename") or ""
    d["media_url"] = f"/api/zeladoria/midia/{fname}" if fname else ""
    return d


@app.route("/api/zeladoria", methods=["GET", "POST"])
def api_zeladoria():
    """Lista relatos de zeladoria (GET) ou registra novo relato anônimo sempre em status 'pendente' (POST)."""
    if request.method == "GET":
        status_filter = (request.args.get("status") or "").strip().lower()
        cat_filter = (request.args.get("categoria") or "").strip().lower()
        if not DB_PATH.exists():
            return jsonify({"ok": True, "items": [], "counts": {"total": 0, "pendente": 0, "aprovado": 0, "publicado": 0, "resolvido": 0, "rejeitado": 0}})

        conn = get_db()
        try:
            _ensure_zeladoria_schema(conn)
            where, params = [], []
            if status_filter and status_filter in ZELADORIA_VALID_STATUS:
                where.append("status = ?")
                params.append(status_filter)
            if cat_filter and cat_filter in ZELADORIA_CATEGORIES:
                where.append("categoria = ?")
                params.append(cat_filter)
            where_sql = ("WHERE " + " AND ".join(where)) if where else ""
            rows = conn.execute(f"SELECT * FROM zeladoria_relatos {where_sql} ORDER BY id DESC LIMIT 100", params).fetchall()
            counts = {st: 0 for st in ZELADORIA_VALID_STATUS}
            for r in conn.execute("SELECT status, COUNT(*) AS qtd FROM zeladoria_relatos GROUP BY status").fetchall():
                if r["status"] in counts:
                    counts[r["status"]] = int(r["qtd"] or 0)
            counts["total"] = sum(counts.values())
            return jsonify({
                "ok": True,
                "items": [_serialize_zeladoria_row(r) for r in rows],
                "counts": counts,
                "categories": [{"key": k, "label": v[0]} for k, v in ZELADORIA_CATEGORIES.items()],
            })
        finally:
            conn.close()

    # POST: aceita multipart/form-data (com foto/vídeo) ou JSON
    is_multipart = bool(request.content_type and "multipart/form-data" in request.content_type.lower())
    payload = request.form if is_multipart else (request.get_json(silent=True) or {})
    categoria = (payload.get("categoria") or "outros").strip().lower()
    if categoria not in ZELADORIA_CATEGORIES:
        categoria = "outros"
    bairro = (payload.get("bairro") or "").strip()
    endereco = (payload.get("endereco") or "").strip()
    descricao = (payload.get("descricao") or "").strip()

    if len(bairro) < 2 or len(descricao) < 5:
        return jsonify({"ok": False, "error": "Informe o bairro e uma descrição curta do problema (mín. 5 caracteres)."}), 400

    media_filename, media_type = "", ""
    if is_multipart and "media" in request.files:
        try:
            media_filename, media_type = _save_zeladoria_media(request.files["media"])
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400

    conn = get_db()
    try:
        _ensure_zeladoria_schema(conn)
        gasto_val, gasto_resumo = _cross_zeladoria_with_budget(conn, categoria, bairro)
        city = load_city_info()
        cat_label = ZELADORIA_CATEGORIES[categoria][0]
        protocolo = f"RUA-{datetime.now().year}-{uuid.uuid4().hex[:4].upper()}"
        legenda = _build_zeladoria_caption(city, protocolo, cat_label, bairro, endereco, descricao, gasto_val, gasto_resumo)
        now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cur = conn.execute(
            """
            INSERT INTO zeladoria_relatos (
                protocolo, categoria, bairro, endereco, descricao,
                media_filename, media_type, status, legenda_editorial,
                gasto_relacionado_valor, gasto_relacionado_resumo, notas_moderacao,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'pendente', ?, ?, ?, '', ?, ?)
            """,
            (protocolo, categoria, bairro, endereco, descricao, media_filename, media_type, legenda, gasto_val, gasto_resumo, now_iso, now_iso),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM zeladoria_relatos WHERE id = ?", (cur.lastrowid,)).fetchone()
        return jsonify({"ok": True, "item": _serialize_zeladoria_row(row)}), 201
    finally:
        conn.close()


@app.route("/api/zeladoria/<int:relato_id>/moderar", methods=["POST", "PATCH"])
def api_zeladoria_moderar(relato_id: int):
    """Atualiza status, legenda editorial e notas de moderação (revisão humana obrigatória)."""
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip().lower()
    if new_status and new_status not in ZELADORIA_VALID_STATUS:
        return jsonify({"ok": False, "error": "Status de moderação inválido."}), 400

    conn = get_db()
    try:
        _ensure_zeladoria_schema(conn)
        row = conn.execute("SELECT * FROM zeladoria_relatos WHERE id = ?", (relato_id,)).fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Relato não encontrado."}), 404

        status_final = new_status or row["status"]
        legenda_final = data["legenda_editorial"] if "legenda_editorial" in data else row["legenda_editorial"]
        notas_final = data["notas_moderacao"] if "notas_moderacao" in data else row["notas_moderacao"]
        now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn.execute(
            "UPDATE zeladoria_relatos SET status = ?, legenda_editorial = ?, notas_moderacao = ?, updated_at = ? WHERE id = ?",
            (status_final, legenda_final, notas_final, now_iso, relato_id),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM zeladoria_relatos WHERE id = ?", (relato_id,)).fetchone()
        return jsonify({"ok": True, "item": _serialize_zeladoria_row(updated)})
    finally:
        conn.close()


@app.route("/api/zeladoria/midia/<path:filename>")
def api_zeladoria_midia(filename: str):
    """Serve foto ou vídeo anexado a um relato de zeladoria com sanitização de caminho."""
    safe_name = Path(filename).name
    target = (ZELADORIA_MEDIA_DIR / safe_name).resolve()
    if not safe_name or target.parent != ZELADORIA_MEDIA_DIR.resolve() or not target.exists():
        return jsonify({"ok": False, "error": "Mídia não encontrada."}), 404
    return send_file(target)


@app.route("/api/zeladoria/<int:relato_id>/card")
def api_zeladoria_card(relato_id: int):
    """Gera Card PNG 1080x1350 pronto para Instagram/WhatsApp a partir de um relato revisado."""
    import civic_studio

    if not DB_PATH.exists():
        return jsonify({"ok": False, "error": "Banco não encontrado."}), 404
    conn = get_db()
    try:
        _ensure_zeladoria_schema(conn)
        row = conn.execute("SELECT * FROM zeladoria_relatos WHERE id = ?", (relato_id,)).fetchone()
        if not row:
            return jsonify({"ok": False, "error": "Relato não encontrado."}), 404
        relato = _serialize_zeladoria_row(row)
    finally:
        conn.close()

    city = load_city_info()
    city_label = f"{city.get('city_name', 'Município')} / {city.get('city_uf', '')}".strip(" /")
    png_bytes = civic_studio.build_zeladoria_card_png(relato, city_label=city_label)
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", relato.get("protocolo") or "relato")
    return send_file(
        io.BytesIO(png_bytes),
        mimetype="image/png",
        as_attachment=True,
        download_name=f"card_voz_rua_{slug}.png",
    )


def _parse_semver(tag: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", str(tag or ""))
    return tuple(int(n) for n in nums) if nums else (0,)


@app.route("/api/check-update")
def api_check_update():
    """Consulta silenciosamente o GitHub Releases para avisar sobre novas versões do SDP.exe."""
    import urllib.request

    api_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(
        api_url,
        headers={"User-Agent": "SDP-App", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        tag_name = str(data.get("tag_name") or "").strip()
        html_url = str(data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases/latest")
        download_url = html_url
        for asset in data.get("assets") or []:
            name = str(asset.get("name") or "").lower()
            if name.endswith(".exe") and asset.get("browser_download_url"):
                download_url = str(asset["browser_download_url"])
                break
        update_available = _parse_semver(tag_name) > _parse_semver(APP_VERSION)
        return jsonify({
            "ok": True,
            "update_available": update_available,
            "current_version": APP_VERSION,
            "latest_version": tag_name or APP_VERSION,
            "release_name": str(data.get("name") or tag_name),
            "published_at": str(data.get("published_at") or ""),
            "download_url": download_url,
            "html_url": html_url,
        })
    except Exception:
        return jsonify({
            "ok": True,
            "update_available": False,
            "current_version": APP_VERSION,
            "latest_version": APP_VERSION,
            "offline": True,
        })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"S.D.P Portal Web rodando em: http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)
