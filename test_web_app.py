# -*- coding: utf-8 -*-
"""Testes dos novos endpoints da Sala de Guerra Editorial no Portal Web (web_app.py)."""

import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
        self._orig_zel_dir = web_app.ZELADORIA_MEDIA_DIR
        web_app.DB_PATH = self.db_path
        web_app.ZELADORIA_MEDIA_DIR = Path(self.tmpdir.name) / "zeladoria_midia"
        self.client = web_app.app.test_client()

    def tearDown(self):
        web_app.DB_PATH = self._orig_db
        web_app.ZELADORIA_MEDIA_DIR = self._orig_zel_dir
        self.tmpdir.cleanup()

    def test_index_contem_recursos_sala_de_guerra(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("cmdk-modal", html)
        self.assertIn("fluxo-panel", html)
        self.assertIn("cidadao-panel", html)
        self.assertIn("togglePresentationMode", html)
        self.assertIn("openEntityInDrawer", html)
        self.assertIn("loadRaioXCnpj", html)
        self.assertIn("loadForensicTimeline", html)
        self.assertIn("downloadCivicBulletin", html)
        self.assertIn("rede-panel", html)
        self.assertIn("openCityConfigModal", html)
        self.assertIn("mapa-panel", html)
        self.assertIn("loadLaiGenerator", html)
        self.assertIn("zeladoria-panel", html)
        self.assertIn("submitZeladoriaForm", html)
        self.assertIn("update-pill", html)
        self.assertIn("checkAppUpdate", html)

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

    def test_capa_cidadao(self):
        resp = self.client.get("/api/capa-cidadao")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertGreater(data["total_pago"], 0)
        self.assertGreaterEqual(len(data["breakdown"]), 1)
        self.assertGreaterEqual(len(data["equivalencias"]), 1)
        self.assertEqual(data["highlights"]["contratos_qtd"], 1)

    def test_raio_x_cnpj_recem_aberta_e_socio_em_comum(self):
        conn = sqlite3.connect(str(self.db_path))
        web_app._ensure_intel_tables_only(conn)
        conn.execute(
            """
            INSERT INTO supplier_intel (
                cnpj, razao_social, situacao_cadastral, data_inicio_atividade,
                capital_social, qsa_json, provider
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "99888777000166",
                "Construtora Beta Ltda",
                "ATIVA",
                "2020-01-10",
                500000.0,
                json.dumps([{"nome": "JOAO DA SILVA PEREIRA", "qualificacao": "Sócio-Administrador"}]),
                "BrasilAPI",
            ),
        )
        conn.commit()
        conn.close()

        fake_profile = {
            "cnpj": "11222333000144",
            "razao_social": "Construtora Alfa Ltda",
            "nome_fantasia": "Alfa Obras",
            "situacao_cadastral": "ATIVA",
            "data_inicio_atividade": "2026-01-15",
            "capital_social": 100000.0,
            "porte": "ME",
            "cnae_principal_codigo": "4211101",
            "cnae_principal_descricao": "Construção de rodovias e ferrovias",
            "cep": "39270000",
            "municipio": "Pirapora",
            "uf": "MG",
            "logradouro": "Av. Brasil 100",
            "qsa": [{"nome": "JOAO DA SILVA PEREIRA", "qualificacao": "Sócio-Administrador"}],
            "provider": "BrasilAPI",
            "source_url": "https://brasilapi.com.br/api/cnpj/v1/11222333000144",
        }
        with patch("intel_br_apis.BrazilPublicIntelClient.fetch_cnpj_profile", return_value=fake_profile):
            resp = self.client.get("/api/raio-x-cnpj?entidade=Construtora%20Alfa")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["found"])
        self.assertTrue(data["age_info"]["alerta_recem_aberta"])
        self.assertEqual(len(data["shared_partners"]), 1)
        self.assertEqual(data["shared_partners"][0]["outro_cnpj"], "99888777000166")

    def test_linha_tempo_forense(self):
        resp = self.client.get("/api/linha-tempo?entidade=Construtora%20Alfa")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertGreaterEqual(data["total"], 3)
        tipos = [e["tipo"] for e in data["events"]]
        self.assertIn("contrato", tipos)
        self.assertIn("pagamento", tipos)
        self.assertIn("alerta", tipos)
        self.assertLess(tipos.index("contrato"), tipos.index("pagamento"))

    def test_boletim_civico_png_e_pdf(self):
        r_png = self.client.post("/api/boletim-civico", json={"entidade": "Construtora Alfa", "formato": "png"})
        self.assertEqual(r_png.status_code, 200)
        self.assertEqual(r_png.mimetype, "image/png")
        self.assertTrue(r_png.data.startswith(b"\x89PNG"))

        r_pdf = self.client.post("/api/boletim-civico", json={"entidade": "Construtora Alfa", "formato": "pdf"})
        self.assertEqual(r_pdf.status_code, 200)
        self.assertEqual(r_pdf.mimetype, "application/pdf")
        self.assertTrue(r_pdf.data.startswith(b"%PDF"))

    def test_rede_conexoes_e_cidade_config(self):
        r_rede = self.client.get("/api/rede-conexoes")
        self.assertEqual(r_rede.status_code, 200)
        d_rede = r_rede.get_json()
        self.assertTrue(d_rede["ok"])
        self.assertGreaterEqual(len(d_rede["nodes"]), 2)
        self.assertGreaterEqual(len(d_rede["edges"]), 1)

        r_cfg = self.client.get("/api/cidade-config")
        self.assertEqual(r_cfg.status_code, 200)
        self.assertTrue(r_cfg.get_json()["ok"])

    def test_mapa_obras_e_gerar_pedido_lai(self):
        r_mapa = self.client.get("/api/mapa-obras")
        self.assertEqual(r_mapa.status_code, 200)
        d_mapa = r_mapa.get_json()
        self.assertTrue(d_mapa["ok"])
        self.assertGreaterEqual(d_mapa["total"], 1)

        for tipo, esperado in (("lai", "12.527/2011"), ("ouvidoria", "OUVIDORIA"), ("mp_tce", "MINISTÉRIO PÚBLICO")):
            r_lai = self.client.post("/api/gerar-pedido-lai", json={"entidade": "Construtora Alfa", "tipo": tipo})
            self.assertEqual(r_lai.status_code, 200)
            d_lai = r_lai.get_json()
            self.assertTrue(d_lai["ok"])
            self.assertIn(esperado, d_lai["texto"])

    def test_zeladoria_envio_cruzamento_moderacao_e_card(self):
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (32, 32), "#264D3E").save(buf, format="PNG")
        buf.seek(0)

        r_post = self.client.post(
            "/api/zeladoria",
            data={
                "categoria": "buraco_asfalto",
                "bairro": "Santa Mariana",
                "endereco": "Rua Principal, 100",
                "descricao": "Buraco grande acumulando água na via após a chuva.",
                "media": (buf, "buraco.png"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(r_post.status_code, 201)
        d_post = r_post.get_json()
        self.assertTrue(d_post["ok"])
        item = d_post["item"]
        self.assertEqual(item["status"], "pendente")
        self.assertTrue(item["protocolo"].startswith("RUA-"))
        self.assertGreaterEqual(item["gasto_relacionado_valor"], 250000.0)
        self.assertTrue(item["media_filename"].endswith(".png"))

        r_media = self.client.get(item["media_url"])
        self.assertEqual(r_media.status_code, 200)
        self.assertTrue(r_media.data.startswith(b"\x89PNG"))

        r_mod = self.client.post(
            f"/api/zeladoria/{item['id']}/moderar",
            json={"status": "aprovado", "legenda_editorial": "Legenda revisada pelo moderador."},
        )
        self.assertEqual(r_mod.status_code, 200)
        self.assertEqual(r_mod.get_json()["item"]["status"], "aprovado")

        r_res = self.client.post(f"/api/zeladoria/{item['id']}/moderar", json={"status": "resolvido"})
        self.assertEqual(r_res.status_code, 200)
        self.assertEqual(r_res.get_json()["item"]["status"], "resolvido")

        r_card = self.client.get(f"/api/zeladoria/{item['id']}/card")
        self.assertEqual(r_card.status_code, 200)
        self.assertEqual(r_card.mimetype, "image/png")
        self.assertTrue(r_card.data.startswith(b"\x89PNG"))

    def test_check_update_github_release(self):
        fake_release = json.dumps({
            "tag_name": "v9.9.0",
            "name": "SDP v9.9.0",
            "html_url": "https://github.com/ramuh26/Seguindo-Dinheiro-P-blico/releases/tag/v9.9.0",
            "assets": [
                {
                    "name": "SDP.exe",
                    "browser_download_url": "https://github.com/ramuh26/Seguindo-Dinheiro-P-blico/releases/download/v9.9.0/SDP.exe",
                }
            ],
        }).encode("utf-8")

        class _FakeResp:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self):
                return fake_release

        with patch("urllib.request.urlopen", return_value=_FakeResp()):
            resp = self.client.get("/api/check-update")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["update_available"])
        self.assertEqual(data["latest_version"], "v9.9.0")
        self.assertTrue(data["download_url"].endswith("SDP.exe"))


if __name__ == "__main__":
    unittest.main()
