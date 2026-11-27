"""
Suite de Testes Automatizados - Fiscal do Povo (Pirapora/MG)
Testes obrigatórios conforme briefing:
1. Sintaxe e inicialização no Windows.
2. Funções de análise com dados sintéticos de teste.
3. Coleta real de cada fonte implementada.
4. Comparação de totais e registros com resposta oficial.
5. Falhas de conexão, resposta 429, página vazia, ausência de CNPJ e cancelamento.
6. Concorrência: confirmação de que pesquisa antiga não sobrescreve pesquisa nova.
"""

import sys
import unittest
import tkinter as tk
from unittest.mock import MagicMock, patch
import requests

# Importar o aplicativo
import monitoramento_app as app


class TestSuiteFiscalDoPovo(unittest.TestCase):

    # ============================================================
    # TESTE 1: SINTAXE, IMPORTAÇÕES E INICIALIZAÇÃO
    # ============================================================
    def test_01_syntax_and_initialization(self):
        print("\n--- TESTE 1: Sintaxe, Constantes e Inicialização ---")
        # 1. Checar constantes obrigatórias
        self.assertTrue(hasattr(app, "PNCP_FIRST_YEAR"), "PNCP_FIRST_YEAR deve estar definido")
        self.assertEqual(app.PNCP_FIRST_YEAR, 2021)
        self.assertEqual(app.CITY_IBGE, "3151206", "Código IBGE de Pirapora com dígito deve ser 3151206")
        self.assertEqual(app.CITY_IBGE_PREFIX, "315120")
        self.assertEqual(app.CITY_NAME, "Pirapora")
        self.assertTrue(len(app.CITY_ORGS) > 0)
        self.assertEqual(app.CITY_ORGS[0]["cnpj"], "23539463000121")

        # 2. Inicializar banco de dados
        app.initialize_database()
        conn = app.db_connection()
        try:
            cur = conn.cursor()
            tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            for required_table in ("contracts", "gazettes", "alerts", "source_status"):
                self.assertIn(required_table, tables, f"Tabela {required_table} deve existir no SQLite")
        finally:
            conn.close()

        # 3. Inicializar GUI sem entrar no mainloop
        root = tk.Tk()
        root.withdraw()  # Não exibir janela durante testes
        app_instance = app.MonitoramentoApp(root)
        self.assertIsNotNone(app_instance.root)
        self.assertIsNotNone(app_instance.notebook)
        self.assertIsNotNone(app_instance.tree_contratos)
        self.assertIsNotNone(app_instance.tree_alertas)
        self.assertIsNotNone(app_instance.tree_diarios)
        self.assertIsNotNone(app_instance.tree_fontes)
        root.destroy()
        print("-> Teste 1 PASSOU: Sintaxe, constantes, banco e inicialização Tkinter íntegros.")

    # ============================================================
    # TESTE 2: FUNÇÕES DE ANÁLISE COM DADOS SINTÉTICOS
    # ============================================================
    def test_02_analysis_with_mock_data(self):
        print("\n--- TESTE 2: Análise e Alertas com Dados Sintéticos ---")
        mock_contracts = [
            # Fornecedor recorrente e com concentração (Empresa Alfa: 3 contratos, total 800k de 1 milhão = 80%)
            {
                "year": "2024",
                "number": "001/2024",
                "supplier": "EMPRESA ALFA LTDA",
                "cnpj": "11222333000144",
                "modality": "Pregão Eletrônico",
                "object_text": "Serviços de manutenção predial continuada",
                "amount": 300000.0,
                "url": "https://exemplo.com/c1",
                "additives_summary": "",
            },
            {
                "year": "2024",
                "number": "002/2024",
                "supplier": "EMPRESA ALFA LTDA",
                "cnpj": "11222333000144",
                "modality": "Pregão Eletrônico",
                "object_text": "Reforma do centro cultural",
                "amount": 300000.0,
                "url": "https://exemplo.com/c2",
                "additives_summary": "Aditivo 1: Prorrogação de prazo",
            },
            {
                "year": "2024",
                "number": "003/2024",
                "supplier": "EMPRESA ALFA LTDA",
                "cnpj": "11222333000144",
                "modality": "Pregão Eletrônico",
                "object_text": "Serviços complementares",
                "amount": 200000.0,
                "url": "https://exemplo.com/c3",
                "additives_summary": "",
            },
            # Contratação direta (Dispensa)
            {
                "year": "2024",
                "number": "004/2024",
                "supplier": "FORNECEDOR BETA",
                "cnpj": "99888777000155",
                "modality": "Dispensa de Licitação",
                "object_text": "Aquisição emergencial de medicamentos hospitalares",
                "amount": 100000.0,
                "url": "https://exemplo.com/c4",
                "additives_summary": "",
            },
            # Contrato com ausência de CNPJ (para testar tolerância)
            {
                "year": "2024",
                "number": "005/2024",
                "supplier": "FORNECEDOR GAMA",
                "cnpj": "",
                "modality": "Pregão",
                "object_text": "Material escolar",
                "amount": 100000.0,
                "url": "https://exemplo.com/c5",
                "additives_summary": "",
            },
        ]

        mock_gazettes = [
            {
                "published": "2024-05-10",
                "title": "Aviso de Dispensa de Licitação",
                "organ": "Secretaria de Saúde",
                "excerpt": "Ratifico a dispensa de licitação para aquisição emergencial de medicamentos.",
                "url": "https://exemplo.com/diario1",
                "term": "dispensa",
                "code": "A1B2C3",
                "edition": "100",
            }
        ]

        alerts = app.generate_explainable_alerts(mock_contracts, mock_gazettes)
        self.assertTrue(len(alerts) > 0, "Deveria ter gerado alertas para os dados sintéticos")

        alert_types = [a["alert_type"] for a in alerts]
        print(f"Sinais gerados na amostra de teste: {set(alert_types)}")

        # Verificar sinais esperados
        self.assertIn("Fornecedor recorrente", alert_types, "Deve identificar fornecedor com 3+ contratos")
        self.assertIn("Concentração financeira na amostra", alert_types, "Deve identificar concentração >= 25%")
        self.assertTrue(any("dispensa" in t.lower() for t in alert_types), "Deve identificar contratação direta")
        self.assertIn("Aditivo contratual registrado", alert_types, "Deve identificar termo aditivo")
        self.assertIn("Termo em diário oficial", alert_types, "Deve identificar menção relevante em diário")

        # Verificar que todos os alertas são explicáveis e possuem os 5 campos essenciais
        for a in alerts:
            self.assertTrue(a.get("alert_type"), "Alerta deve ter tipo/título")
            self.assertTrue(a.get("rule"), "Alerta deve ter a regra exata aplicada")
            self.assertTrue(a.get("reason"), "Alerta deve ter o motivo explicável")
            self.assertTrue(a.get("evidence"), "Alerta deve apresentar evidências/registros")
            self.assertTrue(a.get("limitations"), "Alerta deve declarar explicitamente as limitações")
            self.assertTrue(a.get("url"), "Alerta deve conter link para verificação")

        print("-> Teste 2 PASSOU: Motor de regras gerou alertas explicáveis completos com limitações.")

    # ============================================================
    # TESTE 3: COLETA REAL DAS FONTES IMPLEMENTADAS
    # ============================================================
    def test_03_real_live_collection_sources(self):
        print("\n--- TESTE 3: Coleta Real das Fontes Oficiais ---")
        dummy_cb = lambda msg: None

        # 1. Testar Portal Municipal (Contass Pirapora) para 2024
        print("Consultando Portal da Prefeitura (Contass) em tempo real...")
        records_mun, status_mun = app.collect_municipal_contracts("2024", dummy_cb, max_detail_fetches=5)
        print(f"Portal Municipal: {len(records_mun)} registros coletados. Estado: {status_mun['state']}")
        self.assertGreater(len(records_mun), 50, "Portal Municipal deve retornar mais de 50 contratos em 2024")
        self.assertEqual(status_mun["state"], "dados coletados")
        # Verificar campos do primeiro contrato
        first_c = records_mun[0]
        self.assertTrue(first_c.get("number"))
        self.assertTrue(first_c.get("supplier"))
        self.assertIsNotNone(first_c.get("amount"))

        # 2. Testar PNCP Oficial para 2024
        print("Consultando PNCP Oficial em tempo real...")
        records_pncp, status_pncp = app.collect_pncp_contracts("2024", dummy_cb)
        print(f"PNCP: {len(records_pncp)} registros coletados. Estado: {status_pncp['state']}")
        self.assertGreater(len(records_pncp), 10, "PNCP deve retornar registros de Pirapora para 2024")
        self.assertEqual(status_pncp["state"], "dados coletados")
        # Verificar dados do PNCP
        first_p = records_pncp[0]
        self.assertTrue(first_p.get("supplier"))
        self.assertTrue(first_p.get("cnpj"), "Contrato do PNCP deve ter CNPJ")

        # 3. Testar Diário Oficial AMM-MG para 2024
        print("Consultando Diário Oficial dos Municípios Mineiros (AMM-MG) em tempo real...")
        records_amm, status_amm = app.collect_amm_gazettes("2024", dummy_cb)
        print(f"AMM-MG: {len(records_amm)} matérias coletadas. Estado: {status_amm['state']}")
        self.assertGreater(len(records_amm), 0, "AMM-MG deve retornar matérias publicadas de Pirapora em 2024")
        self.assertEqual(status_amm["state"], "dados coletados")
        self.assertTrue(records_amm[0].get("url").startswith("http"), "Matéria deve conter link oficial válido")

        print("-> Teste 3 PASSOU: Todas as fontes principais responderam com dados reais autênticos.")

    # ============================================================
    # TESTE 4: COMPARAÇÃO COM RESPOSTA OFICIAL DIRETA
    # ============================================================
    def test_04_compare_with_official_endpoint(self):
        print("\n--- TESTE 4: Comparação de Contratos e Totais com Fonte Oficial Direta ---")
        # Requisição direta de controle ao endpoint municipal
        resp = requests.get(app.URL_PORTAL_CONTRATOS, params={"ano": "2024"}, timeout=20)
        self.assertEqual(resp.status_code, 200)
        official_data = resp.json()
        official_count = len(official_data)
        print(f"Total reportado pela API da Prefeitura para 2024: {official_count} contratos.")

        # Coleta pelo módulo do aplicativo
        records_app, _ = app.collect_municipal_contracts("2024", lambda m: None, max_detail_fetches=2)
        app_count = len(records_app)
        print(f"Total processado pelo aplicativo: {app_count} contratos.")
        self.assertEqual(official_count, app_count, "Quantidade coletada pelo app deve coincidir exatamente com a fonte oficial")

        # Comparar dados do primeiro registro
        off_first = official_data[0]
        matching_app_records = [r for r in records_app if r["number"] == off_first["numeroano"]]
        self.assertTrue(len(matching_app_records) > 0, "Primeiro registro oficial deve constar nos registros do app")
        matched = matching_app_records[0]
        self.assertEqual(matched["supplier"], app.clean_text(off_first["contratado"]))
        print(f"Registro comparado com sucesso: Contrato {matched['number']} - Fornecedor: {matched['supplier']}")
        print("-> Teste 4 PASSOU: Integridade e fidelidade total com os dados oficiais.")

    # ============================================================
    # TESTE 5: TRATAMENTO DE FALHAS, RESPOSTA 429 E CANCELAMENTO
    # ============================================================
    def test_05_resilience_and_error_handling(self):
        print("\n--- TESTE 5: Falhas Simuladas, Rate Limit 429, Ausência de CNPJ e Cancelamento ---")
        dummy_cb = lambda msg: None

        # 1. Testar resposta 429 no PNCP (Rate Limit)
        with patch.object(app.SESSION, "get") as mock_get:
            mock_resp = MagicMock()
            mock_resp.status_code = 429
            mock_get.return_value = mock_resp

            records, status = app.collect_pncp_contracts("2024", dummy_cb)
            self.assertEqual(records, [])
            self.assertIn("HTTP 429", status["details"], "Status deve diagnosticar 429 claramente")
            print("Cenário 429: Tratado com mensagem amigável sem lançar exceção não capturada.")

        # 2. Testar falha de conexão / timeout
        with patch.object(app.SESSION, "get", side_effect=requests.ConnectionError("Falha DNS simulada")):
            records, status = app.collect_municipal_contracts("2024", dummy_cb)
            self.assertEqual(records, [])
            self.assertEqual(status["state"], "fonte indisponível")
            self.assertIn("Falha de conexão", status["details"])
            print("Cenário Falha de Conexão: Detectado estado 'fonte indisponível' preservando execução.")

        # 3. Testar cancelamento de coleta pelo usuário
        cancel_flag = True
        records, status = app.collect_municipal_contracts("2024", dummy_cb, is_cancelled=lambda: cancel_flag)
        self.assertEqual(records, [])
        self.assertEqual(status["state"], "consulta cancelada")
        print("Cenário Cancelamento: Interrompido imediatamente a pedido do usuário.")

        # 4. Testar tolerância a registros sem CNPJ
        contract_no_cnpj = {
            "year": "2024",
            "number": "999/2024",
            "supplier": "FORNECEDOR SEM DOCUMENTO",
            "cnpj": "",
            "object_text": "Compra direta de insumo",
            "amount": 5000.0,
            "url": "https://pncp.gov.br",
        }
        key = app.contract_key(contract_no_cnpj)
        self.assertTrue(key, "Chave de contrato deve ser gerada mesmo na ausência de CNPJ")
        app.save_contracts([contract_no_cnpj])
        loaded = app.load_contracts_from_db("2024")
        self.assertTrue(any(c["supplier"] == "FORNECEDOR SEM DOCUMENTO" for c in loaded))
        print("Cenário Ausência de CNPJ: Salvo e carregado normalmente sem falha de integridade.")

        print("-> Teste 5 PASSOU: Sistema resiliente a falhas de rede, 429, cancelamento e dados parciais.")

    # ============================================================
    # TESTE 6: PROTEÇÃO DE CONCORRÊNCIA E GERAÇÃO MONOTÔNICA
    # ============================================================
    def test_06_concurrency_generation_protection(self):
        print("\n--- TESTE 6: Proteção contra Sobrescrita por Pesquisas Antigas ---")
        root = tk.Tk()
        root.withdraw()
        app_gui = app.MonitoramentoApp(root)

        # Simular início de uma busca (Geração 1)
        app_gui.generation = 1
        
        # O usuário imediatamente inicia outra busca para outro ano (Geração 2)
        app_gui.generation = 2

        # Quando o retorno da Geração 1 chegar atrasado:
        contracts_gen1 = [{"number": "GEN1_OLD", "supplier": "OLD", "year": "2021"}]
        app_gui.finish_collection(contracts_gen1, [], [], [], generation=1)

        # Confirmar que a GUI rejeitou os dados da geração 1
        self.assertNotIn("GEN1_OLD", [c.get("number") for c in app_gui.contracts], "Dados da geração 1 atrasada NÃO devem ser aceitos")
        
        # Agora o retorno legítimo da Geração 2 chega:
        contracts_gen2 = [{"number": "GEN2_NEW", "supplier": "NEW", "year": "2024"}]
        app_gui.finish_collection(contracts_gen2, [], [], [], generation=2)

        self.assertIn("GEN2_NEW", [c.get("number") for c in app_gui.contracts], "Dados da geração ativa DEVEM ser aceitos")
        root.destroy()
        print("-> Teste 6 PASSOU: Race conditions eliminadas via controle estrito de geração monotônica.")


if __name__ == "__main__":
    unittest.main()
