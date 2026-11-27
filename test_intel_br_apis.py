"""
Testes automatizados para o módulo intel_br_apis.py (FTS5 + APIs Brasileiras + Auditoria OSINT).
"""

import sqlite3
import unittest
from unittest.mock import MagicMock

import intel_br_apis as intel


def _make_memory_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("""
        CREATE TABLE contracts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_key TEXT UNIQUE,
            year TEXT,
            number TEXT,
            supplier TEXT,
            cnpj TEXT,
            modality TEXT,
            object_text TEXT,
            date_text TEXT,
            amount REAL,
            additives_summary TEXT,
            source TEXT,
            url TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE gazettes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_key TEXT UNIQUE,
            published TEXT,
            title TEXT,
            organ TEXT,
            excerpt TEXT,
            source TEXT,
            url TEXT,
            term TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE emendas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_key TEXT UNIQUE,
            ano TEXT,
            parlamentar TEXT,
            partido TEXT,
            tipo_emenda TEXT,
            objeto TEXT,
            executor TEXT,
            beneficiario TEXT,
            funcao TEXT,
            valor REAL,
            url TEXT
        )
    """)
    conn.commit()
    return conn


class TestIntelBrApis(unittest.TestCase):
    def test_fts5_schema_triggers_and_accent_insensitive_search(self):
        conn = _make_memory_db()
        conn.execute(
            """
            INSERT INTO contracts (record_key, year, number, supplier, cnpj, modality, object_text, date_text, amount, additives_summary, source, url)
            VALUES ('k1', '2026', '012/2026', 'CONSTRUTORA SÃO FRANCISCO LTDA', '11222333000144',
                    'Pregão Eletrônico', 'Pavimentação asfáltica e drenagem pluvial no bairro Santo Antônio',
                    '2026-04-10', 480000.0, '', 'Contass', 'https://exemplo/c1')
            """
        )
        conn.execute(
            """
            INSERT INTO gazettes (record_key, published, title, organ, excerpt, source, url, term)
            VALUES ('g1', '2026-04-12', 'Extrato de Licitação', 'Prefeitura de Pirapora',
                    'Contratação de pavimentação asfáltica em vias urbanas de Pirapora.', 'AMM-MG', 'https://exemplo/g1', 'pavimentacao')
            """
        )
        conn.execute(
            """
            INSERT INTO emendas (record_key, ano, parlamentar, partido, tipo_emenda, objeto, executor, beneficiario, funcao, valor, url)
            VALUES ('e1', '2026', 'Deputado Exemplo', 'MG', 'Emenda Pix',
                    'Custeio de ambulância e atenção básica de saúde em Pirapora', 'Prefeitura', 'FMS', 'Saúde', 350000.0, 'https://exemplo/e1')
            """
        )
        conn.commit()

        status = intel.ensure_fts5_and_intel_schema(conn)
        self.assertTrue(status["fts5_enabled"])
        self.assertEqual(set(status["indexed_tables"]), {"contracts_fts", "gazettes_fts", "emendas_fts"})

        # Busca sem acento deve encontrar "Pavimentação asfáltica" nos contratos e diários
        hits = intel.search_fulltext(conn, "pavimentacao asfaltica", scope="all")
        origens = {h["origem"] for h in hits}
        self.assertIn("contracts", origens)
        self.assertIn("gazettes", origens)

        # Trigger pós-insert deve indexar automaticamente novo registro
        conn.execute(
            """
            INSERT INTO emendas (record_key, ano, parlamentar, partido, tipo_emenda, objeto, executor, beneficiario, funcao, valor, url)
            VALUES ('e2', '2026', 'Deputada Nova', 'MG', 'Individual',
                    'Reforma do ginásio poliesportivo municipal', 'Prefeitura', 'Pirapora', 'Esporte', 200000.0, 'https://exemplo/e2')
            """
        )
        conn.commit()
        hits_emenda = intel.search_fulltext(conn, "ginasio poliesportivo", scope="emendas")
        self.assertEqual(len(hits_emenda), 1)
        self.assertIn("Deputada Nova", hits_emenda[0]["titulo"])
        conn.close()

    def test_supplier_risk_analysis_detects_shared_partner_address_and_new_company(self):
        profiles = [
            {
                "cnpj": "11222333000144",
                "razao_social": "ALFA SERVICOS LTDA",
                "situacao_cadastral": "ATIVA",
                "data_inicio_atividade": "2026-01-15",
                "capital_social": 10000.0,
                "cep": "39270000",
                "logradouro": "RUA BAHIA 100 CENTRO",
                "qsa": [{"nome": "JOAO DA SILVA PEREIRA", "qualificacao": "Sócio-Administrador"}],
                "provider": "BrasilAPI",
                "source_url": "https://brasilapi.com.br/api/cnpj/v1/11222333000144",
            },
            {
                "cnpj": "55666777000188",
                "razao_social": "BETA COMERCIO LTDA",
                "situacao_cadastral": "INAPTA",
                "data_inicio_atividade": "2020-05-01",
                "capital_social": 50000.0,
                "cep": "39270000",
                "logradouro": "RUA BAHIA 100 CENTRO",
                "qsa": [{"nome": "JOAO DA SILVA PEREIRA", "qualificacao": "Sócio"}],
                "provider": "BrasilAPI",
                "source_url": "https://brasilapi.com.br/api/cnpj/v1/55666777000188",
            },
        ]
        contracts = [
            {
                "number": "010/2026",
                "supplier": "ALFA SERVICOS LTDA",
                "cnpj": "11.222.333/0001-44",
                "date_text": "2026-03-01",
                "amount": 120000.0,
                "url": "https://portal/c10",
            },
            {
                "number": "011/2026",
                "supplier": "BETA COMERCIO LTDA",
                "cnpj": "55.666.777/0001-88",
                "date_text": "2026-03-05",
                "amount": 90000.0,
                "url": "https://portal/c11",
            },
        ]

        alerts = intel.analyze_supplier_risks(profiles, contracts)
        rules = {a["rule"] for a in alerts}
        self.assertIn("empresa_recem_aberta", rules)
        self.assertIn("cadastral_nao_ativa", rules)
        self.assertIn("socio_em_comum_qsa", rules)
        self.assertIn("endereco_compartilhado", rules)

    def test_ipca_compounding_and_cache(self):
        acc = intel.compute_accumulated_ipca([
            {"data": "01/08/2026", "valor": "0.50"},
            {"data": "01/09/2026", "valor": "1.00"},
        ])
        self.assertAlmostEqual(acc, 1.51, places=2)

        conn = _make_memory_db()
        intel.ensure_fts5_and_intel_schema(conn)
        mock_session = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "razao_social": "EMPRESA TESTE SA",
            "descricao_situacao_cadastral": "ATIVA",
            "data_inicio_atividade": "2018-02-01",
            "capital_social": 250000,
            "cep": "39270-000",
            "municipio": "PIRAPORA",
            "uf": "MG",
            "qsa": [{"nome_socio": "MARIA SOUZA"}],
        }
        mock_session.get.return_value = mock_resp

        client = intel.BrazilPublicIntelClient(conn=conn, session=mock_session)
        p1 = client.fetch_cnpj_profile("11.222.333/0001-44")
        p2 = client.fetch_cnpj_profile("11222333000144")
        self.assertIsNotNone(p1)
        self.assertEqual(p1["razao_social"], "EMPRESA TESTE SA")
        self.assertEqual(p2["razao_social"], "EMPRESA TESTE SA")
        # Segunda chamada deve vir do cache SQLite (apenas 1 chamada HTTP)
        self.assertEqual(mock_session.get.call_count, 1)
        conn.close()


if __name__ == "__main__":
    unittest.main()
