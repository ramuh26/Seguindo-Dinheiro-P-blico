# -*- coding: utf-8 -*-
import os
import tempfile
import unittest
from unittest.mock import MagicMock

import auditoria_shows
import web_app


class TestAuditoriaShows(unittest.TestCase):
    def setUp(self):
        auditoria_shows._IBGE_PEERS_CACHE.clear()

    def test_fetch_ibge_peer_cities_parsing_and_sorting(self):
        mock_payload = [{
            "resultados": [{
                "series": [
                    {"localidade": {"id": "3151206", "nome": "Pirapora - MG"}, "serie": {"2022": "55606"}},
                    {"localidade": {"id": "3169406", "nome": "Três Pontas - MG"}, "serie": {"2022": "55255"}},
                    {"localidade": {"id": "3152105", "nome": "Ponte Nova - MG"}, "serie": {"2022": "57776"}},
                    {"localidade": {"id": "3106200", "nome": "Belo Horizonte - MG"}, "serie": {"2022": "2315560"}},
                    {"localidade": {"id": "3161106", "nome": "São Francisco - MG"}, "serie": {"2022": "52762"}},
                ]
            }]
        }]
        fake_resp = MagicMock()
        fake_resp.json.return_value = mock_payload
        fake_resp.raise_for_status.return_value = None
        fake_session = MagicMock()
        fake_session.get.return_value = fake_resp

        res = auditoria_shows.fetch_ibge_peer_cities(
            city_ibge="3151206",
            city_name="Pirapora",
            city_uf="MG",
            tolerance=0.25,
            max_peers=10,
            session=fake_session,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["target"]["pop"], 55606)
        peer_names = [p["name"] for p in res["peers"]]
        self.assertNotIn("Pirapora", peer_names)
        self.assertNotIn("Belo Horizonte", peer_names)
        self.assertEqual(peer_names, ["Três Pontas", "Ponte Nova", "São Francisco"])

    def test_fetch_ibge_peer_cities_offline_fallback(self):
        fake_session = MagicMock()
        fake_session.get.side_effect = RuntimeError("Sem internet")
        res = auditoria_shows.fetch_ibge_peer_cities(
            city_ibge="3151206",
            city_name="Pirapora",
            city_uf="MG",
            session=fake_session,
        )
        self.assertTrue(res["ok"])
        self.assertIn("offline", res["source"].lower())
        self.assertEqual(res["target"]["pop"], 55606)
        self.assertGreaterEqual(len(res["peers"]), 5)

    def test_extract_local_shows_filters_non_shows(self):
        contracts = [
            {
                "record_key": "c1",
                "year": "2024",
                "number": "010/2024",
                "supplier": "JG SHOWS LTDA",
                "cnpj": "11.111.111/0001-11",
                "modality": "Inexigibilidade",
                "object_text": "Contratação de show artístico do cantor João Gomes durante o Carnaval de Pirapora.",
                "amount": 552500.0,
                "source": "Portal Pirapora",
                "url": "https://pirapora.mg.gov.br/c1",
            },
            {
                "record_key": "c2",
                "year": "2024",
                "number": "011/2024",
                "supplier": "POSTO CENTRAL LTDA",
                "cnpj": "22.222.222/0001-22",
                "modality": "Pregão Eletrônico",
                "object_text": "Aquisição de combustível óleo diesel S10 para frota municipal.",
                "amount": 420000.0,
            },
            {
                "record_key": "c3",
                "year": "2024",
                "number": "012/2024",
                "supplier": "SANITARIOS BRASIL LTDA",
                "cnpj": "33.333.333/0001-33",
                "modality": "Pregão",
                "object_text": "Locação de banheiro químico e gradil para evento municipal.",
                "amount": 35000.0,
            },
        ]
        shows = auditoria_shows.extract_local_shows(contracts, target_pop=55606)
        self.assertEqual(len(shows), 1)
        self.assertIn("joao gomes", auditoria_shows._norm(shows[0]["artista"]))
        self.assertAlmostEqual(shows[0]["per_capita"], round(552500.0 / 55606.0, 2), places=2)

    def test_sigpub_html_parsing_and_detail_extraction(self):
        search_html = """
        <html><body>
        <select name="busca_avancada[entidade]">
            <option value="24058">Prefeitura de São Francisco</option>
            <option value="506">Prefeitura de Três Pontas</option>
        </select>
        <ul>
            <li class="materia-card">
                <h2 class="materia-card__titulo"><a href="/amm-mg/materia/ABC123">INEXIGIBILIDADE Nº 010/2025 - SHOW ARTÍSTICO</a></h2>
                <span class="materia-card__orgao">Prefeitura de São Francisco</span>
                <p class="materia-card__trecho">Contratação de show artístico do cantor João Gomes para festa da cidade.</p>
                <dl class="materia-card__dados"><dt>Circulação</dt><dd>10/08/2025</dd></dl>
            </li>
            <li class="materia-card">
                <h2 class="materia-card__titulo"><a href="/amm-mg/materia/XYZ999">DECRETO MUNICIPAL Nº 12/2025</a></h2>
                <span class="materia-card__orgao">Prefeitura de São Francisco</span>
                <p class="materia-card__trecho">Nomeação de comissão permanente de avaliação de imóveis.</p>
            </li>
        </ul>
        </body></html>
        """
        ents = auditoria_shows.parse_sigpub_entities(search_html)
        self.assertEqual(len(ents), 2)
        cards = auditoria_shows.parse_sigpub_search_cards(search_html, "https://www.diariomunicipal.com.br/amm-mg")
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]["url"], "https://www.diariomunicipal.com.br/amm-mg/materia/ABC123")

        detail_html = """
        <html><body>
        <style>table.mat td { color: #000; }</style>
        <div class="materia__conteudo">
            CONTRATANTE: MUNICÍPIO DE SÃO FRANCISCO - CNPJ: 11.222.333/0001-44.
            CONTRATADA: JG SHOWS LTDA - CNPJ: 44.555.666/0001-77.
            FUNDAMENTO: Inexigibilidade de Licitação nº 010/2025, Art. 74, II da Lei 14.133/2021.
            OBJETO: Contratação de apresentação musical do cantor João Gomes durante o aniversário da cidade.
            VALOR GLOBAL: R$ 280.000,00 (duzentos e oitenta mil reais).
        </div>
        </body></html>
        """
        parsed = auditoria_shows.parse_sigpub_matter_detail(detail_html, cards[0])
        self.assertIsNotNone(parsed)
        self.assertNotIn("table.mat", parsed["object_text"])
        self.assertEqual(parsed["amount"], 280000.0)
        self.assertEqual(parsed["cnpj"], "44.555.666/0001-77")
        self.assertIn("joao gomes", auditoria_shows._norm(parsed["artist"]))
        self.assertEqual(parsed["year"], "2025")

    def test_analyze_and_alerts_same_artist_and_outlier(self):
        contracts = [
            {
                "record_key": "k1",
                "year": "2024",
                "number": "001/2024",
                "supplier": "JG SHOWS LTDA",
                "modality": "Inexigibilidade",
                "object_text": "Show artístico nacional do cantor João Gomes.",
                "amount": 552500.0,
                "url": "https://pirapora.mg.gov.br/k1",
            },
            {
                "record_key": "k2",
                "year": "2024",
                "number": "002/2024",
                "supplier": "GT PRODUCOES LTDA",
                "modality": "Inexigibilidade",
                "object_text": "Show artístico do cantor Pedro Sampaio.",
                "amount": 460000.0,
                "url": "https://pirapora.mg.gov.br/k2",
            },
        ]
        peer_shows = [
            {
                "record_key": "p1",
                "peer_city": "São Francisco",
                "peer_uf": "MG",
                "peer_ibge": "3161106",
                "peer_pop": 52762,
                "year": "2024",
                "artist": "João Gomes",
                "supplier": "JG SHOWS LTDA",
                "amount": 280000.0,
                "source": "Diário Oficial (MG)",
                "url": "https://www.diariomunicipal.com.br/amm-mg/materia/P1",
            },
            {
                "record_key": "p2",
                "peer_city": "Lagoa da Prata",
                "peer_uf": "MG",
                "peer_ibge": "3137205",
                "peer_pop": 51412,
                "year": "2025",
                "artist": "Banda Regional",
                "supplier": "PRODUTORA MINAS LTDA",
                "amount": 80000.0,
                "source": "Diário Oficial (MG)",
                "url": "https://www.diariomunicipal.com.br/amm-mg/materia/P2",
            },
        ]
        alerts = auditoria_shows.generate_show_peer_alerts(
            contracts,
            peer_shows=peer_shows,
            city_name="Pirapora",
            city_uf="MG",
            city_ibge="3151206",
            target_pop=55606,
        )
        types = [a["alert_type"] for a in alerts]
        self.assertIn("Show artístico acima de cidade similar", types)
        self.assertIn("Cachê de show muito acima de cidades similares", types)

    def test_sqlite_cache_and_web_endpoint(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "test_shows.db")
            auditoria_shows.init_peer_shows_table(db_path)

            # Cria tabela contracts mínima para o relatório completo
            import sqlite3
            conn = sqlite3.connect(db_path)
            conn.execute("""
                CREATE TABLE contracts (
                    record_key TEXT UNIQUE, year TEXT, number TEXT, supplier TEXT,
                    cnpj TEXT, modality TEXT, object_text TEXT, date_text TEXT,
                    amount REAL, source TEXT, url TEXT
                )
            """)
            conn.execute("""
                INSERT INTO contracts VALUES (
                    'c_show_1', '2025', '050/2025', 'EVOLUTION PRODUTORA', '12.345.678/0001-99',
                    'Inexigibilidade', 'Contratação de show artístico da banda Raça Negra',
                    '2025-05-10', 350000.0, 'Portal Municipal', 'https://pirapora.mg.gov.br/c50'
                )
            """)
            conn.commit()
            conn.close()

            target = {"ibge": "3151206", "name": "Pirapora", "uf": "MG", "pop": 55606}
            peers = [{"ibge": "3161106", "name": "São Francisco", "uf": "MG", "pop": 52762, "diff_pct": -5.1}]
            peer_recs = [{
                "record_key": "peer_1",
                "peer_city": "São Francisco",
                "peer_uf": "MG",
                "peer_ibge": "3161106",
                "peer_pop": 52762,
                "year": "2025",
                "date_text": "12/06/2025",
                "artist": "Dupla Teste",
                "supplier": "PROD TESTE",
                "cnpj": "99.888.777/0001-66",
                "modality": "Inexigibilidade",
                "object_text": "Show artístico Dupla Teste",
                "amount": 90000.0,
                "source": "Diário Oficial (MG)",
                "url": "https://www.diariomunicipal.com.br/amm-mg/materia/TESTE",
            }]
            auditoria_shows.save_peer_shows_cache(db_path, target, peers, peer_recs, "https://www.diariomunicipal.com.br/amm-mg")

            orig_db = web_app.DB_PATH
            try:
                web_app.DB_PATH = db_path
                client = web_app.app.test_client()
                resp = client.get("/api/shows-comparativo")
                self.assertEqual(resp.status_code, 200)
                data = resp.get_json()
                self.assertTrue(data["ok"])
                self.assertEqual(data["summary"]["local_count"], 1)
                self.assertEqual(data["summary"]["peer_shows_count"], 1)
                self.assertEqual(len(data["items"]), 2)
            finally:
                web_app.DB_PATH = orig_db

    def test_artist_phrase_matching_rejects_street_and_company_names(self):
        txt_ok = "contratacao do cantor Alexandre Pires para show na Expo"
        txt_bad = "em favor de EMMANUEL DE MORAIS ALEXANDRE com sede na Praca Ferreira Pires - Formiga"
        self.assertTrue(auditoria_shows._card_matches_artist(txt_ok, "ALEXANDRE PIRES"))
        self.assertFalse(auditoria_shows._card_matches_artist(txt_bad, "ALEXANDRE PIRES"))
        self.assertTrue(auditoria_shows._card_matches_artist('show do Nadson "O Ferinha" na festa', 'NADSON "O FERINHA'))

    def test_amount_for_artist_uses_table_row_value(self):
        text = (
            "ITEM 01 Show 07/08/2025: Dennis DJ 1 R$ 425.000,00 "
            "02 Show 08/08/2025: Vitor Kley 1 R$ 150.000,00 "
            "03 Show 09/08/2025: Belo 1 R$ 530.000,00 Valor total R$ 1.105.000,00"
        )
        self.assertEqual(auditoria_shows._amount_for_artist(text, "DENNIS DJ", 1105000.0), 425000.0)
        # sem o artista na tabela com varios valores: ambiguo
        self.assertEqual(auditoria_shows._amount_for_artist(text, "ARTISTA INEXISTENTE", 1105000.0), 0.0)
        # valor unico: mantem o valor padrao
        self.assertEqual(auditoria_shows._amount_for_artist("show por R$ 90.000,00", "QUALQUER NOME", 90000.0), 90000.0)

    def test_build_artist_comparison_more_and_less(self):
        local = [{"artista": "LEO SANTANA", "artista_busca": "LÉO SANTANA", "valor": 515000.0, "per_capita": 9.26, "ano": "2024"}]
        peers = [
            {"artista": "LÉO SANTANA", "valor": 250000.0, "per_capita": 4.0, "cidade": "Nova Ponte/MG", "populacao": 12000, "ano": "2021", "url": "u1"},
            {"artista": "LÉO SANTANA", "valor": 625000.0, "per_capita": 20.0, "cidade": "Itatiaiuçu/MG", "populacao": 11000, "ano": "2025", "url": "u2"},
            {"artista": "OUTRO ARTISTA", "valor": 100000.0, "per_capita": 1.0, "cidade": "X/MG", "populacao": 1, "ano": "2025", "url": "u3"},
        ]
        rows = auditoria_shows.build_artist_comparison(local, peers, city_name="Pirapora")
        self.assertEqual(len(rows), 2)
        by_city = {r["cidade"]: r for r in rows}
        self.assertGreater(by_city["Nova Ponte/MG"]["diff_valor"], 0)
        self.assertIn("a mais", by_city["Nova Ponte/MG"]["veredito"])
        self.assertLess(by_city["Itatiaiuçu/MG"]["diff_valor"], 0)
        self.assertIn("a menos", by_city["Itatiaiuçu/MG"]["veredito"])


if __name__ == "__main__":
    unittest.main()
