"""Execução da conciliação, correspondências (aprovação/rejeição), divergências e suas ações."""
import io
from datetime import date, datetime, timezone

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auditoria import registrar
from ..database import get_db
from ..models import (Conciliacao, ContaBancaria, Correspondencia, Divergencia, LancamentoBancario,
                      LancamentoFinanceiro, Usuario)
from ..schemas import AcaoDivergencia, ExecutarConciliacao
from ..security import exigir
from ..services import conciliacao as svc
from ..services import ia_gemini
from ..services.catalogo_erros import CATALOGO

router = APIRouter(prefix="/api", tags=["Conciliação"])


def _conc(db: Session, cid: int) -> Conciliacao:
    c = db.get(Conciliacao, cid)
    if not c:
        raise HTTPException(404, "Conciliação não encontrada.")
    return c


def _div(db: Session, did: int) -> Divergencia:
    d = db.get(Divergencia, did)
    if not d:
        raise HTTPException(404, "Divergência não encontrada.")
    return d


# ------------------------------------------------------------------ conciliações
@router.get("/tipos-divergencia")
def tipos(_=Depends(exigir("ler"))):
    return [{"codigo": t.codigo, "nome": t.nome, "gravidade": t.gravidade, "origem": t.origem, "resumo": t.resumo,
             "procedimento": t.procedimento, "causas": t.causas} for t in CATALOGO.values()]


@router.post("/conciliacoes", status_code=201)
def executar(dados: ExecutarConciliacao, request: Request, db: Session = Depends(get_db),
             u: Usuario = Depends(exigir("conciliar"))):
    conta = db.get(ContaBancaria, dados.conta_id)
    if not conta:
        raise HTTPException(404, "Conta bancária não encontrada.")
    params = dados.parametros.model_dump(exclude_none=True)
    try:
        conc = svc.executar(db, conta, dados.periodo_inicio, dados.periodo_fim, params, u)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    registrar(db, u, "executar_conciliacao", "conciliacao", conc.id,
              {"conta_id": conta.id, "periodo": [dados.periodo_inicio, dados.periodo_fim], "parametros": params,
               "resumo": conc.resumo}, request)
    db.commit()
    db.refresh(conc)
    return {**svc.conc_dict(conc), "contadores": svc.contadores_atuais(conc)}


@router.get("/conciliacoes")
def listar(conta_id: int | None = None, incluir_substituidas: bool = False, db: Session = Depends(get_db),
           _=Depends(exigir("ler"))):
    q = select(Conciliacao).order_by(Conciliacao.criado_em.desc())
    if conta_id:
        q = q.where(Conciliacao.conta_id == conta_id)
    if not incluir_substituidas:
        q = q.where(Conciliacao.situacao == "ativa")
    return [{**svc.conc_dict(c), "contadores": svc.contadores_atuais(c)} for c in db.scalars(q.limit(200))]


@router.get("/conciliacoes/{cid}")
def detalhe(cid: int, db: Session = Depends(get_db), _=Depends(exigir("ler"))):
    c = _conc(db, cid)
    return {**svc.conc_dict(c), "contadores": svc.contadores_atuais(c)}


@router.get("/conciliacoes/{cid}/correspondencias")
def correspondencias(cid: int, nivel: str | None = None, situacao: str | None = None, db: Session = Depends(get_db),
                     _=Depends(exigir("ler"))):
    c = _conc(db, cid)
    itens = [x for x in c.correspondencias if (not nivel or x.nivel == nivel) and (not situacao or x.situacao == situacao)]
    divs = {d.correspondencia_id: d for d in c.divergencias if d.correspondencia_id}
    return [{**svc.corr_dict(x), "divergencia": svc.div_dict(divs[x.id]) if x.id in divs else None} for x in itens]


def _decidir(db: Session, corr: Correspondencia, aprovar: bool, u: Usuario, request: Request,
             justificativa: str | None = None):
    if corr.situacao == "conciliada":
        raise HTTPException(409, "Correspondências exatas já são conciliadas automaticamente.")
    corr.situacao = "aprovada" if aprovar else "rejeitada"
    corr.decidido_por, corr.decidido_em = u.id, datetime.now(timezone.utc)
    for d in corr.conciliacao.divergencias:
        if d.correspondencia_id == corr.id:
            d.situacao = "aprovada" if aprovar else "pendente"
            d.tratado_por, d.tratado_em = u.id, corr.decidido_em
            if justificativa:
                d.justificativa = justificativa
    registrar(db, u, "aprovar_conciliacao" if aprovar else "rejeitar_conciliacao", "correspondencia", corr.id,
              {"bancarios": [l.id for l in corr.bancarios], "financeiros": [l.id for l in corr.financeiros],
               "justificativa": justificativa}, request)


@router.post("/correspondencias/{corr_id}/aprovar")
def aprovar_corr(corr_id: int, request: Request, dados: AcaoDivergencia | None = None, db: Session = Depends(get_db),
                 u: Usuario = Depends(exigir("tratar"))):
    corr = db.get(Correspondencia, corr_id) or _nao_encontrado()
    _decidir(db, corr, True, u, request, dados.justificativa if dados else None)
    db.commit()
    return svc.corr_dict(corr)


@router.post("/correspondencias/{corr_id}/rejeitar")
def rejeitar_corr(corr_id: int, request: Request, dados: AcaoDivergencia | None = None, db: Session = Depends(get_db),
                  u: Usuario = Depends(exigir("tratar"))):
    corr = db.get(Correspondencia, corr_id) or _nao_encontrado()
    _decidir(db, corr, False, u, request, dados.justificativa if dados else None)
    db.commit()
    return svc.corr_dict(corr)


def _nao_encontrado():
    raise HTTPException(404, "Correspondência não encontrada.")


# ------------------------------------------------------------------ divergências
def _filtrar(db: Session, conciliacao_id, data_inicio, data_fim, banco_id, conta_id, tipo, valor_min, valor_max,
             situacao, gravidade, busca):
    q = select(Divergencia).join(Conciliacao).join(ContaBancaria, Conciliacao.conta_id == ContaBancaria.id)
    if conciliacao_id:
        q = q.where(Divergencia.conciliacao_id == conciliacao_id)
    else:
        q = q.where(Conciliacao.situacao == "ativa")
    if data_inicio:
        q = q.where(Divergencia.data >= data_inicio)
    if data_fim:
        q = q.where(Divergencia.data <= data_fim)
    if banco_id:
        q = q.where(ContaBancaria.banco_id == banco_id)
    if conta_id:
        q = q.where(ContaBancaria.id == conta_id)
    if tipo:
        q = q.where(Divergencia.tipo.in_(tipo.split(",")))
    if situacao:
        q = q.where(Divergencia.situacao.in_(situacao.split(",")))
    if gravidade:
        q = q.where(Divergencia.gravidade.in_(gravidade.split(",")))
    if busca:
        q = q.where(Divergencia.historico.ilike(f"%{busca}%") | Divergencia.codigo.ilike(f"%{busca}%"))
    itens = list(db.scalars(q.order_by(Divergencia.data, Divergencia.id)))

    def valor_ref(d):
        vals = [abs(float(v)) for v in (d.diferenca, d.valor_bancario, d.valor_financeiro) if v is not None]
        return max(vals) if vals else 0.0

    if valor_min is not None:
        itens = [d for d in itens if valor_ref(d) >= valor_min]
    if valor_max is not None:
        itens = [d for d in itens if valor_ref(d) <= valor_max]
    return itens


@router.get("/divergencias")
def listar_divergencias(conciliacao_id: int | None = None, data_inicio: date | None = None,
                        data_fim: date | None = None, banco_id: int | None = None, conta_id: int | None = None,
                        tipo: str | None = None, valor_min: float | None = None, valor_max: float | None = None,
                        situacao: str | None = None, gravidade: str | None = None, busca: str | None = None,
                        db: Session = Depends(get_db), _=Depends(exigir("ler"))):
    itens = _filtrar(db, conciliacao_id, data_inicio, data_fim, banco_id, conta_id, tipo, valor_min, valor_max,
                     situacao, gravidade, busca)
    return [svc.div_dict(d, d.conciliacao.conta.rotulo) for d in itens]


@router.get("/divergencias/exportar")
def exportar_divergencias(formato: str = "xlsx", conciliacao_id: int | None = None, data_inicio: date | None = None,
                          data_fim: date | None = None, banco_id: int | None = None, conta_id: int | None = None,
                          tipo: str | None = None, valor_min: float | None = None, valor_max: float | None = None,
                          situacao: str | None = None, gravidade: str | None = None, busca: str | None = None,
                          request: Request = None, db: Session = Depends(get_db), u: Usuario = Depends(exigir("ler"))):
    itens = _filtrar(db, conciliacao_id, data_inicio, data_fim, banco_id, conta_id, tipo, valor_min, valor_max,
                     situacao, gravidade, busca)
    linhas = [{"Código": d.codigo, "Conta": d.conciliacao.conta.rotulo, "Tipo": f"{d.tipo} – {d.tipo_nome}",
               "Gravidade": d.gravidade, "Situação": d.situacao, "Data": d.data, "Histórico": d.historico,
               "Valor banco": None if d.valor_bancario is None else float(d.valor_bancario),
               "Valor financeiro": None if d.valor_financeiro is None else float(d.valor_financeiro),
               "Diferença": None if d.diferenca is None else float(d.diferenca), "Origem": d.origem, "Onde": d.onde,
               "Explicação": d.explicacao, "Procedimento recomendado": d.procedimento,
               "Justificativa": d.justificativa} for d in itens]
    df = pd.DataFrame(linhas)
    registrar(db, u, "exportar_divergencias", "divergencia", None, {"quantidade": len(itens), "formato": formato},
              request)
    db.commit()
    buf = io.BytesIO()
    if formato == "csv":
        buf.write(df.to_csv(index=False, sep=";", decimal=",", date_format="%d/%m/%Y").encode("utf-8-sig"))
        media, ext = "text/csv", "csv"
    else:
        from ..services.relatorios import gerar_excel

        buf.write(gerar_excel({"Divergências": df}, "Divergências"))
        media, ext = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"
    buf.seek(0)
    return StreamingResponse(buf, media_type=media,
                             headers={"Content-Disposition": f'attachment; filename="divergencias.{ext}"'})


@router.get("/divergencias/{did}")
def detalhe_divergencia(did: int, db: Session = Depends(get_db), _=Depends(exigir("ler"))):
    d = _div(db, did)
    bancarios = [svc.lanc_dict(l) for l in db.scalars(select(LancamentoBancario).where(
        LancamentoBancario.id.in_(d.lancamentos_bancarios or [-1])))]
    financeiros = [svc.lanc_dict(l) for l in db.scalars(select(LancamentoFinanceiro).where(
        LancamentoFinanceiro.id.in_(d.lancamentos_financeiros or [-1])))]
    corr = db.get(Correspondencia, d.correspondencia_id) if d.correspondencia_id else None
    return {**svc.div_dict(d, d.conciliacao.conta.rotulo), "bancarios": bancarios, "financeiros": financeiros,
            "correspondencia": svc.corr_dict(corr) if corr else None}


def _tratar(db: Session, d: Divergencia, nova: str, u: Usuario, request: Request, justificativa: str | None):
    anterior = d.situacao
    d.situacao = nova
    d.tratado_por, d.tratado_em = u.id, datetime.now(timezone.utc)
    if justificativa:
        d.justificativa = justificativa
    registrar(db, u, f"divergencia_{nova}", "divergencia", d.id,
              {"codigo": d.codigo, "de": anterior, "para": nova, "justificativa": justificativa}, request)


@router.post("/divergencias/{did}/resolver")
def resolver(did: int, request: Request, dados: AcaoDivergencia | None = None, db: Session = Depends(get_db),
             u: Usuario = Depends(exigir("tratar"))):
    d = _div(db, did)
    _tratar(db, d, "resolvida", u, request, dados.justificativa if dados else None)
    db.commit()
    return svc.div_dict(d)


@router.post("/divergencias/{did}/ignorar")
def ignorar(did: int, dados: AcaoDivergencia, request: Request, db: Session = Depends(get_db),
            u: Usuario = Depends(exigir("tratar"))):
    if not dados.justificativa or len(dados.justificativa.strip()) < 10:
        raise HTTPException(422, "Para ignorar uma divergência, escreva uma justificativa (mínimo de 10 caracteres).")
    d = _div(db, did)
    _tratar(db, d, "ignorada", u, request, dados.justificativa.strip())
    db.commit()
    return svc.div_dict(d)


@router.post("/divergencias/{did}/reabrir")
def reabrir(did: int, request: Request, db: Session = Depends(get_db), u: Usuario = Depends(exigir("tratar"))):
    d = _div(db, did)
    if d.correspondencia_id:
        corr = db.get(Correspondencia, d.correspondencia_id)
        if corr and corr.situacao in ("aprovada", "rejeitada"):
            corr.situacao = "pendente"
    _tratar(db, d, "pendente", u, request, None)
    db.commit()
    return svc.div_dict(d)


@router.post("/divergencias/{did}/aprovar")
def aprovar_divergencia(did: int, request: Request, dados: AcaoDivergencia | None = None,
                        db: Session = Depends(get_db), u: Usuario = Depends(exigir("tratar"))):
    d = _div(db, did)
    if not d.correspondencia_id:
        raise HTTPException(409, "Esta divergência não possui uma correspondência sugerida para aprovar. "
                                 "Use \"Marcar como resolvido\" após corrigir o lançamento.")
    corr = db.get(Correspondencia, d.correspondencia_id)
    _decidir(db, corr, True, u, request, dados.justificativa if dados else None)
    db.commit()
    return svc.div_dict(d)


@router.post("/divergencias/{did}/explicar-ia")
def explicar_ia(did: int, request: Request, db: Session = Depends(get_db), u: Usuario = Depends(exigir("ler"))):
    det = detalhe_divergencia(did, db)
    campos = {k: det[k] for k in ("codigo", "tipo", "tipo_nome", "gravidade", "data", "historico", "valor_bancario",
                                  "valor_financeiro", "diferenca", "origem", "onde", "explicacao", "procedimento",
                                  "causas_possiveis")}
    limpar = lambda ls: [{k: l[k] for k in ("data", "descricao", "documento", "valor", "saldo", "linha_origem")}  # noqa
                         for l in ls]
    texto, ia = ia_gemini.explicar_divergencia(campos, limpar(det["bancarios"]), limpar(det["financeiros"]))
    if ia:
        d = _div(db, did)
        d.explicacao_ia = texto  # apenas texto explicativo; nenhum dado financeiro é alterado
        registrar(db, u, "explicacao_ia", "divergencia", did, {"codigo": d.codigo}, request)
        db.commit()
    return {"texto": texto, "gerado_por_ia": ia}


# ------------------------------------------------------------------ IA: resumo e perguntas
@router.post("/conciliacoes/{cid}/resumo-ia")
def resumo_ia(cid: int, request: Request, db: Session = Depends(get_db), u: Usuario = Depends(exigir("ler"))):
    c = _conc(db, cid)
    divs = [svc.div_dict(d) for d in c.divergencias]
    texto, ia = ia_gemini.resumir_conciliacao({**svc.conc_dict(c), "contadores": svc.contadores_atuais(c)}, divs)
    c.resumo_ia = texto
    registrar(db, u, "resumo_ia", "conciliacao", cid, {"gerado_por_ia": ia}, request)
    db.commit()
    return {"texto": texto, "gerado_por_ia": ia}


@router.post("/conciliacoes/{cid}/perguntar")
def perguntar(cid: int, dados: dict, request: Request, db: Session = Depends(get_db),
              u: Usuario = Depends(exigir("ler"))):
    from ..schemas import PerguntaIA

    p = PerguntaIA(**dados)
    c = _conc(db, cid)
    contexto = {"conciliacao": {**svc.conc_dict(c), "contadores": svc.contadores_atuais(c)},
                "divergencias": [{k: v for k, v in svc.div_dict(d).items()
                                  if k not in ("explicacao_ia", "lancamentos_bancarios", "lancamentos_financeiros")}
                                 for d in c.divergencias]}
    if p.divergencia_id:
        contexto["divergencia_em_foco"] = detalhe_divergencia(p.divergencia_id, db)
    texto, ia = ia_gemini.responder_pergunta(p.pergunta, contexto)
    registrar(db, u, "pergunta_ia", "conciliacao", cid, {"pergunta": p.pergunta[:300]}, request)
    db.commit()
    return {"texto": texto, "gerado_por_ia": ia}


@router.get("/ia/status")
def status_ia(_=Depends(exigir("ler"))):
    from ..config import get_settings

    return {"configurada": ia_gemini.ia_configurada(), "modelo": get_settings().gemini_model}
