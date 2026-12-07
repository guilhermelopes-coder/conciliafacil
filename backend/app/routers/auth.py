from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auditoria import registrar
from ..database import get_db
from ..models import Usuario
from ..schemas import TrocarSenha
from ..security import PERMISSOES, criar_token, gerar_hash, usuario_atual, validar_forca_senha, verificar_senha

router = APIRouter(prefix="/api/auth", tags=["Autenticação"])


def usuario_dict(u: Usuario) -> dict:
    return {"id": u.id, "nome": u.nome, "email": u.email, "perfil": u.perfil, "ativo": u.ativo,
            "empresa_id": u.empresa_id, "permissoes": sorted(PERMISSOES.get(u.perfil, []))}


@router.post("/login")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    u = db.scalar(select(Usuario).where(Usuario.email == form.username.strip().lower()))
    if not u or not verificar_senha(form.password, u.senha_hash):
        registrar(db, None, "login_falhou", "usuario", None, {"email": form.username}, request)
        db.commit()
        raise HTTPException(401, "E-mail ou senha incorretos.")
    if not u.ativo:
        raise HTTPException(403, "Usuário desativado. Procure o administrador.")
    registrar(db, u, "login", "usuario", u.id, {}, request)
    db.commit()
    return {"access_token": criar_token(u), "token_type": "bearer", "usuario": usuario_dict(u)}


@router.get("/me")
def me(u: Usuario = Depends(usuario_atual)):
    return usuario_dict(u)


@router.post("/trocar-senha")
def trocar_senha(dados: TrocarSenha, request: Request, u: Usuario = Depends(usuario_atual),
                 db: Session = Depends(get_db)):
    if not verificar_senha(dados.senha_atual, u.senha_hash):
        raise HTTPException(400, "Senha atual incorreta.")
    validar_forca_senha(dados.nova_senha)
    u.senha_hash = gerar_hash(dados.nova_senha)
    registrar(db, u, "trocar_senha", "usuario", u.id, {}, request)
    db.commit()
    return {"ok": True}
