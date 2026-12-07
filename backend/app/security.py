"""Autenticação (JWT + bcrypt) e controle de permissões por perfil."""
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import Usuario

oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# Permissões por perfil
PERMISSOES = {
    "admin": {"ler", "importar", "conciliar", "tratar", "configurar", "usuarios"},
    "analista": {"ler", "importar", "conciliar", "tratar"},
    "consulta": {"ler"},
}
PERFIS = list(PERMISSOES)


def gerar_hash(senha: str) -> str:
    return bcrypt.hashpw(senha.encode(), bcrypt.gensalt()).decode()


def verificar_senha(senha: str, hash_: str) -> bool:
    try:
        return bcrypt.checkpw(senha.encode(), hash_.encode())
    except ValueError:
        return False


def validar_forca_senha(senha: str) -> None:
    if len(senha) < 8 or senha.isalpha() or senha.isdigit():
        raise HTTPException(422, "A senha deve ter pelo menos 8 caracteres, com letras e números.")


def criar_token(usuario: Usuario) -> str:
    s = get_settings()
    agora = datetime.now(timezone.utc)
    payload = {"sub": str(usuario.id), "perfil": usuario.perfil, "iat": agora,
               "exp": agora + timedelta(minutes=s.jwt_expira_minutos)}
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm)


def usuario_atual(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> Usuario:
    s = get_settings()
    erro = HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão inválida ou expirada. Faça login novamente.",
                         headers={"WWW-Authenticate": "Bearer"})
    try:
        dados = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm])
        uid = int(dados["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise erro from None
    u = db.get(Usuario, uid)
    if not u or not u.ativo:
        raise erro
    return u


def exigir(permissao: str):
    def dep(u: Usuario = Depends(usuario_atual)) -> Usuario:
        if permissao not in PERMISSOES.get(u.perfil, set()):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Você não tem permissão para esta ação.")
        return u

    return dep
