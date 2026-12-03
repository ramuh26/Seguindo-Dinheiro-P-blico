"""
Janelas Modais de Busca Global FTS5 (BM25) e Auditoria OSINT Brasil
Fiscal do Povo Piraporense — Módulo desacoplado de interface Tkinter.
"""

from __future__ import annotations

import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox

import intel_br_apis as intel


def open_global_fts5_modal(app_instance) -> None:
    """Abre janela de busca global instantânea via SQLite FTS5 (BM25) sem acentos."""
    th = app_instance.theme
    win = tk.Toplevel(app_instance.root)
    win.title("Busca Global Instantânea (FTS5 / BM25)")
    win.geometry("980x600")
    win.minsize(780, 460)
    win.configure(bg=th["window_bg"])

    # Cabeçalho
    header = tk.Frame(win, bg=th["header_bg"], padx=16, pady=12)
    header.pack(fill="x")
    tk.Label(
        header,
        text="BUSCA GLOBAL INSTANTÂNEA (SQLite FTS5 — BM25)",
        bg=th["header_bg"],
        fg=th["header_fg"],
        font=("Bahnschrift SemiCondensed", 13, "bold"),
    ).pack(anchor="w")
    tk.Label(
        header,
        text="Pesquisa sem acento e ranqueada por relevância em Contratos, Diários Oficiais e Emendas simultaneamente.",
        bg=th["header_bg"],
        fg=th["header_sub_fg"],
        font=("Segoe UI", 9),
    ).pack(anchor="w", pady=(2, 0))

    # Barra de pesquisa
    bar = tk.Frame(win, bg=th["card_bg"], padx=14, pady=10, highlightbackground=th["card_border"], highlightthickness=1)
    bar.pack(fill="x", padx=12, pady=10)

    tk.Label(bar, text="Termo:", bg=th["card_bg"], fg=th["card_value"], font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
    query_var = tk.StringVar()
    entry = tk.Entry(
        bar,
        textvariable=query_var,
        bg=th["window_bg"],
        fg=th["card_value"],
        insertbackground=th["card_value"],
        font=("Segoe UI", 10),
        relief="solid",
        bd=1,
    )
    entry.pack(side="left", fill="x", expand=True, padx=(0, 10), ipady=4)

    scope_map = {
        "Todas as fontes": "all",
        "Contratos": "contracts",
        "Diários Oficiais": "gazettes",
        "Emendas": "emendas",
    }
    scope_var = tk.StringVar(value="Todas as fontes")
    cb_scope = ttk.Combobox(bar, textvariable=scope_var, values=list(scope_map.keys()), state="readonly", width=18)
    cb_scope.pack(side="left", padx=(0, 8))

    status_var = tk.StringVar(value="Digite um termo (ex.: pavimentacao, saude, ambulancia, dispensa) e pressione Enter.")

    # Tabela de resultados
    table_frame = tk.Frame(win, bg=th["window_bg"], padx=12)
    table_frame.pack(fill="both", expand=True)

    cols = ("origem", "titulo", "subtitulo", "trecho")
    tree = ttk.Treeview(table_frame, columns=cols, show="headings", height=18)
    tree.heading("origem", text="Fonte")
    tree.heading("titulo", text="Registro")
    tree.heading("subtitulo", text="Detalhes")
    tree.heading("trecho", text="Trecho Destacado (BM25)")
    tree.column("origem", width=110, anchor="center")
    tree.column("titulo", width=260)
    tree.column("subtitulo", width=220)
    tree.column("trecho", width=340)

    ysb = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=ysb.set)
    tree.pack(side="left", fill="both", expand=True)
    ysb.pack(side="right", fill="y")

    url_by_item = {}
    origin_labels = {
        "contracts": "Contrato",
        "gazettes": "Diário Oficial",
        "emendas": "Emenda",
    }

    def do_search(_event=None):
        term = query_var.get().strip()
        if not term:
            status_var.set("Informe ao menos uma palavra para pesquisar.")
            return
        scope_key = scope_map.get(scope_var.get(), "all")
        for iid in tree.get_children():
            tree.delete(iid)
        url_by_item.clear()

        import monitoramento_app as main_mod
        conn = main_mod.db_connection()
        try:
            intel.ensure_fts5_and_intel_schema(conn)
            hits = intel.search_fulltext(conn, term, scope=scope_key, limit=120)
        except Exception as exc:
            status_var.set(f"Erro na busca FTS5: {exc}")
            return
        finally:
            conn.close()

        for h in hits:
            iid = tree.insert(
                "",
                "end",
                values=(
                    origin_labels.get(h["origem"], h["origem"]),
                    h["titulo"],
                    h["subtitulo"],
                    h["trecho"],
                ),
            )
            url_by_item[iid] = h.get("url") or ""

        status_var.set(f"{len(hits)} resultado(s) encontrado(s) para '{term}'. Dê duplo clique em uma linha para abrir a fonte oficial.")

    def on_double_click(_event=None):
        sel = tree.selection()
        if not sel:
            return
        url = url_by_item.get(sel[0], "")
        if url:
            webbrowser.open(url)
        else:
            messagebox.showinfo("Fonte", "Este registro não possui URL externa cadastrada.", parent=win)

    btn_search = tk.Button(
        bar,
        text="Pesquisar",
        command=do_search,
        bg=th["btn_primary_bg"],
        fg=th["btn_primary_fg"],
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        padx=14,
        pady=5,
        cursor="hand2",
    )
    btn_search.pack(side="left")

    entry.bind("<Return>", do_search)
    tree.bind("<Double-1>", on_double_click)

    footer = tk.Frame(win, bg=th["footer_bg"], padx=12, pady=6)
    footer.pack(fill="x", pady=(8, 0))
    tk.Label(footer, textvariable=status_var, bg=th["footer_bg"], fg=th["footer_fg"], font=("Segoe UI", 9)).pack(side="left")

    entry.focus_set()


def open_osint_audit_modal(app_instance) -> None:
    """Abre painel de Inteligência OSINT Brasil (CNPJ/QSA, IPCA, FIPE e sinais de auditoria)."""
    th = app_instance.theme
    win = tk.Toplevel(app_instance.root)
    win.title("Auditoria OSINT Brasil (BrasilAPI / ReceitaWS / IPCA / FIPE)")
    win.geometry("1020x650")
    win.minsize(820, 500)
    win.configure(bg=th["window_bg"])

    header = tk.Frame(win, bg=th["header_bg"], padx=16, pady=12)
    header.pack(fill="x")
    tk.Label(
        header,
        text="AUDITORIA OSINT BRASIL — CRUZAMENTO DE FORNECEDORES & INDICADORES",
        bg=th["header_bg"],
        fg=th["header_fg"],
        font=("Bahnschrift SemiCondensed", 13, "bold"),
    ).pack(anchor="w")
    tk.Label(
        header,
        text="Cruza CNPJs do banco local com BrasilAPI/ReceitaWS (QSA, CNAE, CEP, abertura) e IPCA (BCB) com cache SQLite e citações ancoradas.",
        bg=th["header_bg"],
        fg=th["header_sub_fg"],
        font=("Segoe UI", 9),
    ).pack(anchor="w", pady=(2, 0))

    # Painel de ações
    controls = tk.Frame(win, bg=th["card_bg"], padx=12, pady=10, highlightbackground=th["card_border"], highlightthickness=1)
    controls.pack(fill="x", padx=12, pady=10)

    tk.Label(controls, text="Consultar CNPJ:", bg=th["card_bg"], fg=th["card_value"], font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
    cnpj_var = tk.StringVar()
    ent_cnpj = tk.Entry(
        controls,
        textvariable=cnpj_var,
        width=22,
        bg=th["window_bg"],
        fg=th["card_value"],
        insertbackground=th["card_value"],
        font=("Segoe UI", 10),
        relief="solid",
        bd=1,
    )
    ent_cnpj.pack(side="left", padx=(0, 6), ipady=3)

    status_var = tk.StringVar(value="Pronto. Consulte um CNPJ específico ou execute a auditoria cruzada dos fornecedores locais.")
    ipca_var = tk.StringVar(value="IPCA 12m: —")

    generated_alerts: list[dict] = []

    # Área de log / ficha cadastral
    mid = tk.PanedWindow(win, orient="vertical", bg=th["window_bg"], sashwidth=6)
    mid.pack(fill="both", expand=True, padx=12, pady=(0, 8))

    txt_info = tk.Text(
        mid,
        height=10,
        bg=th["card_bg"],
        fg=th["card_value"],
        insertbackground=th["card_value"],
        font=("Consolas", 9),
        relief="solid",
        bd=1,
        wrap="word",
    )
    mid.add(txt_info, minsize=140)

    tree_frame = tk.Frame(mid, bg=th["window_bg"])
    cols = ("nivel", "tipo", "entidade", "motivo", "evidencia")
    tree = ttk.Treeview(tree_frame, columns=cols, show="headings", height=12)
    tree.heading("nivel", text="Nível")
    tree.heading("tipo", text="Sinal de Auditoria")
    tree.heading("entidade", text="Entidade / Sócio / CEP")
    tree.heading("motivo", text="Motivo Objetivo")
    tree.heading("evidencia", text="Evidência & Fonte")
    tree.column("nivel", width=75, anchor="center")
    tree.column("tipo", width=210)
    tree.column("entidade", width=210)
    tree.column("motivo", width=250)
    tree.column("evidencia", width=240)

    ysb = ttk.Scrollbar(tree_frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=ysb.set)
    tree.pack(side="left", fill="both", expand=True)
    ysb.pack(side="right", fill="y")
    mid.add(tree_frame, minsize=180)

    def log_text(msg: str, clear: bool = False):
        def _ui():
            if clear:
                txt_info.delete("1.0", "end")
            txt_info.insert("end", msg + "\n")
            txt_info.see("end")
        win.after(0, _ui)

    def run_single_cnpj():
        raw = cnpj_var.get().strip()
        clean = intel.sanitize_cnpj(raw)
        if not clean:
            messagebox.showwarning("CNPJ inválido", "Digite um CNPJ válido com 14 dígitos.", parent=win)
            return
        status_var.set(f"Consultando CNPJ {clean} (BrasilAPI / ReceitaWS)...")

        def _worker():
            import monitoramento_app as main_mod
            conn = main_mod.db_connection()
            try:
                intel.ensure_fts5_and_intel_schema(conn)
                cli = intel.BrazilPublicIntelClient(conn=conn)
                prof = cli.fetch_cnpj_profile(clean)
            finally:
                conn.close()

            if not prof:
                win.after(0, lambda: status_var.set(f"Não foi possível obter dados para o CNPJ {clean}."))
                return

            qsa_lines = "\n".join(
                f"   • {s.get('nome')} ({s.get('qualificacao') or 'Sócio'}) {s.get('cpf_cnpj_mascarado') or ''}"
                for s in (prof.get("qsa") or [])
            ) or "   • (Sem QSA retornado pela fonte)"

            report = (
                f"=== FICHA CADASTRAL OSINT ({prof.get('provider')}) ===\n"
                f"CNPJ: {prof['cnpj']} | Situação: {prof['situacao_cadastral']}\n"
                f"Razão Social: {prof['razao_social']} | Fantasia: {prof['nome_fantasia'] or 'N/D'}\n"
                f"Abertura: {prof['data_inicio_atividade']} | Porte: {prof['porte']} | Capital Social: R$ {prof['capital_social']:,.2f}\n"
                f"CNAE Principal: {prof['cnae_principal_codigo']} — {prof['cnae_principal_descricao']}\n"
                f"Endereço: {prof['logradouro']} | {prof['municipio']}/{prof['uf']} | CEP: {prof['cep']}\n"
                f"Quadro de Sócios (QSA):\n{qsa_lines}\n"
                f"Fonte verificável: {prof.get('source_url')}\n"
            )
            log_text(report, clear=True)
            win.after(0, lambda: status_var.set(f"Ficha de {prof['razao_social']} carregada e salva em cache SQLite."))

        threading.Thread(target=_worker, daemon=True).start()

    def run_batch_audit():
        status_var.set("Executando auditoria OSINT em lote (IPCA + Top 15 fornecedores com CNPJ)...")
        btn_audit.configure(state="disabled")
        for iid in tree.get_children():
            tree.delete(iid)
        generated_alerts.clear()

        def _worker():
            import monitoramento_app as main_mod
            conn = main_mod.db_connection()
            try:
                intel.ensure_fts5_and_intel_schema(conn)
                cli = intel.BrazilPublicIntelClient(conn=conn)

                # 1) IPCA 12 meses
                try:
                    ipca_series = cli.fetch_ipca_series(12)
                    acc = intel.compute_accumulated_ipca(ipca_series)
                    win.after(0, lambda a=acc: ipca_var.set(f"IPCA 12m: {a:.2f}%"))
                except Exception as exc:
                    win.after(0, lambda e=exc: ipca_var.set(f"IPCA: indisponível ({e})"))

                # 2) Seleciona Top 15 CNPJs distintos por volume contratado no banco local
                contracts = main_mod.load_contracts_from_db()
                totals_by_cnpj: dict[str, float] = {}
                for c in contracts:
                    cnpj_c = intel.sanitize_cnpj(c.get("cnpj", ""))
                    if cnpj_c:
                        totals_by_cnpj[cnpj_c] = totals_by_cnpj.get(cnpj_c, 0.0) + float(c.get("amount") or 0.0)

                top_cnpjs = sorted(totals_by_cnpj.keys(), key=lambda k: totals_by_cnpj[k], reverse=True)[:15]
                log_text(f"Auditando {len(top_cnpjs)} fornecedores de maior volume contratado (com cache SQLite)...", clear=True)

                profiles = []
                for idx, cnpj_c in enumerate(top_cnpjs, start=1):
                    win.after(0, lambda i=idx, n=len(top_cnpjs), c=cnpj_c: status_var.set(f"[{i}/{n}] Consultando CNPJ {c}..."))
                    prof = cli.fetch_cnpj_profile(cnpj_c)
                    if prof:
                        profiles.append(prof)
                        log_text(
                            f"[{idx}/{len(top_cnpjs)}] {prof['razao_social']} ({cnpj_c}) — "
                            f"{prof['situacao_cadastral']} | Abertura: {prof['data_inicio_atividade']} | Sócios: {len(prof.get('qsa') or [])}"
                        )

                alerts = intel.analyze_supplier_risks(profiles, contracts)
                generated_alerts.extend(alerts)

                def _render():
                    for a in alerts:
                        tree.insert(
                            "",
                            "end",
                            values=(a["level"], a["alert_type"], a["entity"], a["reason"], a["evidence"]),
                        )
                    status_var.set(
                        f"Auditoria concluída: {len(profiles)} fornecedores enriquecidos, {len(alerts)} sinal(is) objetivo(s) detectado(s)."
                    )
                    btn_audit.configure(state="normal")
                    if alerts:
                        btn_save_alerts.configure(state="normal")

                win.after(0, _render)
            except Exception as exc:
                win.after(0, lambda e=exc: (status_var.set(f"Erro na auditoria OSINT: {e}"), btn_audit.configure(state="normal")))
            finally:
                conn.close()

        threading.Thread(target=_worker, daemon=True).start()

    def save_generated_alerts():
        if not generated_alerts:
            return
        import monitoramento_app as main_mod
        conn = main_mod.db_connection()
        now = main_mod.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            for item in generated_alerts:
                key = "|".join([
                    "OSINT",
                    main_mod.clean_text(item.get("alert_type", "")),
                    main_mod.clean_text(item.get("entity", "")),
                    main_mod.clean_text(item.get("rule", "")),
                ])
                conn.execute(
                    """
                    INSERT OR REPLACE INTO alerts (
                        record_key, level, alert_type, entity,
                        rule, reason, evidence, limitations, url, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        key,
                        item.get("level", "MEDIO"),
                        item.get("alert_type", ""),
                        item.get("entity", ""),
                        item.get("rule", ""),
                        item.get("reason", ""),
                        item.get("evidence", ""),
                        item.get("limitations", ""),
                        item.get("url", ""),
                        now,
                    ),
                )
            conn.commit()
        finally:
            conn.close()
        if hasattr(app_instance, "refresh_from_db"):
            try:
                app_instance.refresh_from_db()
            except Exception:
                pass
        messagebox.showinfo(
            "Alertas Salvos",
            f"{len(generated_alerts)} sinal(is) OSINT salvos permanentemente na aba Alertas com citação de fonte.",
            parent=win,
        )

    tk.Button(
        controls,
        text="Consultar CNPJ",
        command=run_single_cnpj,
        bg=th["btn_primary_bg"],
        fg=th["btn_primary_fg"],
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        padx=10,
        pady=4,
        cursor="hand2",
    ).pack(side="left", padx=4)

    btn_audit = tk.Button(
        controls,
        text="Auditar Top 15 Fornecedores (QSA + CEP + IPCA)",
        command=run_batch_audit,
        bg=th["btn_primary_bg"],
        fg=th["btn_primary_fg"],
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        padx=12,
        pady=4,
        cursor="hand2",
    )
    btn_audit.pack(side="left", padx=8)

    btn_save_alerts = tk.Button(
        controls,
        text="Salvar Sinais na Aba Alertas",
        command=save_generated_alerts,
        state="disabled",
        bg=th["card_bg"],
        fg=th["card_value"],
        font=("Segoe UI", 9, "bold"),
        relief="solid",
        bd=1,
        padx=10,
        pady=4,
        cursor="hand2",
    )
    btn_save_alerts.pack(side="right", padx=4)

    tk.Label(
        controls,
        textvariable=ipca_var,
        bg=th["badge_bg"],
        fg=th["badge_fg"],
        font=("Segoe UI", 9, "bold"),
        padx=8,
        pady=3,
    ).pack(side="right", padx=6)

    ent_cnpj.bind("<Return>", lambda _e: run_single_cnpj())

    footer = tk.Frame(win, bg=th["footer_bg"], padx=12, pady=6)
    footer.pack(fill="x")
    tk.Label(footer, textvariable=status_var, bg=th["footer_bg"], fg=th["footer_fg"], font=("Segoe UI", 9)).pack(side="left")
