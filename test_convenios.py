import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import monitoramento_app as app
import web_app


class TestConveniosFilantropicos(unittest.TestCase):
    def test_fix_mojibake_cleans_latin1_utf8_without_corrupting_valid_utf8(self):
        broken = "TransferÃªncia de recursos necessÃ¡rios para promoÃ§Ã£o Ã\xa0 cultura."
        fixed = app._fix_mojibake(broken)
        self.assertEqual(fixed, "Transferência de recursos necessários para promoção à cultura.")

        already_clean = "Custeio Geral para APAC de Pirapora — Transferência de recursos."
        self.assertEqual(app._fix_mojibake(already_clean), already_clean)

    def test_enrich_convenio_concedido_extracts_apac_details(self):
        raw_item = {
            "id_coluna": 4,
            "numeroconvenio": "09/2025",
            "beneficiario": 164479,
            "nome_beneficiario": "ASSOCIACAO DE PROTECAO E ASSISTENCIA AOS CONDENADOS  APAC  PIRAPORA",
            "tipoinstrumento": "04 - TERMO DE FOMENTO",
            "status": "VIGENTE",
            "objeto": "Transferência de recursos financeiros para custear a APAC.",
            "orgao": "Prefeitura",
        }
        mocked_props = {
            "convenios": {
                "id_coluna": 4,
                "numeroconvenio": "09/2025",
                "dtassinatura": "23/12/2025",
                "dtinivigencia": "24/12/2025",
                "dtfimvigencia": "24/12/2026",
                "dtvigencia": "24/12/2025 até 24/12/2026",
                "valortotal": "R$ 53.947,05",
                "valorrepasse": "R$ 53.947,05",
                "valorcontrapartida": "R$ 0,00",
                "tipoinstrumento": "04 - TERMO DE FOMENTO",
                "status": "VIGENTE",
                "nome_beneficiario": "ASSOCIACAO DE PROTECAO E ASSISTENCIA AOS CONDENADOS  APAC  PIRAPORA",
                "nome_responsassinatura": "ALEXANDRO COSTA CESAR",
                "orgao": "8 - SECRETARIA MUNICIPAL DE ASSISTENCIA SOCIAL",
                "objeto": "Transferência de recursos financeiros para custear os serviços gerais da APAC de Pirapora.",
            },
            "vinculacoesEmendas": [
                {
                    "c04_parlamentarproponente": "Alice Soares Fonseca",
                    "c04_anoemenda": 2025,
                    "c04_tipoemenda": "individual",
                    "c04_valoralocado": "10000.00",
                }
            ],
            "repasses": [{"valor": "R$ 53.947,05"}],
            "prestacaocontas": [],
            "documentos": [
                {"c15_nomearquivo": "Termo de Fomento 09_Proc._adm._412_2025.pdf"}
            ],
        }
        with patch.object(app, "fetch_inertia_props", return_value=mocked_props) as mock_fetch:
            enriched = app.enrich_convenio_concedido("https://transparencia.pmpirapora.contassconsultoria.com.br", raw_item)

        mock_fetch.assert_called_once()
        self.assertEqual(enriched["orgao_sdp"], "Prefeitura")
        self.assertEqual(enriched["secretaria_gestora"], "8 - SECRETARIA MUNICIPAL DE ASSISTENCIA SOCIAL")
        self.assertEqual(enriched["valortotal"], "R$ 53.947,05")
        self.assertEqual(enriched["dtassinatura"], "23/12/2025")
        self.assertIn("Alice Soares Fonseca", enriched["emendas_resumo"])
        self.assertIn("Termo de Fomento 09_Proc._adm._412_2025.pdf", enriched["documentos_resumo"])
        self.assertTrue(enriched["url"].endswith("/conveniosconcedidos/moredetails/4"))

    def test_save_and_load_convenios_preserves_beneficiario_orgao_and_values(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_conv.db")
            with patch.object(app, "DATABASE_PATH", db_path), patch.object(app, "DB_PATH", db_path, create=True):
                app.initialize_database()
                app.save_convenios([
                    {
                        "id_coluna": 4,
                        "tipo_convenio": "Concedido",
                        "numeroconvenio": "09/2025",
                        "beneficiario": 164479,
                        "nome_beneficiario": "APAC PIRAPORA",
                        "tipoinstrumento": "04 - TERMO DE FOMENTO",
                        "status": "VIGENTE",
                        "dtassinatura": "23/12/2025",
                        "dtvigencia": "24/12/2025 até 24/12/2026",
                        "valortotal": "R$ 53.947,05",
                        "valor_repasse": "R$ 53.947,05",
                        "valor_contrapartida": "R$ 0,00",
                        "objeto": "TransferÃªncia para custeio da APAC",
                        "secretaria_gestora": "8 - SECRETARIA MUNICIPAL DE ASSISTENCIA SOCIAL",
                        "responsavel_assinatura": "ALEXANDRO COSTA CESAR",
                        "emendas_resumo": "Alice Soares Fonseca (2025, individual) — R$ 10.000,00",
                        "repasses_resumo": "1 repasse(s) (R$ 53.947,05)",
                        "documentos_resumo": "Termo_09_2025.pdf",
                        "url": "https://transparencia.pmpirapora.contassconsultoria.com.br/conveniosconcedidos/moredetails/4",
                        "orgao": "Prefeitura",
                        "orgao_sdp": "Prefeitura",
                    }
                ])
                loaded = app.load_convenios_from_db()

        self.assertEqual(len(loaded), 1)
        row = loaded[0]
        self.assertEqual(row["beneficiario"], "APAC PIRAPORA")
        self.assertEqual(row["orgao"], "Prefeitura")
        self.assertEqual(row["secretaria_gestora"], "8 - SECRETARIA MUNICIPAL DE ASSISTENCIA SOCIAL")
        self.assertAlmostEqual(row["valor"], 53947.05, places=2)
        self.assertEqual(row["objeto"], "Transferência para custeio da APAC")
        self.assertEqual(row["status"], "VIGENTE")
        self.assertEqual(row["tipoinstrumento"], "04 - TERMO DE FOMENTO")
        self.assertIn("Alice Soares Fonseca", row["emendas_resumo"])

    def test_web_api_convenios_endpoint_filters_tipo_and_search(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_web_conv.db")
            with patch.object(app, "DATABASE_PATH", db_path), patch.object(app, "DB_PATH", db_path, create=True):
                app.initialize_database()
                app.save_convenios([
                    {
                        "id_coluna": 4,
                        "tipo_convenio": "Concedido",
                        "numeroconvenio": "09/2025",
                        "nome_beneficiario": "APAC PIRAPORA",
                        "tipoinstrumento": "04 - TERMO DE FOMENTO",
                        "status": "VIGENTE",
                        "dtassinatura": "23/12/2025",
                        "valortotal": "R$ 53.947,05",
                        "objeto": "Custeio APAC",
                        "url": "https://exemplo/conveniosconcedidos/moredetails/4",
                        "orgao_sdp": "Prefeitura",
                    },
                    {
                        "id_coluna": 95,
                        "tipo_convenio": "Recebido",
                        "numeroconvenio": "1261004155/2026",
                        "beneficiario_nome": "MINAS GERAIS",
                        "dtassinatura": "25/06/2026",
                        "valortotal": "R$ 3.500.000,00",
                        "objeto": "Construção de Creche",
                        "url": "https://exemplo/conveniosrecebidos/moredetails/95",
                        "orgao_sdp": "Prefeitura",
                    },
                ])

            with patch.object(web_app, "DB_PATH", db_path):
                client = web_app.app.test_client()
                resp_conc = client.get("/api/convenios?tipo=Concedido&q=APAC")
                self.assertEqual(resp_conc.status_code, 200)
                data_conc = resp_conc.get_json()
                self.assertEqual(data_conc["total"], 1)
                self.assertEqual(data_conc["items"][0]["beneficiario"], "APAC PIRAPORA")
                self.assertAlmostEqual(data_conc["items"][0]["valor"], 53947.05, places=2)


if __name__ == "__main__":
    unittest.main()
