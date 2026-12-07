"""Geração de relatórios da conciliação em Excel (openpyxl) e PDF (ReportLab)."""
from __future__ import annotations

import io
from datetime import datetime

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..models import Conciliacao
from .conciliacao import contadores_atuais
from .formatacao import data_br, moeda

AZUL = "1E3A8A"


def montar_dados(conc: Conciliacao, situacoes: set[str] | None = None) -> dict[str, pd.DataFrame]:
    r = conc.resumo
    cont = contadores_atuais(conc)
    resumo = pd.DataFrame([
        ("Conta", conc.conta.rotulo),
        ("Período", f"{data_br(conc.periodo_inicio)} a {data_br(conc.periodo_fim)}"),
        ("Lançamentos bancários", r.get("total_bancarios")),
        ("Lançamentos financeiros", r.get("total_financeiros")),
        ("Lançamentos conciliados", cont["conciliados"]),
        ("Lançamentos pendentes", cont["pendentes"]),
        ("Correspondências aguardando aprovação", cont["aguardando_aprovacao"]),
        ("Divergências (abertas / total)", f"{cont['divergencias_abertas']} / {cont['divergencias_total']}"),
        ("Percentual conciliado", f"{cont['percentual_conciliado']}%"),
        ("Saldo final banco", moeda(r.get("saldo_final_banco"))),
        ("Saldo final financeiro", moeda(r.get("saldo_final_financeiro"))),
        ("Diferença de saldo", moeda(r.get("diferenca_saldo"))),
        ("Tolerância de datas (dias)", conc.parametros.get("tolerancia_dias")),
        ("Tolerância de valor", moeda(conc.parametros.get("tolerancia_valor"))),
    ], columns=["Indicador", "Valor"])

    conc_rows, ids_b, ids_f = [], set(), set()
    for c in conc.correspondencias:
        if c.situacao not in ("conciliada", "aprovada"):
            continue
        ids_b |= {l.id for l in c.bancarios}
        ids_f |= {l.id for l in c.financeiros}
        conc_rows.append({
            "Nível": "Exata" if c.nivel == "exata" else "Provável (aprovada)",
            "Data banco": ", ".join(data_br(l.data) for l in c.bancarios),
            "Histórico banco": " | ".join(l.descricao for l in c.bancarios),
            "Valor banco": float(sum(l.valor for l in c.bancarios)),
            "Data financeiro": ", ".join(data_br(l.data) for l in c.financeiros),
            "Histórico financeiro": " | ".join(l.descricao for l in c.financeiros),
            "Valor financeiro": float(sum(l.valor for l in c.financeiros)),
            "Critérios": "; ".join(c.criterios),
        })
    pend_rows = []
    vistos_b, vistos_f = set(), set()
    for c in conc.correspondencias:
        for l in c.bancarios:
            vistos_b.add(l.id)
        for l in c.financeiros:
            vistos_f.add(l.id)
    for d in conc.divergencias:
        for i in d.lancamentos_bancarios:
            vistos_b.add(i)
        for i in d.lancamentos_financeiros:
            vistos_f.add(i)
    for c in conc.correspondencias:
        if c.situacao in ("conciliada", "aprovada"):
            continue
        for l in c.bancarios:
            pend_rows.append({"Origem": "Banco", "Data": data_br(l.data), "Histórico": l.descricao,
                              "Documento": l.documento or "", "Valor": float(l.valor),
                              "Situação": "Aguardando aprovação" if c.situacao == "pendente" else "Rejeitada"})
        for l in c.financeiros:
            pend_rows.append({"Origem": "Financeiro", "Data": data_br(l.data), "Histórico": l.descricao,
                              "Documento": l.documento or "", "Valor": float(l.valor),
                              "Situação": "Aguardando aprovação" if c.situacao == "pendente" else "Rejeitada"})

    divs = [d for d in conc.divergencias if not situacoes or d.situacao in situacoes]

    def linhas_div(lista):
        return [{"Código": d.codigo, "Tipo": f"{d.tipo} – {d.tipo_nome}", "Gravidade": d.gravidade.capitalize(),
                 "Situação": d.situacao.capitalize(), "Data": data_br(d.data), "Histórico": d.historico,
                 "Valor banco": None if d.valor_bancario is None else float(d.valor_bancario),
                 "Valor financeiro": None if d.valor_financeiro is None else float(d.valor_financeiro),
                 "Diferença": None if d.diferenca is None else float(d.diferenca), "Origem": d.origem,
                 "Onde": d.onde, "Explicação": d.explicacao, "Procedimento": d.procedimento,
                 "Justificativa": d.justificativa or ""} for d in lista]

    for d in divs:  # lançamentos sem correspondência entram como pendentes
        if d.correspondencia_id is None and d.tipo != "E10":
            pend_rows.append({"Origem": "Banco" if d.lancamentos_bancarios else "Financeiro",
                              "Data": data_br(d.data), "Histórico": d.historico, "Documento": "",
                              "Valor": float(d.valor_bancario if d.valor_bancario is not None else d.valor_financeiro),
                              "Situação": f"{d.tipo_nome} ({d.situacao})"})

    return {
        "Resumo": resumo,
        "Conciliados": pd.DataFrame(conc_rows),
        "Pendentes": pd.DataFrame(pend_rows),
        "Divergências": pd.DataFrame(linhas_div(divs)),
        "Diferenças de valores": pd.DataFrame(linhas_div([d for d in divs if d.tipo in ("E01", "E07", "E08")])),
        "Tarifas não identificadas": pd.DataFrame(linhas_div([d for d in divs if d.tipo == "E09"])),
        "Duplicidades": pd.DataFrame(linhas_div([d for d in divs if d.tipo == "E04"])),
    }


def gerar_excel(dados: dict[str, pd.DataFrame], titulo: str) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for aba, df in dados.items():
            if df.empty:
                df = pd.DataFrame({"Informação": ["Nenhum registro"]})
            df.to_excel(w, sheet_name=aba[:31], index=False, startrow=2)
            ws = w.sheets[aba[:31]]
            ws["A1"] = f"{titulo} — {aba}"
            ws["A1"].font = Font(bold=True, size=13, color=AZUL)
            for cel in ws[3]:
                cel.font = Font(bold=True, color="FFFFFF")
                cel.fill = PatternFill("solid", fgColor=AZUL)
                cel.alignment = Alignment(vertical="center", wrap_text=True)
            for i, col in enumerate(df.columns, start=1):
                largura = min(60, max(12, len(str(col)) + 2, *(len(str(v)) for v in df[col].head(200))))
                ws.column_dimensions[get_column_letter(i)].width = largura
                if any(p in str(col) for p in ("Valor", "Diferença")):
                    for row in ws.iter_rows(min_row=4, min_col=i, max_col=i):
                        row[0].number_format = '"R$" #,##0.00;[Red]-"R$" #,##0.00'
            ws.freeze_panes = "A4"
    return buf.getvalue()


def gerar_pdf(dados: dict[str, pd.DataFrame], titulo: str, resumo_ia: str | None = None) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=1.2 * cm, rightMargin=1.2 * cm,
                            topMargin=1.2 * cm, bottomMargin=1.2 * cm, title=titulo)
    est = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=est["Title"], textColor=colors.HexColor("#" + AZUL), fontSize=18)
    h2 = ParagraphStyle("h2", parent=est["Heading2"], textColor=colors.HexColor("#" + AZUL))
    cel = ParagraphStyle("cel", parent=est["BodyText"], fontSize=7, leading=8.5)
    elementos = [Paragraph("ConciliaFácil – Inteligência em Conciliação Bancária", h1),
                 Paragraph(f"{titulo} • gerado em {datetime.now():%d/%m/%Y %H:%M}", est["Normal"]),
                 Spacer(1, 0.4 * cm)]
    colunas_pdf = {
        "Conciliados": ["Nível", "Data banco", "Histórico banco", "Valor banco", "Histórico financeiro",
                        "Valor financeiro"],
        "Pendentes": ["Origem", "Data", "Histórico", "Documento", "Valor", "Situação"],
    }
    for aba, df in dados.items():
        elementos.append(Paragraph(aba, h2))
        if df.empty:
            elementos.append(Paragraph("Nenhum registro.", est["Normal"]))
            continue
        if aba not in ("Resumo",) and aba not in colunas_pdf:
            df = df[["Código", "Tipo", "Gravidade", "Situação", "Data", "Histórico", "Valor banco",
                     "Valor financeiro", "Diferença", "Explicação"]]
        elif aba in colunas_pdf:
            df = df[colunas_pdf[aba]]
        cab = [Paragraph(f"<b>{c}</b>", cel) for c in df.columns]
        linhas = [cab]
        for _, r in df.iterrows():
            linha = []
            for c in df.columns:
                v = r[c]
                if isinstance(v, float) and ("Valor" in c or "Diferença" in c):
                    v = "" if pd.isna(v) else moeda(v)
                elif v is None or (isinstance(v, float) and pd.isna(v)):
                    v = ""
                linha.append(Paragraph(str(v).replace("&", "&amp;").replace("<", "&lt;"), cel))
            linhas.append(linha)
        largura_total = landscape(A4)[0] - 2.4 * cm
        n = len(df.columns)
        pesos = [3 if c in ("Explicação", "Histórico", "Histórico banco", "Histórico financeiro", "Valor") and
                 aba != "Resumo" else 1 for c in df.columns]
        if aba == "Resumo":
            pesos = [1, 2]
        larguras = [largura_total * p / sum(pesos) for p in pesos][:n]
        t = Table(linhas, colWidths=larguras, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#" + AZUL)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        for i in range(n):  # texto branco no cabeçalho
            linhas[0][i].style = ParagraphStyle("cab", parent=cel, textColor=colors.white)
        elementos += [t, Spacer(1, 0.3 * cm)]
        if aba == "Resumo" and resumo_ia:
            elementos.append(Paragraph("Resumo da análise", h2))
            for par in resumo_ia.replace("**", "").split("\n"):
                if par.strip():
                    elementos.append(Paragraph(par.replace("&", "&amp;").replace("<", "&lt;"), est["BodyText"]))
            elementos.append(PageBreak())
    doc.build(elementos)
    return buf.getvalue()
