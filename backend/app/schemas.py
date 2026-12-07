"""Esquemas de entrada (validação) da API."""
from datetime import date

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class UsuarioCriar(BaseModel):
    nome: str = Field(min_length=2, max_length=150)
    email: EmailStr
    senha: str = Field(min_length=8, max_length=128)
    perfil: str = "analista"
    empresa_id: int | None = None


class UsuarioAtualizar(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=150)
    perfil: str | None = None
    ativo: bool | None = None
    senha: str | None = Field(default=None, min_length=8, max_length=128)


class TrocarSenha(BaseModel):
    senha_atual: str
    nova_senha: str = Field(min_length=8, max_length=128)


class EmpresaCriar(BaseModel):
    nome: str = Field(min_length=2, max_length=200)
    cnpj: str | None = None

    @field_validator("cnpj")
    @classmethod
    def validar_cnpj(cls, v):
        if v in (None, ""):
            return None
        dig = "".join(c for c in v if c.isdigit())
        if len(dig) != 14 or not _cnpj_valido(dig):
            raise ValueError("CNPJ inválido.")
        return f"{dig[:2]}.{dig[2:5]}.{dig[5:8]}/{dig[8:12]}-{dig[12:]}"


def _cnpj_valido(d: str) -> bool:
    if d == d[0] * 14:
        return False
    for tam in (12, 13):
        pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] if tam == 12 else [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
        soma = sum(int(d[i]) * pesos[i] for i in range(tam))
        dv = 0 if soma % 11 < 2 else 11 - soma % 11
        if int(d[tam]) != dv:
            return False
    return True


class BancoCriar(BaseModel):
    codigo: str = Field(min_length=1, max_length=10)
    nome: str = Field(min_length=2, max_length=150)


class ContaCriar(BaseModel):
    empresa_id: int
    banco_id: int
    agencia: str = Field(min_length=1, max_length=20)
    numero: str = Field(min_length=1, max_length=30)
    descricao: str | None = None


class ModeloCriar(BaseModel):
    nome: str = Field(min_length=2, max_length=150)
    tipo: str
    mapeamento: dict[str, str | None]
    opcoes: dict = {}

    @field_validator("tipo")
    @classmethod
    def validar_tipo(cls, v):
        if v not in ("banco", "financeiro"):
            raise ValueError("Tipo deve ser 'banco' ou 'financeiro'.")
        return v


class ParametrosConciliacao(BaseModel):
    tolerancia_dias: int = Field(default=3, ge=0, le=60)
    tolerancia_valor: float = Field(default=0.0, ge=0, le=100000)
    similaridade_minima: float = Field(default=0.55, gt=0, le=1)
    limite_parcial: float = Field(default=0.90, gt=0, lt=1)
    max_itens_agrupamento: int = Field(default=6, ge=2, le=10)
    palavras_tarifa: list[str] | None = None
    saldo_inicial_banco: float | None = None
    saldo_inicial_financeiro: float | None = None


class ExecutarConciliacao(BaseModel):
    conta_id: int
    periodo_inicio: date
    periodo_fim: date
    parametros: ParametrosConciliacao = ParametrosConciliacao()

    @model_validator(mode="after")
    def validar_periodo(self):
        if self.periodo_fim < self.periodo_inicio:
            raise ValueError("A data final do período deve ser maior ou igual à data inicial.")
        if (self.periodo_fim - self.periodo_inicio).days > 400:
            raise ValueError("O período máximo de uma conciliação é de 400 dias.")
        return self


class AcaoDivergencia(BaseModel):
    justificativa: str | None = Field(default=None, max_length=2000)


class PerguntaIA(BaseModel):
    pergunta: str = Field(min_length=3, max_length=2000)
    divergencia_id: int | None = None
