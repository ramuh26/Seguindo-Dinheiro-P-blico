import unittest
import auditoria_valores
import monitoramento_app
import web_app


class TestAuditoriaValoresEImpostometro(unittest.TestCase):
    def test_outlier_muito_acima_da_media(self):
        contracts = [
            {"number": "01/2026", "year": "2026", "modality": "Pregão Eletrônico", "object_text": "Aquisição de medicamentos básicos", "supplier": "Farmácia A", "amount": 40000.0, "url": "https://exemplo/1"},
            {"number": "02/2026", "year": "2026", "modality": "Pregão Eletrônico", "object_text": "Aquisição de medicamentos hospitalares", "supplier": "Farmácia B", "amount": 45000.0, "url": "https://exemplo/2"},
            {"number": "03/2026", "year": "2026", "modality": "Pregão Eletrônico", "object_text": "Compra de medicamentos para UBS", "supplier": "Farmácia C", "amount": 50000.0, "url": "https://exemplo/3"},
            {"number": "04/2026", "year": "2026", "modality": "Pregão Eletrônico", "object_text": "Fornecimento de medicamentos diversos", "supplier": "Farmácia Outlier", "amount": 420000.0, "url": "https://exemplo/4"},
        ]
        alerts = auditoria_valores.analyze_contract_price_outliers(contracts)
        outliers = [a for a in alerts if a["alert_type"] == "Valor muito acima da média"]
        self.assertEqual(len(outliers), 1)
        self.assertEqual(outliers[0]["entity"], "Farmácia Outlier")
        self.assertIn("Média dos pares", outliers[0]["evidence"])
        self.assertIn("Mediana dos pares", outliers[0]["evidence"])

    def test_dispensa_acima_do_teto_art75(self):
        contracts = [
            {"number": "10/2026", "year": "2026", "modality": "Dispensa de Licitação", "object_text": "Compra de material de escritório", "supplier": "Papelaria X", "amount": 85000.0, "url": "https://exemplo/10"},
            {"number": "11/2026", "year": "2026", "modality": "Dispensa de Licitação", "object_text": "Compra de café e açúcar", "supplier": "Mercado Y", "amount": 12000.0, "url": "https://exemplo/11"},
            {"number": "12/2026", "year": "2026", "modality": "Dispensa de Licitação", "object_text": "Reforma e obra de cobertura escolar", "supplier": "Construtora Z", "amount": 160000.0, "url": "https://exemplo/12"},
        ]
        alerts = auditoria_valores.analyze_contract_price_outliers(contracts)
        tetos = [a for a in alerts if a["alert_type"] == "Dispensa acima do teto legal (Art. 75)"]
        entities = {a["entity"] for a in tetos}
        self.assertEqual(entities, {"Papelaria X", "Construtora Z"})

    def test_integracao_generate_explainable_alerts(self):
        contracts = [
            {"number": "01", "year": "2026", "modality": "Dispensa", "object_text": "Serviço de limpeza predial", "supplier": "Limpa Tudo", "amount": 90000.0, "cnpj": "12345678000199", "url": "https://exemplo/1"},
        ]
        alerts = monitoramento_app.generate_explainable_alerts(contracts, [])
        types = {a["alert_type"] for a in alerts}
        self.assertIn("Dispensa acima do teto legal (Art. 75)", types)

    def test_endpoint_impostometro_web(self):
        client = web_app.app.test_client()
        r = client.get("/api/impostometro")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertIn("cidade", data)
        self.assertIn("ok", data)

    def test_conferencia_cruzada_fundacao_fontes_links(self):
        contracts = [
            {
                "number": "CONVÊNIO 020/2025",
                "year": "2025",
                "source": "Diário Oficial AMM-MG",
                "url": "https://www.diariomunicipal.com.br/amm-mg/materia/B79A008E",
            }
        ]
        gazettes = [
            {
                "edition": "4174",
                "published": "18/12/2025",
                "title": "Prestação de Contas Fundação Dr. Moisés Magalhães",
                "excerpt": "Plano operativo e metas SUS da Fundação Dr. Moisés.",
                "url": "https://www.diariomunicipal.com.br/amm-mg/materia/B79A008E",
            }
        ]
        res = auditoria_valores.build_entity_cross_audit_evidence(
            entity_terms=["moises", "moisés"],
            cnpj="20566037000100",
            contracts_matched=contracts,
            gazettes=gazettes,
            db_path=None,
        )
        self.assertIn("CONFERÊNCIA CRUZADA AUTOMÁTICA", res["evidence"])
        self.assertIn("https://www.diariomunicipal.com.br/amm-mg/materia/B79A008E", res["evidence"])
        self.assertEqual(res["counts"]["prestacoes"], 1)

    def test_destino_impostos_web(self):
        client = web_app.app.test_client()
        r = client.get("/api/destino-impostos")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertIn("areas", data)
        self.assertIn("total_pago", data)

    def test_list_expenses_by_area_e_detalhes_web(self):
        import os
        db_path = os.path.join(os.path.dirname(__file__), "fiscal_povo.db")
        items = auditoria_valores.list_expenses_by_area(db_path, "Saúde e Hospitalar", limit=20)
        self.assertGreater(len(items), 0)
        self.assertIn("creditor", items[0])
        self.assertIn("amount_pago", items[0])
        self.assertIn("url", items[0])

        client = web_app.app.test_client()
        r = client.get("/api/destino-impostos/detalhes?area=Sa%C3%BAde%20e%20Hospitalar")
        self.assertEqual(r.status_code, 200)
        det = r.get_json()
        self.assertEqual(det.get("area"), "Saúde e Hospitalar")
        self.assertGreater(len(det.get("items", [])), 0)


if __name__ == "__main__":
    unittest.main()
