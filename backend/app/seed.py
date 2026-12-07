"""Dados iniciais: administrador, bancos brasileiros mais comuns e (opcional) empresa/conta de demonstração."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import Banco, ContaBancaria, Empresa, Usuario
from .security import gerar_hash

BANCOS = [
    ("001", "Banco do Brasil"), ("033", "Santander"), ("104", "Caixa Econômica Federal"), ("237", "Bradesco"),
    ("341", "Itaú Unibanco"), ("077", "Banco Inter"), ("260", "Nu Pagamentos (Nubank)"), ("336", "C6 Bank"),
    ("748", "Sicredi"), ("756", "Sicoob"), ("422", "Banco Safra"), ("041", "Banrisul"), ("070", "BRB"),
    ("212", "Banco Original"), ("290", "PagSeguro"), ("380", "PicPay"), ("323", "Mercado Pago"),
]


def popular(db: Session, demo: bool = True) -> None:
    s = get_settings()
    if not db.scalar(select(Usuario).limit(1)):
        db.add(Usuario(nome=s.admin_nome, email=s.admin_email.lower(), senha_hash=gerar_hash(s.admin_senha),
                       perfil="admin"))
    if not db.scalar(select(Banco).limit(1)):
        db.add_all(Banco(codigo=c, nome=n) for c, n in BANCOS)
    db.flush()
    if demo and not db.scalar(select(Empresa).limit(1)):
        emp = Empresa(nome="Clube Esportivo Vida Ativa (demonstração)", cnpj=None)
        db.add(emp)
        db.flush()
        bb = db.scalar(select(Banco).where(Banco.codigo == "001"))
        db.add(ContaBancaria(empresa_id=emp.id, banco_id=bb.id, agencia="1234-5", numero="56789-0",
                             descricao="Conta movimento"))
    db.commit()
