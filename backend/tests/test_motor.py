"""Testes do motor de conciliação — prioridade principal do sistema."""
import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from app.services.importador import aplicar_mapeamento, ler_planilha, sugerir_mapeamento
from app.services.motor import MotorConciliacao, Parametros

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def exemplos(tmp_path_factory):
    import importlib.util

    spec = importlib.util.spec_from_file_location("gerar", RAIZ / "scripts" / "gerar_exemplos.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    pasta = tmp_path_factory.mktemp("exemplos")
    gabarito = mod.gerar(pasta)
    return pasta, gabarito


def _carregar(pasta: Path):
    dados = {}
    for lado, nome in (("banco", "extrato_banco_2026-11.csv"), ("fin", "financeiro_2026-11.xlsx")):
        conteudo = (pasta / nome).read_bytes()
        df = ler_planilha(conteudo, nome)
        res = aplicar_mapeamento(df, sugerir_mapeamento(list(df.columns)))
        assert res.erros == []
        lanc = res.lancamentos.copy()
        lanc["id"] = range(1 if lado == "banco" else 1001, (1 if lado == "banco" else 1001) + len(lanc))
        dados[lado] = lanc
    return dados["banco"], dados["fin"]


def test_exemplos_detecta_todas_as_divergencias_do_gabarito(exemplos):
    pasta, gabarito = exemplos
    banco, fin = _carregar(pasta)
    r = MotorConciliacao().conciliar(banco, fin)
    lb = dict(zip(banco.id, banco.linha))
    lf = dict(zip(fin.id, fin.linha))
    obtido = sorted((d.tipo, sorted(lb[i] for i in d.lancamentos_bancarios),
                     sorted(lf[i] for i in d.lancamentos_financeiros)) for d in r.divergencias)
    esperado = sorted((d["tipo"], sorted(d["banco_linhas"]), sorted(d["financeiro_linhas"]))
                      for d in gabarito["divergencias"])
    assert obtido == esperado
    assert r.resumo["correspondencias_exatas"] == gabarito["correspondencias_exatas"]
    # todos os 10 tipos aparecem nos exemplos
    assert {d.tipo for d in r.divergencias} == {f"E{n:02d}" for n in range(1, 11)}


def test_cada_divergencia_tem_explicacao_completa(exemplos):
    banco, fin = _carregar(exemplos[0])
    r = MotorConciliacao().conciliar(banco, fin)
    for d in r.divergencias:
        assert d.explicacao and d.procedimento and d.origem and d.onde and d.tipo_nome
        assert d.gravidade in {"alta", "media", "baixa"}


def test_saldo_e_explicado_pelas_divergencias(exemplos):
    banco, fin = _carregar(exemplos[0])
    r = MotorConciliacao().conciliar(banco, fin)
    assert r.resumo["saldo_inicial_banco"] == 25000.0
    assert r.resumo["saldo_final_banco"] == pytest.approx(4524.48)
    saldo = [d for d in r.divergencias if d.tipo == "E10" and not d.lancamentos_bancarios][0]
    assert "-R$ 45,00 não são explicados" in saldo.onde


def test_provaveis_nunca_sao_conciliadas_automaticamente(exemplos):
    banco, fin = _carregar(exemplos[0])
    r = MotorConciliacao().conciliar(banco, fin)
    for c in r.correspondencias:
        assert (c.situacao == "conciliada") == (c.nivel == "exata")


# --------------------------------------------------------------------------- casos unitários
def _df(linhas, inicio=1):
    return pd.DataFrame([{"id": inicio + i, "data": d, "descricao": h, "documento": doc, "valor": v,
                          "linha": i + 2} for i, (d, h, doc, v) in enumerate(linhas)])


def test_valor_identico_e_mesma_data_e_exata():
    b = _df([(date(2026, 1, 5), "PIX RECEBIDO JOSE ALVES", None, 100.0)])
    f = _df([(date(2026, 1, 5), "Mensalidade José Alves", None, 100.0)], 100)
    r = MotorConciliacao().conciliar(b, f)
    assert [c.nivel for c in r.correspondencias] == ["exata"]
    assert r.divergencias == []


def test_natureza_invertida_gera_e01():
    b = _df([(date(2026, 1, 5), "TED RECEBIDA CLIENTE X", "555", 900.0)])
    f = _df([(date(2026, 1, 5), "Cliente X", "555", -900.0)], 100)
    r = MotorConciliacao().conciliar(b, f)
    assert [d.tipo for d in r.divergencias if d.tipo != "E10"] == ["E01"]
    assert "NATUREZA está invertida" in r.divergencias[0].explicacao


def test_pagamento_em_parcelas_gera_e07():
    b = _df([(date(2026, 2, 3), "PIX RECEBIDO ESCOLA ABC", "NF77", 600.0),
             (date(2026, 2, 17), "PIX RECEBIDO ESCOLA ABC", "NF77", 400.0)])
    f = _df([(date(2026, 2, 3), "Escola ABC - locação", "NF77", 1000.0)], 100)
    r = MotorConciliacao().conciliar(b, f)
    tipos = [d.tipo for d in r.divergencias if d.tipo != "E10"]
    assert tipos == ["E07"]
    assert sorted(r.divergencias[0].lancamentos_bancarios) == [1, 2]


def test_tolerancia_de_valor_configuravel():
    b = _df([(date(2026, 3, 1), "BOLETO FORNECEDOR Y", "123", -100.02)])
    f = _df([(date(2026, 3, 1), "Fornecedor Y", "123", -100.00)], 100)
    sem = MotorConciliacao(Parametros(tolerancia_valor=0)).conciliar(b, f)
    com = MotorConciliacao(Parametros(tolerancia_valor=0.05)).conciliar(b, f)
    assert [d.gravidade for d in sem.divergencias if d.tipo == "E01"] == ["alta"]
    assert [d.gravidade for d in com.divergencias if d.tipo == "E01"] == ["baixa"]


def test_tolerancia_de_datas_configuravel():
    b = _df([(date(2026, 3, 10), "TED RECEBIDA CONVENIO", "9", 500.0)])
    f = _df([(date(2026, 3, 5), "Convênio", "9", 500.0)], 100)
    curta = MotorConciliacao(Parametros(tolerancia_dias=3)).conciliar(b, f)
    longa = MotorConciliacao(Parametros(tolerancia_dias=7)).conciliar(b, f)
    assert "E05" not in [d.tipo for d in curta.divergencias]
    assert "E05" in [d.tipo for d in longa.divergencias]


def test_duplicidade_no_banco():
    b = _df([(date(2026, 4, 2), "PAG BOLETO INTERNET", "88", -199.9),
             (date(2026, 4, 2), "PAG BOLETO INTERNET", "88", -199.9)])
    f = _df([(date(2026, 4, 2), "Internet - abril", "88", -199.9)], 100)
    r = MotorConciliacao().conciliar(b, f)
    dup = [d for d in r.divergencias if d.tipo == "E04"]
    assert len(dup) == 1 and dup[0].lancamentos_bancarios == [1, 2]
    assert "no extrato do banco" in dup[0].explicacao


def test_dois_pagamentos_iguais_legitimos_nao_sao_duplicidade():
    b = _df([(date(2026, 4, 2), "PIX ENVIADO DIARISTA", None, -150.0),
             (date(2026, 4, 2), "PIX ENVIADO DIARISTA", None, -150.0)])
    f = _df([(date(2026, 4, 2), "Diarista", None, -150.0), (date(2026, 4, 2), "Diarista", None, -150.0)], 100)
    r = MotorConciliacao().conciliar(b, f)
    assert [c.nivel for c in r.correspondencias] == ["exata", "exata"]
    assert r.divergencias == []


def test_parametros_invalidos():
    with pytest.raises(ValueError):
        Parametros.de_dict({"tolerancia_dias": -1})
