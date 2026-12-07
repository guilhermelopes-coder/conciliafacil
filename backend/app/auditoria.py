"""Registro do histórico de alterações (trilha de auditoria)."""
from fastapi import Request
from sqlalchemy.orm import Session

from .models import HistoricoAlteracao, Usuario


def registrar(db: Session, usuario: Usuario | None, acao: str, entidade: str, entidade_id: int | None = None,
              detalhes: dict | None = None, request: Request | None = None) -> None:
    db.add(HistoricoAlteracao(
        usuario_id=usuario.id if usuario else None,
        usuario_nome=usuario.nome if usuario else "sistema",
        acao=acao, entidade=entidade, entidade_id=entidade_id, detalhes=_serializavel(detalhes or {}),
        ip=request.client.host if request and request.client else None,
    ))


def _serializavel(v):
    from datetime import date, datetime
    from decimal import Decimal

    if isinstance(v, dict):
        return {str(k): _serializavel(x) for k, x in v.items()}
    if isinstance(v, (list, tuple, set)):
        return [_serializavel(x) for x in v]
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    return v
