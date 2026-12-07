"""Usuários, empresas, bancos e contas bancárias."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auditoria import registrar
from ..database import get_db
from ..models import Banco, ContaBancaria, Empresa, Usuario
from ..schemas import BancoCriar, ContaCriar, EmpresaCriar, UsuarioAtualizar, UsuarioCriar
from ..security import PERFIS, exigir, gerar_hash, validar_forca_senha
from .auth import usuario_dict

router = APIRouter(prefix="/api", tags=["Cadastros"])


# ------------------------------------------------------------------ usuários (somente admin)
@router.get("/usuarios")
def listar_usuarios(db: Session = Depends(get_db), _=Depends(exigir("usuarios"))):
    return [usuario_dict(u) for u in db.scalars(select(Usuario).order_by(Usuario.nome))]


@router.post("/usuarios", status_code=201)
def criar_usuario(dados: UsuarioCriar, request: Request, db: Session = Depends(get_db),
                  u: Usuario = Depends(exigir("usuarios"))):
    if dados.perfil not in PERFIS:
        raise HTTPException(422, f"Perfil inválido. Use: {', '.join(PERFIS)}.")
    validar_forca_senha(dados.senha)
    email = dados.email.lower()
    if db.scalar(select(Usuario).where(Usuario.email == email)):
        raise HTTPException(409, "Já existe um usuário com este e-mail.")
    novo = Usuario(nome=dados.nome, email=email, senha_hash=gerar_hash(dados.senha), perfil=dados.perfil,
                   empresa_id=dados.empresa_id)
    db.add(novo)
    db.flush()
    registrar(db, u, "criar_usuario", "usuario", novo.id, {"email": email, "perfil": dados.perfil}, request)
    db.commit()
    return usuario_dict(novo)


@router.patch("/usuarios/{uid}")
def atualizar_usuario(uid: int, dados: UsuarioAtualizar, request: Request, db: Session = Depends(get_db),
                      u: Usuario = Depends(exigir("usuarios"))):
    alvo = db.get(Usuario, uid) or _404("Usuário")
    mudancas = dados.model_dump(exclude_none=True)
    if "perfil" in mudancas and mudancas["perfil"] not in PERFIS:
        raise HTTPException(422, "Perfil inválido.")
    if alvo.id == u.id and (mudancas.get("ativo") is False or mudancas.get("perfil", "admin") != "admin"):
        raise HTTPException(400, "Você não pode desativar ou rebaixar o seu próprio usuário.")
    if "senha" in mudancas:
        validar_forca_senha(mudancas["senha"])
        alvo.senha_hash = gerar_hash(mudancas.pop("senha"))
        mudancas["senha"] = "(alterada)"
    for k, v in mudancas.items():
        if k != "senha":
            setattr(alvo, k, v)
    registrar(db, u, "atualizar_usuario", "usuario", alvo.id, mudancas, request)
    db.commit()
    return usuario_dict(alvo)


# ------------------------------------------------------------------ empresas
@router.get("/empresas")
def listar_empresas(db: Session = Depends(get_db), _=Depends(exigir("ler"))):
    return [{"id": e.id, "nome": e.nome, "cnpj": e.cnpj} for e in db.scalars(select(Empresa).order_by(Empresa.nome))]


@router.post("/empresas", status_code=201)
def criar_empresa(dados: EmpresaCriar, request: Request, db: Session = Depends(get_db),
                  u: Usuario = Depends(exigir("configurar"))):
    e = Empresa(nome=dados.nome, cnpj=dados.cnpj)
    db.add(e)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Já existe uma empresa com este CNPJ.") from None
    registrar(db, u, "criar_empresa", "empresa", e.id, dados.model_dump(), request)
    db.commit()
    return {"id": e.id, "nome": e.nome, "cnpj": e.cnpj}


# ------------------------------------------------------------------ bancos
@router.get("/bancos")
def listar_bancos(db: Session = Depends(get_db), _=Depends(exigir("ler"))):
    return [{"id": b.id, "codigo": b.codigo, "nome": b.nome} for b in db.scalars(select(Banco).order_by(Banco.codigo))]


@router.post("/bancos", status_code=201)
def criar_banco(dados: BancoCriar, request: Request, db: Session = Depends(get_db),
                u: Usuario = Depends(exigir("configurar"))):
    if db.scalar(select(Banco).where(Banco.codigo == dados.codigo)):
        raise HTTPException(409, "Já existe um banco com este código.")
    b = Banco(codigo=dados.codigo, nome=dados.nome)
    db.add(b)
    db.flush()
    registrar(db, u, "criar_banco", "banco", b.id, dados.model_dump(), request)
    db.commit()
    return {"id": b.id, "codigo": b.codigo, "nome": b.nome}


# ------------------------------------------------------------------ contas bancárias
def conta_dict(c: ContaBancaria) -> dict:
    return {"id": c.id, "empresa_id": c.empresa_id, "empresa": c.empresa.nome, "banco_id": c.banco_id,
            "banco": c.banco.nome, "banco_codigo": c.banco.codigo, "agencia": c.agencia, "numero": c.numero,
            "descricao": c.descricao, "ativa": c.ativa, "rotulo": c.rotulo}


@router.get("/contas")
def listar_contas(db: Session = Depends(get_db), _=Depends(exigir("ler"))):
    return [conta_dict(c) for c in db.scalars(select(ContaBancaria).order_by(ContaBancaria.id))]


@router.post("/contas", status_code=201)
def criar_conta(dados: ContaCriar, request: Request, db: Session = Depends(get_db),
                u: Usuario = Depends(exigir("configurar"))):
    if not db.get(Empresa, dados.empresa_id) or not db.get(Banco, dados.banco_id):
        raise HTTPException(422, "Empresa ou banco não encontrado.")
    c = ContaBancaria(**dados.model_dump())
    db.add(c)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Esta conta bancária já está cadastrada.") from None
    registrar(db, u, "criar_conta", "conta_bancaria", c.id, dados.model_dump(), request)
    db.commit()
    db.refresh(c)
    return conta_dict(c)


def _404(nome: str):
    raise HTTPException(404, f"{nome} não encontrado(a).")
