"""Camada de serviço: carrega lançamentos do banco de dados, executa o motor e persiste os resultados."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (ArquivoImportado, Conciliacao, ContaBancaria, Correspondencia, Divergencia,
                      LancamentoBancario, LancamentoFinanceiro, Usuario)
from .motor import MotorConciliacao, Parametros


def _df(lancs) -> pd.DataFrame:
    return pd.DataFrame([{"id": l.id, "data": l.data, "descricao": l.descricao, "documento": l.documento,
                          "valor": float(l.valor), "saldo": None if l.saldo is None else float(l.saldo),
                          "linha": l.linha_origem} for l in lancs],
                        columns=["id", "data", "descricao", "documento", "valor", "saldo", "linha"])


def _dec(v) -> Decimal | None:
    return None if v is None else Decimal(str(round(v, 2)))


def executar(db: Session, conta: ContaBancaria, inicio: date, fim: date, parametros: dict,
             usuario: Usuario | None) -> Conciliacao:
    bancarios = db.scalars(select(LancamentoBancario).where(
        LancamentoBancario.conta_id == conta.id, LancamentoBancario.data.between(inicio, fim))
        .order_by(LancamentoBancario.data, LancamentoBancario.arquivo_id, LancamentoBancario.linha_origem)).all()
    financeiros = db.scalars(select(LancamentoFinanceiro).where(
        LancamentoFinanceiro.conta_id == conta.id, LancamentoFinanceiro.data.between(inicio, fim))
        .order_by(LancamentoFinanceiro.data, LancamentoFinanceiro.arquivo_id, LancamentoFinanceiro.linha_origem)).all()
    if not bancarios and not financeiros:
        raise ValueError("Não há lançamentos importados para esta conta no período informado.")

    params = dict(parametros or {})
    if params.get("saldo_inicial_banco") is None:
        # usa o saldo anterior informado no extrato importado mais antigo do período, se existir
        arq = db.scalars(select(ArquivoImportado).where(
            ArquivoImportado.conta_id == conta.id, ArquivoImportado.tipo == "banco",
            ArquivoImportado.saldo_inicial.is_not(None), ArquivoImportado.periodo_inicio >= inicio,
            ArquivoImportado.periodo_inicio <= fim).order_by(ArquivoImportado.periodo_inicio)).first()
        if arq is not None:
            params["saldo_inicial_banco"] = float(arq.saldo_inicial)
    p = Parametros.de_dict(params)
    resultado = MotorConciliacao(p).conciliar(_df(bancarios), _df(financeiros))

    # conciliações anteriores do mesmo período ficam no histórico como "substituídas"
    for antiga in db.scalars(select(Conciliacao).where(
            Conciliacao.conta_id == conta.id, Conciliacao.situacao == "ativa",
            Conciliacao.periodo_inicio <= fim, Conciliacao.periodo_fim >= inicio)):
        antiga.situacao = "substituida"

    conc = Conciliacao(conta_id=conta.id, periodo_inicio=inicio, periodo_fim=fim, parametros=p.como_dict(),
                       resumo=resultado.resumo, usuario_id=usuario.id if usuario else None)
    db.add(conc)
    db.flush()

    mapa_b = {l.id: l for l in bancarios}
    mapa_f = {l.id: l for l in financeiros}
    por_chave: dict[int, Correspondencia] = {}
    for c in resultado.correspondencias:
        corr = Correspondencia(conciliacao_id=conc.id, nivel=c.nivel, situacao=c.situacao, pontuacao=c.pontuacao,
                               criterios=c.criterios)
        corr.bancarios = [mapa_b[i] for i in c.bancarios]
        corr.financeiros = [mapa_f[i] for i in c.financeiros]
        db.add(corr)
        por_chave[c.chave] = corr
    db.flush()

    for n, d in enumerate(resultado.divergencias, start=1):
        corr = por_chave.get(d.correspondencia_chave) if d.correspondencia_chave is not None else None
        db.add(Divergencia(
            conciliacao_id=conc.id, correspondencia_id=corr.id if corr else None,
            codigo=f"DIV-{conc.id:05d}-{n:03d}", tipo=d.tipo, tipo_nome=d.tipo_nome, gravidade=d.gravidade,
            data=d.data, historico=d.historico, valor_bancario=_dec(d.valor_bancario),
            valor_financeiro=_dec(d.valor_financeiro), diferenca=_dec(d.diferenca), origem=d.origem, onde=d.onde,
            explicacao=d.explicacao, procedimento=d.procedimento, causas_possiveis=d.causas_possiveis,
            lancamentos_bancarios=d.lancamentos_bancarios, lancamentos_financeiros=d.lancamentos_financeiros,
        ))
    db.flush()
    return conc


# --------------------------------------------------------------------------- serialização
def _f(v):
    return None if v is None else float(v)


def lanc_dict(l) -> dict:
    return {"id": l.id, "data": l.data.isoformat(), "descricao": l.descricao, "documento": l.documento,
            "valor": float(l.valor), "saldo": _f(l.saldo), "linha_origem": l.linha_origem,
            "arquivo_id": l.arquivo_id, "dados_originais": l.dados_originais}


def div_dict(d: Divergencia, conta_rotulo: str | None = None) -> dict:
    return {
        "id": d.id, "codigo": d.codigo, "conciliacao_id": d.conciliacao_id, "correspondencia_id": d.correspondencia_id,
        "tipo": d.tipo, "tipo_nome": d.tipo_nome, "gravidade": d.gravidade, "situacao": d.situacao,
        "data": d.data.isoformat() if d.data else None, "historico": d.historico,
        "valor_bancario": _f(d.valor_bancario), "valor_financeiro": _f(d.valor_financeiro),
        "diferenca": _f(d.diferenca), "origem": d.origem, "onde": d.onde, "explicacao": d.explicacao,
        "procedimento": d.procedimento, "causas_possiveis": d.causas_possiveis,
        "lancamentos_bancarios": d.lancamentos_bancarios, "lancamentos_financeiros": d.lancamentos_financeiros,
        "justificativa": d.justificativa, "explicacao_ia": d.explicacao_ia,
        "tratado_em": d.tratado_em.isoformat() if d.tratado_em else None, "conta": conta_rotulo,
        "pode_aprovar": d.correspondencia_id is not None,
    }


def corr_dict(c: Correspondencia) -> dict:
    return {"id": c.id, "nivel": c.nivel, "situacao": c.situacao, "pontuacao": c.pontuacao, "criterios": c.criterios,
            "bancarios": [lanc_dict(l) for l in c.bancarios], "financeiros": [lanc_dict(l) for l in c.financeiros],
            "decidido_em": c.decidido_em.isoformat() if c.decidido_em else None}


def conc_dict(c: Conciliacao) -> dict:
    return {"id": c.id, "conta_id": c.conta_id, "conta": c.conta.rotulo if c.conta else None,
            "periodo_inicio": c.periodo_inicio.isoformat(), "periodo_fim": c.periodo_fim.isoformat(),
            "parametros": c.parametros, "resumo": c.resumo, "situacao": c.situacao, "resumo_ia": c.resumo_ia,
            "criado_em": c.criado_em.isoformat() if c.criado_em else None}


def contadores_atuais(c: Conciliacao) -> dict:
    """Quantidades considerando as decisões do usuário (aprovações) após a execução do motor."""
    concil_b = concil_f = pend_aprov = 0
    for corr in c.correspondencias:
        if corr.situacao in ("conciliada", "aprovada"):
            concil_b += len(corr.bancarios)
            concil_f += len(corr.financeiros)
        elif corr.situacao == "pendente":
            pend_aprov += 1
    total_b = c.resumo.get("total_bancarios", 0)
    total_f = c.resumo.get("total_financeiros", 0)
    total = total_b + total_f
    abertas = sum(1 for d in c.divergencias if d.situacao == "pendente")
    return {"conciliados_banco": concil_b, "conciliados_financeiro": concil_f,
            "conciliados": concil_b + concil_f, "pendentes": total - concil_b - concil_f,
            "aguardando_aprovacao": pend_aprov, "divergencias_abertas": abertas,
            "divergencias_total": len(c.divergencias),
            "percentual_conciliado": round(100 * (concil_b + concil_f) / total, 1) if total else 0.0}
