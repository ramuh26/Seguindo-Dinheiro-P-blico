# -*- coding: utf-8 -*-
"""
S.D.P — Seguindo Dinheiro Público (Portal Web de Consulta Pública)
Servidor Flask para consulta online dos dados coletados no banco SQLite local (fiscal_povo.db).
Compatível com qualquer município configurado via config_cidade.json.
"""

import json
import os
import sqlite3
import sys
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
    try:
        per_page = min(200, max(10, int(request.args.get("per_page", 50))))
    except ValueError:
        per_page = 50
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


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"S.D.P Portal Web rodando em: http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)
