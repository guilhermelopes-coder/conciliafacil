"""Importação de planilhas, pré-visualização, mapeamento de colunas e modelos de importação."""
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auditoria import registrar
from ..config import get_settings
from ..database import get_db
from ..models import (ArquivoImportado, ContaBancaria, LancamentoBancario, LancamentoFinanceiro, ModeloImportacao,
                      Usuario)
from ..schemas import ModeloCriar
from ..services.importador import (CAMPOS, ROTULOS_CAMPOS, ErroImportacao, OpcoesLeitura, aplicar_mapeamento,
                                   hash_conteudo, hashes_lancamentos, ler_planilha, listar_abas, sugerir_mapeamento)
from ..services.conciliacao import lanc_dict
from ..security import exigir

router = APIRouter(prefix="/api", tags=["Importação"])

EXTENSOES = (".xlsx", ".xls", ".xlsm", ".csv", ".txt")


async def _ler_upload(arquivo: UploadFile) -> bytes:
    if not arquivo.filename or not arquivo.filename.lower().endswith(EXTENSOES):
        raise HTTPException(415, "Formato não suportado. Envie arquivos .xlsx, .xls ou .csv.")
    conteudo = await arquivo.read()
    limite = get_settings().tamanho_maximo_upload_mb * 1024 * 1024
    if len(conteudo) > limite:
        raise HTTPException(413, f"Arquivo maior que {get_settings().tamanho_maximo_upload_mb} MB.")
    if not conteudo:
        raise HTTPException(422, "O arquivo está vazio.")
    return conteudo


def _json_form(texto: str | None, padrao):
    if not texto:
        return padrao
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        raise HTTPException(422, "Parâmetros de importação inválidos.") from None


def modelo_dict(m: ModeloImportacao) -> dict:
    return {"id": m.id, "nome": m.nome, "tipo": m.tipo, "mapeamento": m.mapeamento, "opcoes": m.opcoes,
            "criado_em": m.criado_em.isoformat() if m.criado_em else None}


def arquivo_dict(a: ArquivoImportado) -> dict:
    return {"id": a.id, "nome_arquivo": a.nome_arquivo, "tipo": a.tipo, "conta_id": a.conta_id,
            "conta": a.conta.rotulo if a.conta else None, "qtd_linhas": a.qtd_linhas,
            "qtd_importadas": a.qtd_importadas, "qtd_repetidas": a.qtd_repetidas, "qtd_invalidas": a.qtd_invalidas,
            "avisos": a.avisos, "periodo_inicio": a.periodo_inicio.isoformat() if a.periodo_inicio else None,
            "periodo_fim": a.periodo_fim.isoformat() if a.periodo_fim else None,
            "saldo_inicial": None if a.saldo_inicial is None else float(a.saldo_inicial),
            "saldo_final": None if a.saldo_final is None else float(a.saldo_final),
            "criado_em": a.criado_em.isoformat() if a.criado_em else None}


# ------------------------------------------------------------------ campos e modelos
@router.get("/importacao/campos")
def campos(_=Depends(exigir("ler"))):
    return [{"campo": c, "rotulo": ROTULOS_CAMPOS[c]} for c in CAMPOS]


@router.get("/modelos-importacao")
def listar_modelos(db: Session = Depends(get_db), _=Depends(exigir("ler"))):
    return [modelo_dict(m) for m in db.scalars(select(ModeloImportacao).order_by(ModeloImportacao.nome))]


@router.post("/modelos-importacao", status_code=201)
def criar_modelo(dados: ModeloCriar, request: Request, db: Session = Depends(get_db),
                 u: Usuario = Depends(exigir("importar"))):
    invalidos = set(dados.mapeamento) - set(CAMPOS)
    if invalidos:
        raise HTTPException(422, f"Campos desconhecidos no mapeamento: {', '.join(invalidos)}")
    OpcoesLeitura.de_dict(dados.opcoes)  # valida
    m = ModeloImportacao(nome=dados.nome, tipo=dados.tipo, mapeamento=dados.mapeamento, opcoes=dados.opcoes,
                         criado_por=u.id)
    db.add(m)
    db.flush()
    registrar(db, u, "criar_modelo_importacao", "modelo_importacao", m.id, dados.model_dump(), request)
    db.commit()
    return modelo_dict(m)


@router.delete("/modelos-importacao/{mid}")
def excluir_modelo(mid: int, request: Request, db: Session = Depends(get_db), u: Usuario = Depends(exigir("importar"))):
    m = db.get(ModeloImportacao, mid)
    if not m:
        raise HTTPException(404, "Modelo não encontrado.")
    registrar(db, u, "excluir_modelo_importacao", "modelo_importacao", m.id, modelo_dict(m), request)
    db.delete(m)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ pré-visualização
@router.post("/importacao/previa")
async def previa(arquivo: UploadFile = File(...), opcoes: str | None = Form(None), conta_id: int | None = Form(None),
                 db: Session = Depends(get_db), _=Depends(exigir("importar"))):
    conteudo = await _ler_upload(arquivo)
    op = OpcoesLeitura.de_dict(_json_form(opcoes, {}))
    try:
        df = ler_planilha(conteudo, arquivo.filename, op)
        abas = listar_abas(conteudo, arquivo.filename)
    except ErroImportacao as exc:
        raise HTTPException(422, str(exc)) from None
    hash_ = hash_conteudo(conteudo)
    q = select(ArquivoImportado).where(ArquivoImportado.hash_arquivo == hash_)
    if conta_id:
        q = q.where(ArquivoImportado.conta_id == conta_id)
    anterior = db.scalars(q).first()
    amostra = df.head(15).astype(object).where(df.head(15).notna(), None)
    return {
        "nome_arquivo": arquivo.filename, "colunas": list(df.columns), "total_linhas": len(df),
        "amostra": [{k: (None if v is None else str(v)) for k, v in r.items()} for r in amostra.to_dict("records")],
        "sugestao_mapeamento": sugerir_mapeamento(list(df.columns)), "abas": abas,
        "arquivo_ja_importado": arquivo_dict(anterior) if anterior else None,
    }


# ------------------------------------------------------------------ importação definitiva
@router.post("/importacao", status_code=201)
async def importar(request: Request, arquivo: UploadFile = File(...), tipo: str = Form(...), conta_id: int = Form(...),
                   mapeamento: str = Form(...), opcoes: str | None = Form(None), modelo_id: int | None = Form(None),
                   forcar: bool = Form(False), db: Session = Depends(get_db), u: Usuario = Depends(exigir("importar"))):
    if tipo not in ("banco", "financeiro"):
        raise HTTPException(422, "Tipo deve ser 'banco' (extrato) ou 'financeiro' (planilha interna).")
    conta = db.get(ContaBancaria, conta_id)
    if not conta:
        raise HTTPException(404, "Conta bancária não encontrada.")
    conteudo = await _ler_upload(arquivo)
    mp = _json_form(mapeamento, {})
    op = OpcoesLeitura.de_dict(_json_form(opcoes, {}))

    hash_ = hash_conteudo(conteudo)
    anterior = db.scalars(select(ArquivoImportado).where(ArquivoImportado.hash_arquivo == hash_,
                                                        ArquivoImportado.conta_id == conta_id)).first()
    if anterior and not forcar:
        raise HTTPException(409, {
            "mensagem": (f"Este arquivo já foi importado em {anterior.criado_em:%d/%m/%Y %H:%M} "
                         f"(\"{anterior.nome_arquivo}\"). Confirme se deseja importar novamente; lançamentos "
                         f"já existentes serão ignorados."),
            "arquivo_anterior": arquivo_dict(anterior)})
    try:
        df = ler_planilha(conteudo, arquivo.filename, op)
        res = aplicar_mapeamento(df, mp, op)
    except ErroImportacao as exc:
        raise HTTPException(422, str(exc)) from None
    if res.lancamentos.empty:
        raise HTTPException(422, {"mensagem": "Nenhum lançamento válido foi encontrado com este mapeamento.",
                                  "erros": res.erros[:50]})

    Modelo = LancamentoBancario if tipo == "banco" else LancamentoFinanceiro
    hashes = hashes_lancamentos(res.lancamentos, conta_id)
    existentes = set(db.scalars(select(Modelo.hash_lancamento).where(Modelo.conta_id == conta_id,
                                                                     Modelo.hash_lancamento.in_(hashes))))
    lanc = res.lancamentos
    arq = ArquivoImportado(nome_arquivo=arquivo.filename[:255], hash_arquivo=hash_, tipo=tipo, conta_id=conta_id,
                           modelo_id=modelo_id, usuario_id=u.id, qtd_linhas=res.linhas_lidas,
                           periodo_inicio=min(lanc.data), periodo_fim=max(lanc.data),
                           saldo_inicial=res.saldo_inicial, saldo_final=res.saldo_final)
    db.add(arq)
    db.flush()
    novos, repetidos = 0, 0
    for h, r in zip(hashes, lanc.to_dict("records")):
        if h in existentes:
            repetidos += 1
            continue
        db.add(Modelo(arquivo_id=arq.id, conta_id=conta_id, data=r["data"], descricao=(r["descricao"] or "")[:500],
                      documento=(r["documento"] or None) and str(r["documento"])[:100], valor=round(r["valor"], 2),
                      saldo=None if r["saldo"] is None or r["saldo"] != r["saldo"] else round(r["saldo"], 2),
                      linha_origem=int(r["linha"]), hash_lancamento=h, dados_originais=r["dados_originais"]))
        novos += 1
    avisos = []
    if anterior:
        avisos.append("Arquivo idêntico a uma importação anterior (importado novamente por confirmação do usuário).")
    if repetidos:
        avisos.append(f"{repetidos} lançamento(s) já existiam em importações anteriores e foram ignorados.")
    if res.erros:
        avisos.append(f"{len(res.erros)} linha(s) com erro não foram importadas.")
    # alerta de lançamentos repetidos dentro do próprio arquivo (possível duplicidade)
    chaves = lanc.assign(doc=lanc.documento.fillna(""))[["data", "valor", "doc", "descricao"]]
    dup = int(chaves.duplicated().sum())
    if dup:
        avisos.append(f"{dup} lançamento(s) aparecem repetidos dentro do arquivo: o motor de conciliação vai "
                      f"verificar se são duplicidades.")
    arq.qtd_importadas, arq.qtd_repetidas, arq.qtd_invalidas, arq.avisos = novos, repetidos, len(res.erros), avisos
    registrar(db, u, "importar_arquivo", "arquivo_importado", arq.id,
              {"arquivo": arquivo.filename, "tipo": tipo, "conta_id": conta_id, "importados": novos,
               "repetidos": repetidos, "invalidos": len(res.erros), "forcado": bool(anterior)}, request)
    db.commit()
    db.refresh(arq)
    return {**arquivo_dict(arq), "erros": res.erros[:100]}


@router.get("/arquivos")
def listar_arquivos(conta_id: int | None = None, db: Session = Depends(get_db), _=Depends(exigir("ler"))):
    q = select(ArquivoImportado).order_by(ArquivoImportado.criado_em.desc())
    if conta_id:
        q = q.where(ArquivoImportado.conta_id == conta_id)
    return [arquivo_dict(a) for a in db.scalars(q.limit(500))]


@router.get("/arquivos/{aid}/lancamentos")
def lancamentos_arquivo(aid: int, db: Session = Depends(get_db), _=Depends(exigir("ler"))):
    a = db.get(ArquivoImportado, aid)
    if not a:
        raise HTTPException(404, "Arquivo não encontrado.")
    Modelo = LancamentoBancario if a.tipo == "banco" else LancamentoFinanceiro
    return [lanc_dict(l) for l in db.scalars(select(Modelo).where(Modelo.arquivo_id == aid).order_by(Modelo.linha_origem))]


@router.delete("/arquivos/{aid}")
def excluir_arquivo(aid: int, request: Request, db: Session = Depends(get_db), u: Usuario = Depends(exigir("configurar"))):
    """Remove uma importação e seus lançamentos (somente administrador). Conciliações já executadas que usam
    esses lançamentos impedem a exclusão, para preservar o histórico."""
    a = db.get(ArquivoImportado, aid)
    if not a:
        raise HTTPException(404, "Arquivo não encontrado.")
    from ..models import Conciliacao

    Modelo = LancamentoBancario if a.tipo == "banco" else LancamentoFinanceiro
    em_uso = db.scalar(select(func.count()).select_from(Conciliacao).where(
        Conciliacao.conta_id == a.conta_id, Conciliacao.periodo_inicio <= a.periodo_fim,
        Conciliacao.periodo_fim >= a.periodo_inicio))
    if em_uso:
        raise HTTPException(409, "Este arquivo já foi usado em conciliações e não pode ser excluído "
                                 "(o histórico é preservado).")
    registrar(db, u, "excluir_arquivo", "arquivo_importado", a.id, arquivo_dict(a), request)
    for l in db.scalars(select(Modelo).where(Modelo.arquivo_id == aid)):
        db.delete(l)
    db.delete(a)
    db.commit()
    return {"ok": True}
