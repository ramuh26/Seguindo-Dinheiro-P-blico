# -*- coding: utf-8 -*-
"""Testes dos novos endpoints da Sala de Guerra Editorial no Portal Web (web_app.py)."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

import web_app


class TestWebAppSalaDeGuerra(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmpdir.name) / "test_sdp.db"
        conn = sqlite3.connect(str(self.db_path))
        conn.execute(
            """
            CREATE TABLE contracts (
                id INTEGER PRIMARY KEY, year TEXT, number TEXT, organ_name TEXT,
                source TEXT, supplier TEXT, cnpj TEXT, object_text TEXT,
                modality TEXT, amount REAL, date_text TEXT, source_url TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE public_expenses (
                id INTEGER PRIMARY KEY, year TEXT, number TEXT, orgao TEXT,
                creditor TEXT, cnpj_cpf TEXT, descricao TEXT,
                amount_empenhado REAL, amount_pago REAL, date_text TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE alerts (
                id INTEGER PRIMARY KEY, level TEXT, alert_type TEXT,
                rule TEXT, entity TEXT, reason TEXT, evidence TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO contracts (year, number, organ_name, source, supplier, cnpj, object_text, modality, amount, date_text, source_url)
            VALUES ('2026', 'CT-001/2026', 'Sec. de Obras', 'Prefeitura', 'Construtora Alfa Ltda', '11.222.333/0001-44', 'Pavimentação asfáltica', 'Pregão Eletrônico', 250000.0, '10/03/2026', 'https://transparencia.exemplo/ct1')
            """
        )
        conn.execute(
            """
            INSERT INTO public_expenses (year, number, orgao, creditor, cnpj_cpf, descricao, amount_empenhado, amount_pago, date_text)
            VALUES ('2026', 'EMP-100', 'Sec. de Obras', 'Construtora Alfa Ltda', '11.222.333/0001-44', 'Medição 01 pavimentação', 120000.0, 120000.0, '15/03/2026')
            """
        )
        conn.execute(
            """
            INSERT INTO alerts (level, alert_type, rule, entity, reason, evidence)
            VALUES ('ALTO', 'Fornecedor', 'Concentração de contratos', 'Construtora Alfa Ltda', 'Mesmo fornecedor em múltiplos lotes', 'CT-001/2026')
            """
        )
        conn.commit()
        conn.close()

        self._orig_db = web_app.DB_PATH
        web_app.DB_PATH = self.db_path
        self.client = web_app.app.test_client()

    def tearDown(self):
        web_app.DB_PATH = self._orig_db
        self.tmpdir.cleanup()

    def test_index_contem_recursos_sala_de_guerra(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("cmdk-modal", html)
        self.assertIn("fluxo-panel", html)
        self.assertIn("openEntityInDrawer", html)

    def test_busca_global(self):
        resp = self.client.get("/api/busca-global?q=Construtora")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["total"], 3)
        cats = {r["category"] for r in data["results"]}
        self.assertEqual(cats, {"Contrato", "Despesa", "Alerta"})

    def test_dossie_consolidado(self):
        resp = self.client.get("/api/dossie?entidade=Construtora%20Alfa")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["totals"]["contratos_qtd"], 1)
        self.assertEqual(data["totals"]["despesas_qtd"], 1)
        self.assertEqual(data["totals"]["alertas_qtd"], 1)
        self.assertAlmostEqual(data["totals"]["contratos_valor"], 250000.0)

    def test_fluxo_dinheiro(self):
        resp = self.client.get("/api/fluxo-dinheiro")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertGreaterEqual(len(data["nodes"]), 3)
        self.assertGreaterEqual(len(data["links"]), 2)
        self.assertAlmostEqual(data["total_flow"], 250000.0)


if __name__ == "__main__":
    unittest.main()
