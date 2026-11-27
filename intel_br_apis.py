"""
Módulo de Inteligência Pública Brasileira & Busca Full-Text (SQLite FTS5)
Fiscal do Povo Piraporense — Pirapora / MG

Integrações gratuitas e validadas (sem chave obrigatória):
- BrasilAPI (CNPJ + QSA + CNAE + Feriados Nacionais) com fallback automático para ReceitaWS
- Tabela FIPE (Parallelum) para referência de veículos públicos/locados
- Banco Central do Brasil (SGS 433 — IPCA) para atualização monetária de contratos/aditivos
- IBGE Localidades (município 3151206 — Pirapora/MG)
- Motor SQLite FTS5 (inspirado no padrão hermes-agent) com ranking BM25 e remoção de acentos
- Cruzamento investigativo local: sócios em comum, endereços/CEPs compartilhados e empresas recém-abertas
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) FiscalDoPovo/3.0"
DEFAULT_TIMEOUT = 12
CACHE_TTL_HOURS = 168  # 7 dias para dados cadastrais públicos


def _build_session() -> requests.Session:
    session = requests.Session()
    retries = Retry(
        total=3,
        backoff_factor=0.6,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    adapter = HTTPAdapter(max_retries=retries)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    session.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    })
    return session


def sanitize_cnpj(value: str) -> str:
    """Remove máscara e retorna apenas os 14 dígitos do CNPJ (ou vazio se inválido)."""
    digits = re.sub(r"\D", "", str(value or ""))
    return digits if len(digits) == 14 else ""


def sanitize_cep(value: str) -> str:
    """Normaliza CEP para 8 dígitos."""
    digits = re.sub(r"\D", "", str(value or ""))
    return digits if len(digits) == 8 else ""


# ============================================================
# 1. CAMADA SQLITE: CACHE DE INTELIGÊNCIA + ÍNDICES FTS5 (BM25)
# ============================================================

def ensure_fts5_and_intel_schema(conn: sqlite3.Connection) -> Dict[str, Any]:
    """
    Cria tabelas de cache de APIs públicas, fichas enriquecidas de fornecedores
    e índices virtuais SQLite FTS5 com triggers automáticos de sincronia.
    Totalmente idempotente e retrocompatível com fiscal_povo.db existente.
    """
    cur = conn.cursor()

    # Cache genérico para respostas de APIs públicas (evita rate-limit e funciona offline)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS intel_api_cache (
            cache_key TEXT PRIMARY KEY,
            provider TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            fetched_at TEXT NOT NULL
        )
    """)

    # Ficha cadastral enriquecida de fornecedores (CNPJ, CNAE, sócios, endereço, data de abertura)
    cur.execute("""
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
    cur.execute("CREATE INDEX IF NOT EXISTS idx_supplier_intel_cep ON supplier_intel(cep)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_supplier_intel_situacao ON supplier_intel(situacao_cadastral)")

    # Verifica suporte a FTS5 no SQLite atual
    fts_status = {"fts5_enabled": False, "indexed_tables": []}
    try:
        # 1) FTS5 para Contratos
        cur.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS contracts_fts USING fts5(
                number,
                supplier,
                cnpj,
                modality,
                object_text,
                additives_summary,
                source,
                content='contracts',
                content_rowid='id',
                tokenize='unicode61 remove_diacritics 2'
            )
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_contracts_fts_ai AFTER INSERT ON contracts BEGIN
                INSERT INTO contracts_fts(rowid, number, supplier, cnpj, modality, object_text, additives_summary, source)
                VALUES (new.id, COALESCE(new.number,''), COALESCE(new.supplier,''), COALESCE(new.cnpj,''),
                        COALESCE(new.modality,''), COALESCE(new.object_text,''), COALESCE(new.additives_summary,''),
                        COALESCE(new.source,''));
            END
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_contracts_fts_ad AFTER DELETE ON contracts BEGIN
                INSERT INTO contracts_fts(contracts_fts, rowid, number, supplier, cnpj, modality, object_text, additives_summary, source)
                VALUES ('delete', old.id, COALESCE(old.number,''), COALESCE(old.supplier,''), COALESCE(old.cnpj,''),
                        COALESCE(old.modality,''), COALESCE(old.object_text,''), COALESCE(old.additives_summary,''),
                        COALESCE(old.source,''));
            END
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_contracts_fts_au AFTER UPDATE ON contracts BEGIN
                INSERT INTO contracts_fts(contracts_fts, rowid, number, supplier, cnpj, modality, object_text, additives_summary, source)
                VALUES ('delete', old.id, COALESCE(old.number,''), COALESCE(old.supplier,''), COALESCE(old.cnpj,''),
                        COALESCE(old.modality,''), COALESCE(old.object_text,''), COALESCE(old.additives_summary,''),
                        COALESCE(old.source,''));
                INSERT INTO contracts_fts(rowid, number, supplier, cnpj, modality, object_text, additives_summary, source)
                VALUES (new.id, COALESCE(new.number,''), COALESCE(new.supplier,''), COALESCE(new.cnpj,''),
                        COALESCE(new.modality,''), COALESCE(new.object_text,''), COALESCE(new.additives_summary,''),
                        COALESCE(new.source,''));
            END
        """)

        # 2) FTS5 para Diários Oficiais (gazettes)
        cur.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS gazettes_fts USING fts5(
                published,
                title,
                organ,
                excerpt,
                source,
                term,
                content='gazettes',
                content_rowid='id',
                tokenize='unicode61 remove_diacritics 2'
            )
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_gazettes_fts_ai AFTER INSERT ON gazettes BEGIN
                INSERT INTO gazettes_fts(rowid, published, title, organ, excerpt, source, term)
                VALUES (new.id, COALESCE(new.published,''), COALESCE(new.title,''), COALESCE(new.organ,''),
                        COALESCE(new.excerpt,''), COALESCE(new.source,''), COALESCE(new.term,''));
            END
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_gazettes_fts_ad AFTER DELETE ON gazettes BEGIN
                INSERT INTO gazettes_fts(gazettes_fts, rowid, published, title, organ, excerpt, source, term)
                VALUES ('delete', old.id, COALESCE(old.published,''), COALESCE(old.title,''), COALESCE(old.organ,''),
                        COALESCE(old.excerpt,''), COALESCE(old.source,''), COALESCE(old.term,''));
            END
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_gazettes_fts_au AFTER UPDATE ON gazettes BEGIN
                INSERT INTO gazettes_fts(gazettes_fts, rowid, published, title, organ, excerpt, source, term)
                VALUES ('delete', old.id, COALESCE(old.published,''), COALESCE(old.title,''), COALESCE(old.organ,''),
                        COALESCE(old.excerpt,''), COALESCE(old.source,''), COALESCE(old.term,''));
                INSERT INTO gazettes_fts(rowid, published, title, organ, excerpt, source, term)
                VALUES (new.id, COALESCE(new.published,''), COALESCE(new.title,''), COALESCE(new.organ,''),
                        COALESCE(new.excerpt,''), COALESCE(new.source,''), COALESCE(new.term,''));
            END
        """)

        # 3) FTS5 para Emendas Parlamentares / Pix
        cur.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS emendas_fts USING fts5(
                ano,
                parlamentar,
                partido,
                tipo_emenda,
                objeto,
                executor,
                beneficiario,
                funcao,
                content='emendas',
                content_rowid='id',
                tokenize='unicode61 remove_diacritics 2'
            )
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_emendas_fts_ai AFTER INSERT ON emendas BEGIN
                INSERT INTO emendas_fts(rowid, ano, parlamentar, partido, tipo_emenda, objeto, executor, beneficiario, funcao)
                VALUES (new.id, COALESCE(new.ano,''), COALESCE(new.parlamentar,''), COALESCE(new.partido,''),
                        COALESCE(new.tipo_emenda,''), COALESCE(new.objeto,''), COALESCE(new.executor,''),
                        COALESCE(new.beneficiario,''), COALESCE(new.funcao,''));
            END
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_emendas_fts_ad AFTER DELETE ON emendas BEGIN
                INSERT INTO emendas_fts(emendas_fts, rowid, ano, parlamentar, partido, tipo_emenda, objeto, executor, beneficiario, funcao)
                VALUES ('delete', old.id, COALESCE(old.ano,''), COALESCE(old.parlamentar,''), COALESCE(old.partido,''),
                        COALESCE(old.tipo_emenda,''), COALESCE(old.objeto,''), COALESCE(old.executor,''),
                        COALESCE(old.beneficiario,''), COALESCE(old.funcao,''));
            END
        """)
        cur.execute("""
            CREATE TRIGGER IF NOT EXISTS trg_emendas_fts_au AFTER UPDATE ON emendas BEGIN
                INSERT INTO emendas_fts(emendas_fts, rowid, ano, parlamentar, partido, tipo_emenda, objeto, executor, beneficiario, funcao)
                VALUES ('delete', old.id, COALESCE(old.ano,''), COALESCE(old.parlamentar,''), COALESCE(old.partido,''),
                        COALESCE(old.tipo_emenda,''), COALESCE(old.objeto,''), COALESCE(old.executor,''),
                        COALESCE(old.beneficiario,''), COALESCE(old.funcao,''));
                INSERT INTO emendas_fts(rowid, ano, parlamentar, partido, tipo_emenda, objeto, executor, beneficiario, funcao)
                VALUES (new.id, COALESCE(new.ano,''), COALESCE(new.parlamentar,''), COALESCE(new.partido,''),
                        COALESCE(new.tipo_emenda,''), COALESCE(new.objeto,''), COALESCE(new.executor,''),
                        COALESCE(new.beneficiario,''), COALESCE(new.funcao,''));
            END
        """)

        # Popula índices existentes caso o índice FTS5 ainda esteja vazio (external-content checa *_docsize)
        for src_table, fts_table in (
            ("contracts", "contracts_fts"),
            ("gazettes", "gazettes_fts"),
            ("emendas", "emendas_fts"),
        ):
            src_count = cur.execute(f"SELECT COUNT(*) FROM {src_table}").fetchone()[0]
            fts_indexed = cur.execute(f"SELECT COUNT(*) FROM {fts_table}_docsize").fetchone()[0]
            if src_count > 0 and fts_indexed == 0:
                cur.execute(f"INSERT INTO {fts_table}({fts_table}) VALUES ('rebuild')")
            fts_status["indexed_tables"].append(fts_table)

        fts_status["fts5_enabled"] = True
    except sqlite3.OperationalError as exc:
        fts_status["error"] = str(exc)

    conn.commit()
    return fts_status


def rebuild_all_fts5(conn: sqlite3.Connection) -> None:
    """Reconstrói todos os índices FTS5 a partir das tabelas principais."""
    for fts_table in ("contracts_fts", "gazettes_fts", "emendas_fts"):
        conn.execute(f"INSERT INTO {fts_table}({fts_table}) VALUES ('rebuild')")
    conn.commit()


def _sanitize_fts_query(raw_query: str) -> str:
    """Converte busca livre em consulta FTS5 segura com suporte a prefixo (*)."""
    tokens = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]+", str(raw_query or "").strip())
    if not tokens:
        return ""
    return " AND ".join(f'"{tok}"*' for tok in tokens)


def search_fulltext(
    conn: sqlite3.Connection,
    query: str,
    scope: str = "all",
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """
    Busca instantânea ranqueada por BM25 em contratos, diários oficiais e emendas.
    scope: 'all' | 'contracts' | 'gazettes' | 'emendas'
    """
    fts_query = _sanitize_fts_query(query)
    if not fts_query:
        return []

    old_factory = conn.row_factory
    conn.row_factory = sqlite3.Row
    results: List[Dict[str, Any]] = []
    try:
        scopes = ("contracts", "gazettes", "emendas") if scope == "all" else (scope,)
        per_table_limit = max(5, limit)

        if "contracts" in scopes:
            rows = conn.execute(
                """
                SELECT c.id, c.record_key, c.year, c.number, c.supplier, c.cnpj,
                       c.amount, c.url,
                       bm25(contracts_fts) AS rank_score,
                       snippet(contracts_fts, 4, '[', ']', '...', 18) AS trecho
                FROM contracts_fts
                JOIN contracts c ON c.id = contracts_fts.rowid
                WHERE contracts_fts MATCH ?
                ORDER BY rank_score
                LIMIT ?
                """,
                (fts_query, per_table_limit),
            ).fetchall()
            for r in rows:
                results.append({
                    "origem": "contracts",
                    "id": r["id"],
                    "record_key": r["record_key"],
                    "titulo": f"Contrato {r['number']} — {r['supplier']}",
                    "subtitulo": f"Ano {r['year']} | CNPJ {r['cnpj'] or 'N/D'} | R$ {(r['amount'] or 0):,.2f}",
                    "trecho": r["trecho"],
                    "url": r["url"],
                    "score": float(r["rank_score"]),
                })

        if "gazettes" in scopes:
            rows = conn.execute(
                """
                SELECT g.id, g.record_key, g.published, g.title, g.organ, g.url,
                       bm25(gazettes_fts) AS rank_score,
                       snippet(gazettes_fts, 3, '[', ']', '...', 18) AS trecho
                FROM gazettes_fts
                JOIN gazettes g ON g.id = gazettes_fts.rowid
                WHERE gazettes_fts MATCH ?
                ORDER BY rank_score
                LIMIT ?
                """,
                (fts_query, per_table_limit),
            ).fetchall()
            for r in rows:
                results.append({
                    "origem": "gazettes",
                    "id": r["id"],
                    "record_key": r["record_key"],
                    "titulo": f"Diário ({r['published']}) — {r['title']}",
                    "subtitulo": r["organ"] or "",
                    "trecho": r["trecho"],
                    "url": r["url"],
                    "score": float(r["rank_score"]),
                })

        if "emendas" in scopes:
            rows = conn.execute(
                """
                SELECT e.id, e.record_key, e.ano, e.parlamentar, e.partido,
                       e.valor, e.url,
                       bm25(emendas_fts) AS rank_score,
                       snippet(emendas_fts, 4, '[', ']', '...', 18) AS trecho
                FROM emendas_fts
                JOIN emendas e ON e.id = emendas_fts.rowid
                WHERE emendas_fts MATCH ?
                ORDER BY rank_score
                LIMIT ?
                """,
                (fts_query, per_table_limit),
            ).fetchall()
            for r in rows:
                results.append({
                    "origem": "emendas",
                    "id": r["id"],
                    "record_key": r["record_key"],
                    "titulo": f"Emenda {r['ano']} — {r['parlamentar']} ({r['partido'] or 'S/P'})",
                    "subtitulo": f"Valor R$ {(r['valor'] or 0):,.2f}",
                    "trecho": r["trecho"],
                    "url": r["url"],
                    "score": float(r["rank_score"]),
                })
    finally:
        conn.row_factory = old_factory

    # Em SQLite BM25, valores menores (mais negativos) indicam maior relevância
    results.sort(key=lambda item: item["score"])
    return results[:limit]


# ============================================================
# 2. CLIENTE DE APIS PÚBLICAS BRASILEIRAS COM CACHE SQLITE
# ============================================================

class BrazilPublicIntelClient:
    """Conector unificado para BrasilAPI, ReceitaWS, BCB IPCA, FIPE e IBGE."""

    def __init__(
        self,
        conn: Optional[sqlite3.Connection] = None,
        session: Optional[requests.Session] = None,
        cache_ttl_hours: int = CACHE_TTL_HOURS,
    ):
        self.conn = conn
        self.session = session or _build_session()
        self.cache_ttl_hours = cache_ttl_hours

    def _get_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        if not self.conn:
            return None
        row = self.conn.execute(
            "SELECT payload_json, fetched_at FROM intel_api_cache WHERE cache_key = ?",
            (cache_key,),
        ).fetchone()
        if not row:
            return None
        payload_json, fetched_at = row[0], row[1]
        try:
            ts = datetime.fromisoformat(fetched_at)
            if datetime.now() - ts > timedelta(hours=self.cache_ttl_hours):
                return None
        except ValueError:
            pass
        return json.loads(payload_json)

    def _set_cache(self, cache_key: str, provider: str, payload: Any) -> None:
        if not self.conn:
            return
        self.conn.execute(
            """
            INSERT OR REPLACE INTO intel_api_cache (cache_key, provider, payload_json, fetched_at)
            VALUES (?, ?, ?, ?)
            """,
            (cache_key, provider, json.dumps(payload, ensure_ascii=False), datetime.now().isoformat()),
        )
        self.conn.commit()

    def fetch_cnpj_profile(self, raw_cnpj: str, force_refresh: bool = False) -> Optional[Dict[str, Any]]:
        """
        Consulta CNPJ na BrasilAPI (primário) com fallback para ReceitaWS.
        Retorna dicionário normalizado com QSA, CNAE, CEP, data de abertura e capital social.
        """
        cnpj = sanitize_cnpj(raw_cnpj)
        if not cnpj:
            return None

        cache_key = f"cnpj:{cnpj}"
        if not force_refresh:
            cached = self._get_cache(cache_key)
            if cached:
                return cached

        normalized = self._fetch_cnpj_brasilapi(cnpj)
        if not normalized:
            normalized = self._fetch_cnpj_receitaws(cnpj)

        if normalized:
            self._set_cache(cache_key, normalized.get("provider", "unknown"), normalized)
            if self.conn:
                self._persist_supplier_intel(normalized)
        return normalized

    def _fetch_cnpj_brasilapi(self, cnpj: str) -> Optional[Dict[str, Any]]:
        url = f"https://brasilapi.com.br/api/cnpj/v1/{cnpj}"
        try:
            resp = self.session.get(url, timeout=DEFAULT_TIMEOUT)
            if resp.status_code != 200:
                return None
            data = resp.json()
        except Exception:
            return None

        qsa = [
            {
                "nome": (s.get("nome_socio") or "").strip(),
                "qualificacao": (s.get("qualificacao_socio") or "").strip(),
                "cpf_cnpj_mascarado": (s.get("cnpj_cpf_do_socio") or "").strip(),
            }
            for s in (data.get("qsa") or [])
            if s.get("nome_socio")
        ]
        logradouro = " ".join(
            part for part in [
                data.get("descricao_tipo_de_logradouro"),
                data.get("logradouro"),
                data.get("numero"),
                data.get("bairro"),
            ] if part
        ).strip()

        return {
            "cnpj": cnpj,
            "razao_social": (data.get("razao_social") or "").strip(),
            "nome_fantasia": (data.get("nome_fantasia") or "").strip(),
            "situacao_cadastral": (data.get("descricao_situacao_cadastral") or "").strip(),
            "data_inicio_atividade": (data.get("data_inicio_atividade") or "").strip(),
            "capital_social": float(data.get("capital_social") or 0.0),
            "porte": (data.get("porte") or "").strip(),
            "cnae_principal_codigo": str(data.get("cnae_fiscal") or ""),
            "cnae_principal_descricao": (data.get("cnae_fiscal_descricao") or "").strip(),
            "cep": sanitize_cep(data.get("cep") or ""),
            "municipio": (data.get("municipio") or "").strip(),
            "uf": (data.get("uf") or "").strip(),
            "logradouro": logradouro,
            "qsa": qsa,
            "provider": "BrasilAPI",
            "source_url": url,
        }

    def _fetch_cnpj_receitaws(self, cnpj: str) -> Optional[Dict[str, Any]]:
        url = f"https://www.receitaws.com.br/v1/cnpj/{cnpj}"
        try:
            resp = self.session.get(url, timeout=DEFAULT_TIMEOUT)
            if resp.status_code != 200:
                return None
            data = resp.json()
            if data.get("status") == "ERROR":
                return None
        except Exception:
            return None

        atv_list = data.get("atividade_principal") or []
        atv0 = atv_list[0] if atv_list else {}
        qsa = [
            {
                "nome": (s.get("nome") or "").strip(),
                "qualificacao": (s.get("qual") or "").strip(),
                "cpf_cnpj_mascarado": "",
            }
            for s in (data.get("qsa") or [])
            if s.get("nome")
        ]
        abertura_br = (data.get("abertura") or "").strip()
        abertura_iso = abertura_br
        if re.match(r"^\d{2}/\d{2}/\d{4}$", abertura_br):
            d, m, y = abertura_br.split("/")
            abertura_iso = f"{y}-{m}-{d}"

        try:
            capital = float(str(data.get("capital_social") or "0").replace(",", "."))
        except ValueError:
            capital = 0.0

        logradouro = " ".join(
            part for part in [data.get("logradouro"), data.get("numero"), data.get("bairro")] if part
        ).strip()

        return {
            "cnpj": cnpj,
            "razao_social": (data.get("nome") or "").strip(),
            "nome_fantasia": (data.get("fantasia") or "").strip(),
            "situacao_cadastral": (data.get("situacao") or "").strip(),
            "data_inicio_atividade": abertura_iso,
            "capital_social": capital,
            "porte": (data.get("porte") or "").strip(),
            "cnae_principal_codigo": str(atv0.get("code") or ""),
            "cnae_principal_descricao": (atv0.get("text") or "").strip(),
            "cep": sanitize_cep(data.get("cep") or ""),
            "municipio": (data.get("municipio") or "").strip(),
            "uf": (data.get("uf") or "").strip(),
            "logradouro": logradouro,
            "qsa": qsa,
            "provider": "ReceitaWS",
            "source_url": url,
        }

    def _persist_supplier_intel(self, profile: Dict[str, Any]) -> None:
        if not self.conn:
            return
        self.conn.execute(
            """
            INSERT OR REPLACE INTO supplier_intel (
                cnpj, razao_social, nome_fantasia, situacao_cadastral,
                data_inicio_atividade, capital_social, porte,
                cnae_principal_codigo, cnae_principal_descricao,
                cep, municipio, uf, logradouro, qsa_json, provider, raw_json, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                profile["cnpj"],
                profile["razao_social"],
                profile["nome_fantasia"],
                profile["situacao_cadastral"],
                profile["data_inicio_atividade"],
                profile["capital_social"],
                profile["porte"],
                profile["cnae_principal_codigo"],
                profile["cnae_principal_descricao"],
                profile["cep"],
                profile["municipio"],
                profile["uf"],
                profile["logradouro"],
                json.dumps(profile.get("qsa") or [], ensure_ascii=False),
                profile.get("provider", ""),
                json.dumps(profile, ensure_ascii=False),
                datetime.now().isoformat(),
            ),
        )
        self.conn.commit()

    def fetch_ipca_series(self, last_n_months: int = 12) -> List[Dict[str, Any]]:
        """Busca série oficial mensal do IPCA (SGS 433) no Banco Central do Brasil."""
        cache_key = f"bcb_ipca:{last_n_months}"
        cached = self._get_cache(cache_key)
        if cached is not None:
            return cached

        end_dt = datetime.now()
        start_dt = end_dt - timedelta(days=max(35, last_n_months * 32))
        urls = [
            (
                "https://api.bcb.gov.br/dados/serie/bcdata.sgs.433/dados"
                f"?formato=json&dataInicial={start_dt.strftime('%d/%m/%Y')}&dataFinal={end_dt.strftime('%d/%m/%Y')}"
            ),
            f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.433/dados/ultimos/{min(last_n_months, 10)}?formato=json",
        ]
        last_err: Optional[Exception] = None
        for url in urls:
            try:
                resp = self.session.get(url, timeout=DEFAULT_TIMEOUT)
                resp.raise_for_status()
                ctype = (resp.headers.get("Content-Type") or "").lower()
                text = resp.text.strip()
                if "json" not in ctype and not text.startswith("["):
                    raise ValueError(f"BCB retornou conteúdo não-JSON ({ctype or 'desconhecido'})")
                data = resp.json()
                if isinstance(data, list) and data:
                    data = data[-last_n_months:]
                    self._set_cache(cache_key, "BCB-SGS-433", data)
                    return data
            except Exception as exc:
                last_err = exc
        # Fallback resiliente: BrasilAPI /api/taxas/v1 (IPCA anual oficial sem WAF)
        try:
            resp = self.session.get("https://brasilapi.com.br/api/taxas/v1", timeout=DEFAULT_TIMEOUT)
            resp.raise_for_status()
            taxas = resp.json()
            ipca_item = next((t for t in taxas if str(t.get("nome", "")).upper() == "IPCA"), None)
            if ipca_item is not None:
                fallback = [{
                    "data": end_dt.strftime("%d/%m/%Y"),
                    "valor": str(ipca_item["valor"]),
                    "periodo": "anual_brasilapi",
                    "taxas": taxas,
                }]
                self._set_cache(cache_key, "BrasilAPI-Taxas", fallback)
                return fallback
        except Exception as exc:
            last_err = exc

        raise RuntimeError(f"Falha ao consultar IPCA no BCB/BrasilAPI: {last_err}")

    def fetch_fipe_brands(self, vehicle_type: str = "carros") -> List[Dict[str, Any]]:
        """Consulta marcas na Tabela FIPE (carros | motos | caminhoes) para auditoria da tabela veiculos."""
        cache_key = f"fipe_brands:{vehicle_type}"
        cached = self._get_cache(cache_key)
        if cached is not None:
            return cached

        url = f"https://parallelum.com.br/fipe/api/v1/{vehicle_type}/marcas"
        resp = self.session.get(url, timeout=DEFAULT_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        self._set_cache(cache_key, "FIPE-Parallelum", data)
        return data

    def fetch_national_holidays(self, year: int) -> List[Dict[str, Any]]:
        """Consulta feriados nacionais via BrasilAPI."""
        cache_key = f"brasilapi_holidays:{year}"
        cached = self._get_cache(cache_key)
        if cached is not None:
            return cached

        url = f"https://brasilapi.com.br/api/feriados/v1/{year}"
        resp = self.session.get(url, timeout=DEFAULT_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        self._set_cache(cache_key, "BrasilAPI-Feriados", data)
        return data


# ============================================================
# 3. MOTOR DE SINAIS DE AUDITORIA (OSINT / TCE-MG) COM CITAÇÃO
# ============================================================

def compute_accumulated_ipca(ipca_series: List[Dict[str, Any]]) -> float:
    """Calcula a inflação acumulada (%) composta a partir da série mensal BCB SGS 433."""
    factor = 1.0
    for item in ipca_series:
        try:
            pct = float(str(item.get("valor", "0")).replace(",", "."))
            factor *= (1.0 + pct / 100.0)
        except ValueError:
            continue
    return round((factor - 1.0) * 100.0, 2)


def _parse_iso_or_br_date(text: str) -> Optional[datetime]:
    raw = str(text or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(raw[:10], fmt[:8] if fmt.startswith("%d") else fmt)
        except ValueError:
            continue
    return None


def analyze_supplier_risks(
    profiles: List[Dict[str, Any]],
    contracts: List[Dict[str, Any]],
    new_company_days_threshold: int = 180,
    min_contract_amount_for_new_company: float = 50000.0,
) -> List[Dict[str, Any]]:
    """
    Cruza perfis enriquecidos (CNPJ/QSA/CEP/abertura) com contratos locais e gera
    achados objetivos com citação exata da fonte (padrão grounded-citations).
    """
    alerts: List[Dict[str, Any]] = []
    by_cnpj = {sanitize_cnpj(p.get("cnpj", "")): p for p in profiles if sanitize_cnpj(p.get("cnpj", ""))}

    # 1) Situação cadastral irregular ou empresa recém-aberta vencendo contrato relevante
    for c in contracts:
        cnpj = sanitize_cnpj(c.get("cnpj", ""))
        prof = by_cnpj.get(cnpj)
        if not prof:
            continue

        situacao = (prof.get("situacao_cadastral") or "").upper()
        if situacao and situacao != "ATIVA":
            alerts.append({
                "level": "ALTO",
                "alert_type": "Fornecedor com Situação Cadastral Irregular",
                "entity": f"{prof.get('razao_social') or c.get('supplier')} ({cnpj})",
                "rule": "cadastral_nao_ativa",
                "reason": f"Empresa consta como '{situacao}' na Receita Federal ({prof.get('provider')}).",
                "evidence": f"Contrato {c.get('number')} | Valor R$ {(c.get('amount') or 0):,.2f} | Fonte: {prof.get('source_url')}",
                "limitations": "Confirmar data da alteração cadastral em relação à data de assinatura do contrato.",
                "url": c.get("url") or prof.get("source_url") or "",
            })

        dt_abertura = _parse_iso_or_br_date(prof.get("data_inicio_atividade", ""))
        dt_contrato = _parse_iso_or_br_date(c.get("date_text", ""))
        amount = float(c.get("amount") or 0.0)
        if dt_abertura and dt_contrato and amount >= min_contract_amount_for_new_company:
            age_days = (dt_contrato - dt_abertura).days
            if 0 <= age_days <= new_company_days_threshold:
                alerts.append({
                    "level": "MEDIO",
                    "alert_type": "Empresa Recém-Aberta em Contrato Relevante",
                    "entity": f"{prof.get('razao_social') or c.get('supplier')} ({cnpj})",
                    "rule": "empresa_recem_aberta",
                    "reason": (
                        f"Empresa tinha apenas {age_days} dias de abertura ({prof.get('data_inicio_atividade')}) "
                        f"na data do contrato ({c.get('date_text')}) de R$ {amount:,.2f}."
                    ),
                    "evidence": f"Contrato {c.get('number')} | Capital social R$ {prof.get('capital_social', 0):,.2f} | Fonte: {prof.get('source_url')}",
                    "limitations": "Abertura recente não prova irregularidade por si só; recomenda-se verificar capacidade técnica e atestados.",
                    "url": c.get("url") or prof.get("source_url") or "",
                })

    # 2) Sócios em comum entre CNPJs distintos (possível grupo econômico / conluio)
    partners_map: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    for cnpj, prof in by_cnpj.items():
        for socio in prof.get("qsa") or []:
            nome = re.sub(r"\s+", " ", (socio.get("nome") or "").strip().upper())
            if len(nome) >= 6:
                partners_map[nome].append((cnpj, prof.get("razao_social") or cnpj))

    for socio_nome, empresas in partners_map.items():
        unique_cnpjs = {e[0] for e in empresas}
        if len(unique_cnpjs) >= 2:
            nomes_fmt = "; ".join(f"{raz} ({c})" for c, raz in empresas)
            alerts.append({
                "level": "ALTO",
                "alert_type": "Sócio em Comum Entre Fornecedores Distintos",
                "entity": socio_nome,
                "rule": "socio_em_comum_qsa",
                "reason": f"O mesmo sócio aparece no QSA de {len(unique_cnpjs)} empresas contratadas.",
                "evidence": f"Empresas vinculadas: {nomes_fmt}",
                "limitations": "Verificar se houve homônimo (conferindo CPF mascarado) e se competiram na mesma licitação.",
                "url": "",
            })

    # 3) Mesmo CEP + logradouro compartilhado entre CNPJs distintos
    address_map: Dict[str, List[Tuple[str, str]]] = defaultdict(list)
    for cnpj, prof in by_cnpj.items():
        cep = sanitize_cep(prof.get("cep", ""))
        logr = re.sub(r"\s+", " ", (prof.get("logradouro") or "").strip().upper())
        if cep and logr:
            addr_key = f"{cep}|{logr}"
            address_map[addr_key].append((cnpj, prof.get("razao_social") or cnpj))

    for addr_key, empresas in address_map.items():
        unique_cnpjs = {e[0] for e in empresas}
        if len(unique_cnpjs) >= 2:
            cep, logr = addr_key.split("|", 1)
            nomes_fmt = "; ".join(f"{raz} ({c})" for c, raz in empresas)
            alerts.append({
                "level": "MEDIO",
                "alert_type": "Endereço Compartilhado Entre Fornecedores",
                "entity": f"CEP {cep} — {logr}",
                "rule": "endereco_compartilhado",
                "reason": f"{len(unique_cnpjs)} fornecedores distintos estão registrados no mesmo endereço.",
                "evidence": f"Empresas no local: {nomes_fmt}",
                "limitations": "Pode ocorrer legitimamente em galerias comerciais, coworkings ou escritórios virtuais; verificar alvará e sócios.",
                "url": "",
            })

    return alerts
