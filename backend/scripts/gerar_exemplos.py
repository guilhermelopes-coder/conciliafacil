"""Gera planilhas de exemplo realistas (extrato bancário + financeiro interno) cobrindo os 10 tipos de
divergência do ConciliaFácil, além do gabarito usado pelos testes automatizados.

Uso:  python scripts/gerar_exemplos.py  [pasta_destino]
"""
import json
import sys
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

D = lambda dia: date(2026, 11, dia)  # noqa: E731

SALDO_INICIAL = 25_000.00

# (data, histórico, documento, valor com sinal, incluir_no_arquivo)
BANCO = [
    (D(3), "PIX RECEBIDO MARIA SOUZA", "", 180.00, True),
    (D(3), "PIX RECEBIDO CARLOS LIMA", "", 180.00, True),
    (D(4), "PIX RECEBIDO ANA PAULA REIS", "", 240.00, True),
    (D(5), "PAGTO BOLETO ALUGUEL", "ALG1126", -6500.00, True),
    (D(5), "FOLHA PAGAMENTO", "", -18400.00, True),
    (D(6), "DEP DINHEIRO", "", 1320.00, True),
    (D(7), "PAG BOLETO AGUA CEDAE", "445566", -612.30, True),
    (D(10), "PAG BOLETO ENERGIA LIGHT", "778899", -1287.45, True),        # E01 valor diferente
    (D(12), "TARIFA DOC/TED", "", -45.00, False),                         # E10 linha ausente no arquivo
    (D(12), "TED RECEBIDA ASSOC MORADORES", "", 2200.00, True),
    (D(14), "PIX RECEBIDO JOAO P SILVA", "", 350.00, True),               # E02 inexistente no financeiro
    (D(17), "PIX ENVIADO PERSONAL TRAINER RAFAEL", "", -1800.00, True),
    (D(18), "TED RECEBIDA PREFEITURA MUNICIPAL", "90122", 8000.00, True),  # E05 data divergente
    (D(20), "PIX ENVIADO DISTRIB BRILHO", "778120", -1150.00, True),     # E06 histórico diferente
    (D(22), "PIX RECEBIDO CLUBE PARCEIRO", "3301", 1500.00, True),        # E07 pagamento parcial
    (D(24), "PIX RECEBIDO LUCIA MENDES", "", 180.00, True),
    (D(27), "PAGTO LOTE FORNECEDORES", "", -4750.00, True),               # E08 pagamento agrupado
    (D(30), "TARIFA PACOTE SERVICOS", "", -89.90, True),                  # E09 tarifa
    (D(30), "IOF", "", -3.27, True),                                      # E09 tarifa
    (D(30), "RENDIMENTO APLICACAO AUTOMATICA", "", 12.40, True),
]

# (data, descrição, documento, valor com sinal)
FINANCEIRO = [
    (D(3), "Mensalidade Maria Souza - nov/26", "", 180.00),
    (D(3), "Mensalidade Carlos Lima - nov/26", "", 180.00),
    (D(4), "Mensalidade Ana Paula Reis - plano trimestral", "", 240.00),
    (D(5), "Aluguel da sede - novembro", "ALG1126", -6500.00),
    (D(5), "Aluguel da sede - novembro", "ALG1126", -6500.00),             # E04 duplicado
    (D(5), "Folha de pagamento - outubro", "", -18400.00),
    (D(6), "Depósito do caixa da recepção", "", 1320.00),
    (D(7), "Conta de água", "445566", -612.30),
    (D(10), "Conta de energia elétrica", "778899", -1248.90),             # E01
    (D(12), "Aluguel de quadra - Associação de Moradores", "", 2200.00),
    (D(16), "Convênio Prefeitura - repasse novembro", "90122", 8000.00),  # E05
    (D(17), "Pagamento personal Rafael Costa", "", -1800.00),
    (D(20), "Material de limpeza", "NF4410", -1150.00),                   # E06
    (D(22), "Locação de quadra - Clube Parceiro", "3301", 3000.00),       # E07
    (D(24), "Mensalidade Lucia Mendes - nov/26", "", 180.00),
    (D(25), "Manutenção de esteiras - FitTech", "5521", -2400.00),        # E03 inexistente no banco
    (D(27), "Suplementos - NutriMais", "NF901", -2000.00),                # E08
    (D(27), "Uniformes - Malharia Sul", "NF902", -1250.00),               # E08
    (D(27), "Toalhas - Têxtil Lar", "NF903", -1500.00),                   # E08
    (D(30), "Rendimento de aplicação", "", 12.40),
]

GABARITO = {
    "descricao": "Divergências esperadas para os arquivos de exemplo de novembro/2026",
    "correspondencias_exatas": 11,
    "divergencias": [
        {"tipo": "E01", "banco_linhas": [10], "financeiro_linhas": [10]},
        {"tipo": "E02", "banco_linhas": [12], "financeiro_linhas": []},
        {"tipo": "E03", "banco_linhas": [], "financeiro_linhas": [17]},
        {"tipo": "E04", "banco_linhas": [], "financeiro_linhas": [5, 6]},
        {"tipo": "E05", "banco_linhas": [14], "financeiro_linhas": [12]},
        {"tipo": "E06", "banco_linhas": [15], "financeiro_linhas": [14]},
        {"tipo": "E07", "banco_linhas": [16], "financeiro_linhas": [15]},
        {"tipo": "E08", "banco_linhas": [18], "financeiro_linhas": [18, 19, 20]},
        {"tipo": "E09", "banco_linhas": [19], "financeiro_linhas": []},
        {"tipo": "E09", "banco_linhas": [20], "financeiro_linhas": []},
        {"tipo": "E10", "banco_linhas": [11], "financeiro_linhas": []},
        {"tipo": "E10", "banco_linhas": [], "financeiro_linhas": []},
    ],
}


def br(v: float) -> str:
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def gerar(destino: Path) -> dict:
    destino.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------- extrato bancário (CSV, padrão BR)
    linhas = ["Data;Histórico;Documento;Crédito (R$);Débito (R$);Saldo (R$)",
              f"31/10/2026;SALDO ANTERIOR;;;;{br(SALDO_INICIAL)}"]
    saldo = SALDO_INICIAL
    for d, hist, doc, valor, incluir in BANCO:
        saldo = round(saldo + valor, 2)
        if not incluir:
            continue
        cred = br(valor) if valor > 0 else ""
        deb = br(-valor) if valor < 0 else ""
        linhas.append(f"{d:%d/%m/%Y};{hist};{doc};{cred};{deb};{br(saldo)}")
    linhas.append(f"30/11/2026;SALDO DO DIA;;;;{br(saldo)}")
    (destino / "extrato_banco_2026-11.csv").write_text("\n".join(linhas) + "\n", encoding="cp1252")

    # ---------------------------------------------------------------- financeiro interno (XLSX)
    wb = Workbook()
    ws = wb.active
    ws.title = "Movimentação"
    cab = ["Data", "Descrição", "Nº Documento", "Receitas", "Despesas", "Conta"]
    ws.append(cab)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1E3A8A")
    for d, desc, doc, valor in FINANCEIRO:
        ws.append([d, desc, doc or None, valor if valor > 0 else None, -valor if valor < 0 else None,
                   "BB 1234-5 / 56789-0"])
    for row in ws.iter_rows(min_row=2):
        row[0].number_format = "DD/MM/YYYY"
        row[3].number_format = row[4].number_format = "#,##0.00"
    for col, larg in zip("ABCDEF", (12, 46, 14, 12, 12, 22)):
        ws.column_dimensions[col].width = larg
    wb.save(destino / "financeiro_2026-11.xlsx")

    (destino / "gabarito_2026-11.json").write_text(json.dumps(GABARITO, ensure_ascii=False, indent=2),
                                                   encoding="utf-8")
    return GABARITO


if __name__ == "__main__":
    pasta = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "exemplos"
    gerar(pasta)
    print(f"Arquivos de exemplo gerados em {pasta}")
