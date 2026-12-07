"""Dashboard, relatórios e histórico de auditoria."""
import io
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auditoria import registrar
from ..database import get_db
from ..models import Conciliacao, HistoricoAlteracao, LancamentoBancario, LancamentoFinanceiro, Usuario
from ..security import exigir
from ..services import conciliacao as svc
from ..services import relatorios

router = APIRouter(prefix="/api", tags=["Painel"])


@router.get("/dashboard")
def dashboard(conciliacao_id: int | None = None, conta_id: int | None = None, db: Session = Depends(get_db),
              _=Depends(exigir("ler"))):
    q = select(Conciliacao).where(Conciliacao.situacao == "ativa").order_by(Conciliacao.criado_em.desc())
    if conciliacao_id:
        q = select(Conciliacao).where(Conciliacao.id == conciliacao_id)
    elif conta_id:
        q = q.where(Conciliacao.conta_id == conta_id)
    c = db.scalars(q).first()
    if not c:
        return {"conciliacao": None}
    r = c.resumo
    cont = svc.contadores_atuais(c)

    def serie(Modelo):
        lancs = db.scalars(select(Modelo).where(Modelo.conta_id == c.conta_id,
                                                Modelo.data.between(c.periodo_inicio, c.periodo_fim)))
        dias: dict[str, dict] = {}
        for l in lancs:
            k = l.data.isoformat()
            d = dias.setdefault(k, {"entradas": 0.0, "saidas": 0.0})
            if l.valor > 0:
                d["entradas"] += float(l.valor)
            else:
                d["saidas"] += -float(l.valor)
        return dias

    sb, sf = serie(LancamentoBancario), serie(LancamentoFinanceiro)
    grafico = [{"data": k, "entradas_banco": round(sb.get(k, {}).get("entradas", 0), 2),
                "saidas_banco": round(sb.get(k, {}).get("saidas", 0), 2),
                "entradas_financeiro": round(sf.get(k, {}).get("entradas", 0), 2),
                "saidas_financeiro": round(sf.get(k, {}).get("saidas", 0), 2)} for k in sorted(set(sb) | set(sf))]
    por_tipo: dict[str, dict] = {}
    por_grav = {"alta": 0, "media": 0, "baixa": 0}
    for d in c.divergencias:
        t = por_tipo.setdefault(d.tipo, {"tipo": d.tipo, "nome": d.tipo_nome, "total": 0, "abertas": 0})
        t["total"] += 1
        if d.situacao == "pendente":
            t["abertas"] += 1
            por_grav[d.gravidade] += 1
    return {
        "conciliacao": svc.conc_dict(c),
        "indicadores": {
            "total_bancarios": r.get("total_bancarios", 0), "total_financeiros": r.get("total_financeiros", 0),
            "conciliados": cont["conciliados"], "pendentes": cont["pendentes"],
            "aguardando_aprovacao": cont["aguardando_aprovacao"],
            "erros": cont["divergencias_abertas"], "erros_total": cont["divergencias_total"],
            "saldo_banco": r.get("saldo_final_banco"), "saldo_financeiro": r.get("saldo_final_financeiro"),
            "diferenca_saldo": r.get("diferenca_saldo"), "percentual_conciliado": cont["percentual_conciliado"],
            "entradas_banco": r.get("entradas_banco"), "saidas_banco": r.get("saidas_banco"),
            "entradas_financeiro": r.get("entradas_financeiro"), "saidas_financeiro": r.get("saidas_financeiro"),
        },
        "grafico_diario": grafico,
        "divergencias_por_tipo": sorted(por_tipo.values(), key=lambda x: x["tipo"]),
        "divergencias_abertas_por_gravidade": por_grav,
    }


@router.get("/relatorios/{cid}")
def relatorio(cid: int, request: Request, formato: str = "xlsx", situacao: str | None = None,
              db: Session = Depends(get_db), u: Usuario = Depends(exigir("ler"))):
    c = db.get(Conciliacao, cid)
    if not c:
        raise HTTPException(404, "Conciliação não encontrada.")
    dados = relatorios.montar_dados(c, set(situacao.split(",")) if situacao else None)
    titulo = f"Conciliação {c.conta.rotulo} – {c.periodo_inicio:%d/%m/%Y} a {c.periodo_fim:%d/%m/%Y}"
    if formato == "pdf":
        conteudo, media = relatorios.gerar_pdf(dados, titulo, c.resumo_ia), "application/pdf"
    elif formato == "xlsx":
        conteudo = relatorios.gerar_excel(dados, titulo)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        raise HTTPException(422, "Formato deve ser 'xlsx' ou 'pdf'.")
    registrar(db, u, "gerar_relatorio", "conciliacao", cid, {"formato": formato}, request)
    db.commit()
    nome = f"conciliacao_{cid}_{c.periodo_inicio:%Y-%m}.{formato}"
    return StreamingResponse(io.BytesIO(conteudo), media_type=media,
                             headers={"Content-Disposition": f'attachment; filename="{nome}"'})


@router.get("/historico")
def historico(acao: str | None = None, entidade: str | None = None, usuario_id: int | None = None,
              data_inicio: date | None = None, data_fim: date | None = None, limite: int = 300,
              db: Session = Depends(get_db), _=Depends(exigir("ler"))):
    q = select(HistoricoAlteracao).order_by(HistoricoAlteracao.criado_em.desc())
    if acao:
        q = q.where(HistoricoAlteracao.acao == acao)
    if entidade:
        q = q.where(HistoricoAlteracao.entidade == entidade)
    if usuario_id:
        q = q.where(HistoricoAlteracao.usuario_id == usuario_id)
    itens = db.scalars(q.limit(min(limite, 2000))).all()
    if data_inicio:
        itens = [h for h in itens if h.criado_em.date() >= data_inicio]
    if data_fim:
        itens = [h for h in itens if h.criado_em.date() <= data_fim]
    return [{"id": h.id, "usuario": h.usuario_nome, "usuario_id": h.usuario_id, "acao": h.acao,
             "entidade": h.entidade, "entidade_id": h.entidade_id, "detalhes": h.detalhes, "ip": h.ip,
             "criado_em": h.criado_em.isoformat()} for h in itens]
