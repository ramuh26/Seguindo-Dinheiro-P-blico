# -*- coding: utf-8 -*-
"""
S.D.P — Seguindo Dinheiro Público (Portal Web de Consulta Pública)
Servidor Flask para consulta online dos dados coletados no banco SQLite local (fiscal_povo.db).
Compatível com qualquer município configurado via config_cidade.json.
"""

import json
import os
import sqlite3
from pathlib import Path
from flask import Flask, jsonify, render_template, request, send_file

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "fiscal_povo.db"
CONFIG_PATH = BASE_DIR / "config_cidade.json"
ICON_PATH = BASE_DIR / "app_icon.png"

app = Flask(__name__, template_folder=str(BASE_DIR / "templates"))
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


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"S.D.P Portal Web rodando em: http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)
