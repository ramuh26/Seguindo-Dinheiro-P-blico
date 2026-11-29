"""Testes da Sprint 3B: Estúdio Cívico 9:16 (HyperFrames HTML) e Segurança (XSS + CSV Formula Injection)."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

import civic_studio


class TestCivicStudioAndSecurity(unittest.TestCase):
    def test_csv_formula_injection_neutralization(self):
        self.assertEqual(civic_studio.sanitize_csv_cell("=CMD|' /C calc'!A0"), "'=CMD|' /C calc'!A0")
        self.assertEqual(civic_studio.sanitize_csv_cell("+1+1"), "'+1+1")
        self.assertEqual(civic_studio.sanitize_csv_cell("-2+3"), "'-2+3")
        self.assertEqual(civic_studio.sanitize_csv_cell("@SUM(A1:A2)"), "'@SUM(A1:A2)")
        self.assertEqual(civic_studio.sanitize_csv_cell("EMPRESA NORMAL LTDA"), "EMPRESA NORMAL LTDA")

    def test_render_civic_reel_escapes_xss_and_exports_html(self):
        conn = sqlite3.connect(":memory:")
        conn.executescript("""
            CREATE TABLE contracts (id INTEGER PRIMARY KEY, year TEXT, number TEXT, supplier TEXT, cnpj TEXT, modality TEXT, object_text TEXT, amount REAL, source TEXT, url TEXT);
            CREATE TABLE emendas (id INTEGER PRIMARY KEY, valor REAL);
            CREATE TABLE alerts (id INTEGER PRIMARY KEY);
            CREATE TABLE gazettes (id INTEGER PRIMARY KEY);
        """)
        conn.execute(
            "INSERT INTO contracts (year, number, supplier, cnpj, modality, object_text, amount, source, url) "
            "VALUES ('2026', '001/2026', '<script>alert(1)</script> EMPRESA X', '11222333000144', 'Pregão', 'Pavimentação urbana', 250000.50, 'Contass', 'https://ex')"
        )
        conn.execute("INSERT INTO emendas (valor) VALUES (100000.0)")
        conn.execute("INSERT INTO alerts DEFAULT VALUES")
        conn.execute("INSERT INTO gazettes DEFAULT VALUES")
        conn.commit()

        with tempfile.TemporaryDirectory() as tmp:
            res = civic_studio.export_civic_bulletin(conn, Path(tmp), year="2026")
            self.assertTrue(res["ok"])
            content = Path(res["html_path"]).read_text(encoding="utf-8")
            self.assertNotIn("<script>alert(1)</script>", content)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", content)
            self.assertIn("R$ 250.000,50", content)
            self.assertIn('data-format="9:16"', content)
        conn.close()


if __name__ == "__main__":
    unittest.main()
