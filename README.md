# S.D.P — Seguindo Dinheiro Público

Ferramenta independente de auditoria cívica e rastreamento de gastos públicos municipais, com versão **Desktop para Windows** (`monitoramento_app.py` / `SDP.exe`) e **Portal Web para consulta online** (`web_app.py`).

## O que o S.D.P faz

1. **Gestão & Atos Oficiais:** Consolida contratos e licitações da Prefeitura (Executivo) e da Câmara (Legislativo), além de publicações em Diários Oficiais.
2. **Pessoal & Viagens:** Consulta da folha de pagamento dos servidores e das diárias/viagens oficiais.
3. **Finanças & Rastreamento:** Consulta de empenhos, obras públicas, convênios, frota de veículos e **Rastro de Publicidade** (lê liquidações contábeis de agências para identificar os veículos/portais/canais finais e desconta anulações).
4. **Emendas Impositivas & TransfereGov (Pix):** Reúne emendas municipais, estaduais e **Transferências Especiais Federais (Emendas Pix)** pelo CNPJ da prefeitura, destacando alertas de aplicação (como shows e festas).
5. **Auditoria & Sinais de Atenção:** Sinais descritivos (dispensas, aditivos, concentração de fornecedores) com link direto para conferência na fonte oficial.

---

## Como rodar no seu computador

### 1. Instalar dependências
```bash
pip install -r requirements.txt
```

### 2. Aplicativo Desktop (com coleta de dados)
```bash
python monitoramento_app.py
```

### 3. Site Web para Consulta Online
Após coletar os dados no banco local (`fiscal_povo.db`), inicie o portal web:
```bash
python web_app.py
```
Acesse no navegador: `http://127.0.0.1:5000` (ou publique em nuvem com o `Procfile` incluído usando `gunicorn`).

---

## Como adaptar para qualquer outra cidade do Brasil

1. Copie o arquivo `config_cidade.exemplo.json` para **`config_cidade.json`**.
2. Preencha:
   - `city_name`, `city_uf` e `city_ibge` (código IBGE de 7 dígitos);
   - `prefeitura_cnpj` e `camara_cnpj` (apenas números);
   - `portal_prefeitura_base` e `portal_camara_base` (se a cidade usar o padrão Contass; caso use outro fornecedor, deixe `""` para rodar todas as fontes nacionais automáticas: **PNCP**, **TransfereGov / Emendas Pix** e **Querido Diário**).
3. Inicie o programa ou o site normalmente — os títulos, coletores e links se ajustam automaticamente para a nova cidade.

---

## Gerar executável Windows (`SDP.exe`)
```powershell
powershell -ExecutionPolicy Bypass -File .\build_and_update.ps1
```
