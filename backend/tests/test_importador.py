from datetime import date

import pandas as pd
import pytest

from app.services.importador import (ErroImportacao, OpcoesLeitura, aplicar_mapeamento, converter_data,
                                     converter_numero, hashes_lancamentos, ler_planilha, sugerir_mapeamento)


@pytest.mark.parametrize("entrada,esperado", [
    ("1.234,56", 1234.56), ("1234.56", 1234.56), ("-10,00", -10.0), ("(123,45)", -123.45),
    ("R$ 2.000,00", 2000.0), ("150,00 D", -150.0), ("150,00 C", 150.0), ("1.000", 1000.0), (12.5, 12.5),
    ("", None), ("-", None),
])
def test_converter_numero(entrada, esperado):
    assert converter_numero(entrada) == esperado


def test_converter_numero_invalido():
    with pytest.raises(ValueError):
        converter_numero("abc")


@pytest.mark.parametrize("entrada,esperado", [
    ("05/11/2026", date(2026, 11, 5)), ("2026-11-05", date(2026, 11, 5)), ("05/11/26", date(2026, 11, 5)),
    (46331, date(2026, 11, 5)), (pd.Timestamp("2026-11-05"), date(2026, 11, 5)),
])
def test_converter_data(entrada, esperado):
    assert converter_data(entrada) == esperado


def test_csv_com_valor_unico_e_tipo():
    csv = "Data,Descricao,Valor,D/C\n01/02/2026,Venda,100.50,C\n02/02/2026,Compra,40.00,D\n,,,\n03/02/2026,Erro,xx,C\n"
    df = ler_planilha(csv.encode(), "a.csv")
    mp = sugerir_mapeamento(list(df.columns))
    assert mp["valor"] == "Valor" and mp["tipo"] == "D/C"
    res = aplicar_mapeamento(df, mp, OpcoesLeitura())
    assert list(res.lancamentos.valor) == [100.5, -40.0]
    assert res.erros[0]["linha"] == 5  # linha real no arquivo (cabeçalho = linha 1)


def test_mapeamento_sem_data_falha():
    df = ler_planilha(b"A;B\n1;2\n", "a.csv")
    with pytest.raises(ErroImportacao):
        aplicar_mapeamento(df, {"valor": "B"})


def test_formato_nao_suportado():
    with pytest.raises(ErroImportacao):
        ler_planilha(b"x", "a.pdf")


def test_hash_diferencia_ocorrencias_repetidas():
    df = pd.DataFrame([{"data": date(2026, 1, 1), "valor": 10.0, "documento": None, "descricao": "X"}] * 2)
    h = hashes_lancamentos(df, 1)
    assert h[0] != h[1] and h == hashes_lancamentos(df, 1)


def test_celulas_vazias_nao_viram_texto_nan():
    csv = "Data;Historico;Documento;Valor\n01/02/2026;Tarifa;;-5,00\n"
    df = ler_planilha(csv.encode(), "a.csv")
    res = aplicar_mapeamento(df, sugerir_mapeamento(list(df.columns)))
    assert res.lancamentos.documento.iloc[0] is None
    assert "nan" not in str(res.lancamentos.dados_originais.iloc[0]).lower()
