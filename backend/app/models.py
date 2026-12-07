"""Modelo de dados do ConciliaFácil.

Tabelas principais:
- usuarios, empresas, bancos, contas_bancarias
- modelos_importacao, arquivos_importados
- lancamentos_bancarios, lancamentos_financeiros
- conciliacoes (cada execução do motor), correspondencias (pares/grupos encontrados)
- divergencias
- historico_alteracoes (auditoria)
"""
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def agora() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- cadastros
class Empresa(Base):
    __tablename__ = "empresas"
    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(200))
    cnpj: Mapped[str | None] = mapped_column(String(20), unique=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)

    contas: Mapped[list["ContaBancaria"]] = relationship(back_populates="empresa")


class Usuario(Base):
    __tablename__ = "usuarios"
    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    senha_hash: Mapped[str] = mapped_column(String(200))
    # admin: tudo | analista: importa, concilia e trata divergências | consulta: somente leitura
    perfil: Mapped[str] = mapped_column(String(20), default="analista")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    empresa_id: Mapped[int | None] = mapped_column(ForeignKey("empresas.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class Banco(Base):
    __tablename__ = "bancos"
    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(10), unique=True)
    nome: Mapped[str] = mapped_column(String(150))


class ContaBancaria(Base):
    __tablename__ = "contas_bancarias"
    id: Mapped[int] = mapped_column(primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"))
    banco_id: Mapped[int] = mapped_column(ForeignKey("bancos.id"))
    agencia: Mapped[str] = mapped_column(String(20))
    numero: Mapped[str] = mapped_column(String(30))
    descricao: Mapped[str | None] = mapped_column(String(200))
    ativa: Mapped[bool] = mapped_column(Boolean, default=True)

    empresa: Mapped[Empresa] = relationship(back_populates="contas")
    banco: Mapped[Banco] = relationship()

    __table_args__ = (UniqueConstraint("banco_id", "agencia", "numero", name="uq_conta"),)

    @property
    def rotulo(self) -> str:
        return f"{self.banco.nome} • Ag {self.agencia} • CC {self.numero}"


# --------------------------------------------------------------------------- importação
class ModeloImportacao(Base):
    """Configuração reutilizável de leitura de planilha (mapeamento de colunas)."""

    __tablename__ = "modelos_importacao"
    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(150))
    tipo: Mapped[str] = mapped_column(String(20))  # banco | financeiro
    # {"data": "Dt Movimento", "descricao": "Histórico", "documento": ..., "entrada": ..., "saida": ..., "valor": ..., "saldo": ..., "conta": ...}
    mapeamento: Mapped[dict] = mapped_column(JSON)
    # {"linha_cabecalho": 0, "separador": ";", "decimal": ",", "formato_data": "%d/%m/%Y", "inverter_sinal": false, "aba": null}
    opcoes: Mapped[dict] = mapped_column(JSON, default=dict)
    criado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class ArquivoImportado(Base):
    __tablename__ = "arquivos_importados"
    id: Mapped[int] = mapped_column(primary_key=True)
    nome_arquivo: Mapped[str] = mapped_column(String(255))
    hash_arquivo: Mapped[str] = mapped_column(String(64), index=True)
    tipo: Mapped[str] = mapped_column(String(20))  # banco | financeiro
    conta_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"))
    modelo_id: Mapped[int | None] = mapped_column(ForeignKey("modelos_importacao.id"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    qtd_linhas: Mapped[int] = mapped_column(Integer, default=0)
    qtd_importadas: Mapped[int] = mapped_column(Integer, default=0)
    qtd_repetidas: Mapped[int] = mapped_column(Integer, default=0)
    qtd_invalidas: Mapped[int] = mapped_column(Integer, default=0)
    avisos: Mapped[list] = mapped_column(JSON, default=list)
    periodo_inicio: Mapped[date | None] = mapped_column(Date)
    periodo_fim: Mapped[date | None] = mapped_column(Date)
    saldo_inicial: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    saldo_final: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)

    conta: Mapped[ContaBancaria] = relationship()


class _LancamentoMixin:
    id: Mapped[int] = mapped_column(primary_key=True)
    data: Mapped[date] = mapped_column(Date, index=True)
    descricao: Mapped[str] = mapped_column(String(500), default="")
    documento: Mapped[str | None] = mapped_column(String(100))
    valor: Mapped[Decimal] = mapped_column(Numeric(16, 2))  # positivo = entrada, negativo = saída
    saldo: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    linha_origem: Mapped[int] = mapped_column(Integer, default=0)
    hash_lancamento: Mapped[str] = mapped_column(String(64), index=True)
    dados_originais: Mapped[dict] = mapped_column(JSON, default=dict)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class LancamentoBancario(_LancamentoMixin, Base):
    __tablename__ = "lancamentos_bancarios"
    arquivo_id: Mapped[int] = mapped_column(ForeignKey("arquivos_importados.id", ondelete="CASCADE"))
    conta_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"), index=True)
    __table_args__ = (UniqueConstraint("conta_id", "hash_lancamento", name="uq_lanc_banco"),)


class LancamentoFinanceiro(_LancamentoMixin, Base):
    __tablename__ = "lancamentos_financeiros"
    arquivo_id: Mapped[int] = mapped_column(ForeignKey("arquivos_importados.id", ondelete="CASCADE"))
    conta_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"), index=True)
    __table_args__ = (UniqueConstraint("conta_id", "hash_lancamento", name="uq_lanc_fin"),)


# --------------------------------------------------------------------------- conciliação
class Conciliacao(Base):
    """Uma execução do motor de conciliação para uma conta e um período."""

    __tablename__ = "conciliacoes"
    id: Mapped[int] = mapped_column(primary_key=True)
    conta_id: Mapped[int] = mapped_column(ForeignKey("contas_bancarias.id"), index=True)
    periodo_inicio: Mapped[date] = mapped_column(Date)
    periodo_fim: Mapped[date] = mapped_column(Date)
    parametros: Mapped[dict] = mapped_column(JSON, default=dict)
    resumo: Mapped[dict] = mapped_column(JSON, default=dict)
    situacao: Mapped[str] = mapped_column(String(20), default="ativa")  # ativa | substituida
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    resumo_ia: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)

    conta: Mapped[ContaBancaria] = relationship()
    correspondencias: Mapped[list["Correspondencia"]] = relationship(
        back_populates="conciliacao", cascade="all, delete-orphan"
    )
    divergencias: Mapped[list["Divergencia"]] = relationship(
        back_populates="conciliacao", cascade="all, delete-orphan"
    )


correspondencia_bancario = Table(
    "correspondencia_bancario",
    Base.metadata,
    Column("correspondencia_id", ForeignKey("correspondencias.id", ondelete="CASCADE"), primary_key=True),
    Column("lancamento_id", ForeignKey("lancamentos_bancarios.id", ondelete="CASCADE"), primary_key=True),
)
correspondencia_financeiro = Table(
    "correspondencia_financeiro",
    Base.metadata,
    Column("correspondencia_id", ForeignKey("correspondencias.id", ondelete="CASCADE"), primary_key=True),
    Column("lancamento_id", ForeignKey("lancamentos_financeiros.id", ondelete="CASCADE"), primary_key=True),
)


class Correspondencia(Base):
    """Ligação entre lançamento(s) do banco e lançamento(s) do financeiro."""

    __tablename__ = "correspondencias"
    id: Mapped[int] = mapped_column(primary_key=True)
    conciliacao_id: Mapped[int] = mapped_column(ForeignKey("conciliacoes.id", ondelete="CASCADE"), index=True)
    nivel: Mapped[str] = mapped_column(String(20))  # exata | provavel
    # conciliada (automática, exata) | pendente (aguarda aprovação) | aprovada | rejeitada
    situacao: Mapped[str] = mapped_column(String(20))
    pontuacao: Mapped[float] = mapped_column(default=0.0)
    criterios: Mapped[list] = mapped_column(JSON, default=list)
    decidido_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    decidido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    conciliacao: Mapped[Conciliacao] = relationship(back_populates="correspondencias")
    bancarios: Mapped[list[LancamentoBancario]] = relationship(secondary=correspondencia_bancario)
    financeiros: Mapped[list[LancamentoFinanceiro]] = relationship(secondary=correspondencia_financeiro)


class Divergencia(Base):
    __tablename__ = "divergencias"
    id: Mapped[int] = mapped_column(primary_key=True)
    conciliacao_id: Mapped[int] = mapped_column(ForeignKey("conciliacoes.id", ondelete="CASCADE"), index=True)
    correspondencia_id: Mapped[int | None] = mapped_column(ForeignKey("correspondencias.id", ondelete="SET NULL"))
    codigo: Mapped[str] = mapped_column(String(20))  # ex.: DIV-2026-000123
    tipo: Mapped[str] = mapped_column(String(10), index=True)  # E01..E10
    tipo_nome: Mapped[str] = mapped_column(String(100))
    gravidade: Mapped[str] = mapped_column(String(10))  # alta | media | baixa
    # pendente | resolvida | aprovada | ignorada
    situacao: Mapped[str] = mapped_column(String(20), default="pendente", index=True)
    data: Mapped[date | None] = mapped_column(Date)
    historico: Mapped[str] = mapped_column(String(500), default="")
    valor_bancario: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    valor_financeiro: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    diferenca: Mapped[Decimal | None] = mapped_column(Numeric(16, 2))
    origem: Mapped[str] = mapped_column(String(300))
    onde: Mapped[str] = mapped_column(Text, default="")
    explicacao: Mapped[str] = mapped_column(Text)
    procedimento: Mapped[str] = mapped_column(Text)
    causas_possiveis: Mapped[list] = mapped_column(JSON, default=list)
    lancamentos_bancarios: Mapped[list] = mapped_column(JSON, default=list)  # ids
    lancamentos_financeiros: Mapped[list] = mapped_column(JSON, default=list)  # ids
    justificativa: Mapped[str | None] = mapped_column(Text)
    explicacao_ia: Mapped[str | None] = mapped_column(Text)
    tratado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    tratado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)

    conciliacao: Mapped[Conciliacao] = relationship(back_populates="divergencias")


# --------------------------------------------------------------------------- auditoria
class HistoricoAlteracao(Base):
    __tablename__ = "historico_alteracoes"
    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"))
    usuario_nome: Mapped[str | None] = mapped_column(String(150))
    acao: Mapped[str] = mapped_column(String(60), index=True)
    entidade: Mapped[str] = mapped_column(String(60))
    entidade_id: Mapped[int | None] = mapped_column(Integer)
    detalhes: Mapped[dict] = mapped_column(JSON, default=dict)
    ip: Mapped[str | None] = mapped_column(String(64))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, index=True)


Index("ix_div_conc_tipo", Divergencia.conciliacao_id, Divergencia.tipo)
