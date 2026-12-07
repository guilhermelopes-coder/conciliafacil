"""Leitura de planilhas (Excel/CSV) com Pandas, mapeamento de colunas e normalização.

Fluxo:
1. ``ler_planilha`` lê o arquivo bruto (todas as colunas como texto).
2. ``sugerir_mapeamento`` tenta adivinhar quais colunas são data, histórico, valor etc.
3. ``aplicar_mapeamento`` converte as linhas em lançamentos normalizados
   (data, descricao, documento, valor com sinal, saldo) e devolve os erros por linha.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import pandas as pd

from .formatacao import normalizar_documento, normalizar_texto, sem_acentos

CAMPOS = ["data", "descricao", "documento", "entrada", "saida", "valor", "saldo", "tipo", "conta"]

ROTULOS_CAMPOS = {
    "data": "Data",
    "descricao": "Descrição / histórico",
    "documento": "Número do documento",
    "entrada": "Valor de entrada (crédito)",
    "saida": "Valor de saída (débito)",
    "valor": "Valor total (com sinal)",
    "saldo": "Saldo",
    "tipo": "Tipo (C/D, Receita/Despesa)",
    "conta": "Conta bancária",
}

_PALAVRAS = {
    "data": ["data", "dt", "date", "movimento", "lancamento", "vencimento", "pagamento", "compensacao"],
    "descricao": ["historico", "descricao", "descr", "lancamento", "memo", "complemento", "favorecido", "detalhe"],
    "documento": ["documento", "doc", "num", "numero", "nº", "n doc", "nr", "cheque", "nota", "nf", "referencia"],
    "entrada": ["credito", "entrada", "receita", "recebimento", "creditos", "entradas", "receitas"],
    "saida": ["debito", "saida", "despesa", "pagamento", "debitos", "saidas", "despesas"],
    "valor": ["valor", "montante", "quantia", "amount", "vlr", "total"],
    "saldo": ["saldo", "balance"],
    "tipo": ["tipo", "natureza", "d/c", "c/d", "dc", "cd", "operacao"],
    "conta": ["conta", "cc", "conta corrente", "agencia/conta"],
}

LINHAS_SALDO = ("SALDO ANTERIOR", "SALDO DO DIA", "SALDO FINAL", "SALDO INICIAL", "S A L D O", "SALDO TOTAL",
                "SALDO EM C C", "SALDO BLOQUEADO")

TIPOS_SAIDA_PADRAO = ["D", "DEB", "DEBITO", "DESPESA", "SAIDA", "PAGAR", "PAGAMENTO", "-"]


class ErroImportacao(ValueError):
    pass


@dataclass
class OpcoesLeitura:
    linha_cabecalho: int = 0  # linha (0 = primeira) onde estão os nomes das colunas
    separador: str | None = None  # None = detectar automaticamente
    decimal: str = "auto"  # "," "." ou "auto"
    formato_data: str | None = None  # ex.: "%d/%m/%Y"; None = detectar
    aba: str | None = None
    inverter_sinal: bool = False
    valores_tipo_saida: list[str] = field(default_factory=lambda: list(TIPOS_SAIDA_PADRAO))
    encoding: str | None = None

    @classmethod
    def de_dict(cls, d: dict | None) -> "OpcoesLeitura":
        d = {k: v for k, v in (d or {}).items() if k in cls.__dataclass_fields__ and v is not None and v != ""}
        return cls(**d)


@dataclass
class ResultadoMapeamento:
    lancamentos: pd.DataFrame
    erros: list[dict]
    saldo_inicial: float | None
    saldo_final: float | None
    linhas_lidas: int


# --------------------------------------------------------------------------- leitura
def hash_conteudo(conteudo: bytes) -> str:
    return hashlib.sha256(conteudo).hexdigest()


def _decodificar(conteudo: bytes, encoding: str | None) -> str:
    for enc in ([encoding] if encoding else []) + ["utf-8-sig", "cp1252", "latin-1"]:
        try:
            return conteudo.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    raise ErroImportacao("Não foi possível ler o texto do arquivo (codificação desconhecida).")


def ler_planilha(conteudo: bytes, nome_arquivo: str, opcoes: OpcoesLeitura | None = None) -> pd.DataFrame:
    """Lê CSV, XLSX ou XLS e devolve um DataFrame com todas as células como texto."""
    op = opcoes or OpcoesLeitura()
    nome = nome_arquivo.lower()
    if not conteudo:
        raise ErroImportacao("O arquivo está vazio.")
    try:
        if nome.endswith(".csv") or nome.endswith(".txt"):
            texto = _decodificar(conteudo, op.encoding)
            sep = op.separador
            if not sep:
                amostra = "\n".join(texto.splitlines()[op.linha_cabecalho:op.linha_cabecalho + 20])
                try:
                    sep = csv.Sniffer().sniff(amostra, delimiters=";,\t|").delimiter
                except csv.Error:
                    sep = ";" if amostra.count(";") >= amostra.count(",") else ","
            df = pd.read_csv(io.StringIO(texto), sep=sep, dtype=str, header=op.linha_cabecalho,
                             skip_blank_lines=True, keep_default_na=False, engine="python")
        elif nome.endswith(".xlsx") or nome.endswith(".xlsm"):
            df = pd.read_excel(io.BytesIO(conteudo), sheet_name=op.aba or 0, header=op.linha_cabecalho,
                               dtype=object, engine="openpyxl")
        elif nome.endswith(".xls"):
            df = pd.read_excel(io.BytesIO(conteudo), sheet_name=op.aba or 0, header=op.linha_cabecalho,
                               dtype=object, engine="xlrd")
        else:
            raise ErroImportacao("Formato não suportado. Envie arquivos .xlsx, .xls ou .csv.")
    except ErroImportacao:
        raise
    except Exception as exc:  # noqa: BLE001 - mensagem amigável ao usuário
        raise ErroImportacao(f"Não foi possível ler a planilha: {exc}") from exc

    df.columns = [str(c).strip() if not str(c).startswith("Unnamed") else f"Coluna {i + 1}"
                  for i, c in enumerate(df.columns)]
    df = df.replace("", None).dropna(how="all") if not df.empty else df
    if df.empty:
        raise ErroImportacao("A planilha não possui linhas de dados abaixo do cabeçalho.")
    return df


def listar_abas(conteudo: bytes, nome_arquivo: str) -> list[str]:
    nome = nome_arquivo.lower()
    if nome.endswith((".xlsx", ".xlsm", ".xls")):
        engine = "xlrd" if nome.endswith(".xls") else "openpyxl"
        return list(pd.ExcelFile(io.BytesIO(conteudo), engine=engine).sheet_names)
    return []


def sugerir_mapeamento(colunas: list[str]) -> dict[str, str | None]:
    """Sugere o mapeamento campo → coluna a partir dos nomes das colunas."""
    norm = {c: sem_acentos(str(c)).lower().strip() for c in colunas}
    usado: set[str] = set()
    sugestao: dict[str, str | None] = {}
    ordem = ["saldo", "data", "entrada", "saida", "documento", "tipo", "descricao", "valor", "conta"]
    for campo in ordem:
        melhor, pont_melhor = None, 0
        for col, n in norm.items():
            if col in usado:
                continue
            pont = 0
            for i, p in enumerate(_PALAVRAS[campo]):
                if n == p:
                    pont = max(pont, 100 - i)
                elif re.search(rf"(^|[^a-z]){re.escape(p)}([^a-z]|$)", n):
                    pont = max(pont, 60 - i)
            if pont > pont_melhor:
                melhor, pont_melhor = col, pont
        sugestao[campo] = melhor
        if melhor:
            usado.add(melhor)
    # se existem colunas de entrada/saída, não usar "valor" ao mesmo tempo (e vice-versa)
    if sugestao.get("entrada") and sugestao.get("saida"):
        sugestao["valor"] = None
    return sugestao


# --------------------------------------------------------------------------- conversões
def converter_numero(v, decimal: str = "auto") -> float | None:
    """Converte '1.234,56', '1234.56', '(123,45)', 'R$ -10,00', '150,00 D' em float com sinal."""
    if v is None:
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return None if pd.isna(v) else float(v)
    t = str(v).strip().upper()
    if t in {"", "-", "NAN", "NONE", "NULL"}:
        return None
    negativo = False
    if t.endswith("D") or t.endswith("-"):
        negativo, t = True, t[:-1].strip()
    elif t.endswith("C") or t.endswith("+"):
        t = t[:-1].strip()
    if t.startswith("(") and t.endswith(")"):
        negativo, t = True, t[1:-1]
    t = t.replace("R$", "").replace(" ", "").replace(" ", "")
    if t.startswith("-"):
        negativo, t = not negativo, t[1:]
    if not re.fullmatch(r"[\d.,]+", t):
        raise ValueError(f"valor inválido: '{v}'")
    dec = decimal
    if dec == "auto":
        if "," in t and "." in t:
            dec = "," if t.rfind(",") > t.rfind(".") else "."
        elif "," in t:
            dec = ","
        elif t.count(".") == 1 and len(t.split(".")[1]) != 3:
            dec = "."
        elif t.count(".") >= 1 and all(len(p) == 3 for p in t.split(".")[1:]):
            dec = ","  # 1.234 => milhar
        else:
            dec = "."
    if dec == ",":
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", "")
    n = float(t)
    return -n if negativo else n


def converter_data(v, formato: str | None = None) -> date | None:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return None if pd.isna(v) else v.date()
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, (int, float)) and 20000 < float(v) < 80000:  # número serial do Excel
        return date(1899, 12, 30) + timedelta(days=int(v))
    t = str(v).strip()
    if not t or t.lower() in {"nan", "nat", "none"}:
        return None
    if formato:
        return datetime.strptime(t, formato).date()
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d",
                "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(t, fmt).date()
        except ValueError:
            continue
    if re.fullmatch(r"\d{5}(\.0)?", t):
        return date(1899, 12, 30) + timedelta(days=int(float(t)))
    raise ValueError(f"data inválida: '{v}'")


# --------------------------------------------------------------------------- mapeamento
def aplicar_mapeamento(df: pd.DataFrame, mapeamento: dict, opcoes: OpcoesLeitura | None = None
                       ) -> ResultadoMapeamento:
    op = opcoes or OpcoesLeitura()
    mp = {k: v for k, v in (mapeamento or {}).items() if v}
    faltando = [c for c in mp.values() if c not in df.columns]
    if faltando:
        raise ErroImportacao(f"Colunas não encontradas na planilha: {', '.join(faltando)}.")
    if "data" not in mp:
        raise ErroImportacao("Informe qual coluna contém a DATA.")
    if not ("valor" in mp or "entrada" in mp or "saida" in mp):
        raise ErroImportacao("Informe a coluna de VALOR, ou as colunas de ENTRADA e/ou SAÍDA.")

    tipos_saida = {normalizar_texto(t) or t for t in op.valores_tipo_saida}
    linhas, erros = [], []
    saldo_inicial = None
    ultimo_saldo = None
    primeira_linha_excel = op.linha_cabecalho + 2  # +1 cabeçalho, +1 base 1

    for pos, (idx, r) in enumerate(df.iterrows()):
        linha = primeira_linha_excel + (int(idx) if isinstance(idx, (int,)) or str(idx).isdigit() else pos)
        desc = r.get(mp["descricao"]) if "descricao" in mp else ""
        desc = "" if desc is None or (isinstance(desc, float) and pd.isna(desc)) else str(desc).strip()
        desc_up = normalizar_texto(desc)
        bruto = {str(k): (None if (isinstance(v, float) and pd.isna(v)) else str(v)) for k, v in r.items()}
        try:
            saldo = converter_numero(r.get(mp["saldo"]), op.decimal) if "saldo" in mp else None
            # linhas de saldo do extrato não são lançamentos
            if any(desc_up.startswith(normalizar_texto(s)) for s in LINHAS_SALDO):
                if saldo is not None:
                    if "ANTERIOR" in desc_up or "INICIAL" in desc_up:
                        saldo_inicial = saldo
                    ultimo_saldo = saldo
                continue
            data = converter_data(r.get(mp["data"]), op.formato_data)
            if "valor" in mp:
                valor = converter_numero(r.get(mp["valor"]), op.decimal)
            else:
                ent = converter_numero(r.get(mp["entrada"]), op.decimal) if "entrada" in mp else None
                sai = converter_numero(r.get(mp["saida"]), op.decimal) if "saida" in mp else None
                valor = None if ent is None and sai is None else abs(ent or 0) - abs(sai or 0)
            if data is None and valor is None:
                continue  # linha em branco / rodapé
            if data is None:
                raise ValueError("data em branco")
            if valor is None:
                raise ValueError("valor em branco")
            if "tipo" in mp:
                t = normalizar_texto(str(r.get(mp["tipo"]) or "")) or str(r.get(mp["tipo"]) or "").strip()
                if t in tipos_saida or any(t.startswith(x) for x in tipos_saida if len(x) > 2):
                    valor = -abs(valor)
                elif t:
                    valor = abs(valor)
            if op.inverter_sinal:
                valor = -valor
            if valor == 0:
                raise ValueError("valor zerado")
        except ValueError as exc:
            erros.append({"linha": linha, "erro": str(exc), "dados": bruto})
            continue
        doc = r.get(mp["documento"]) if "documento" in mp else None
        doc = None if doc is None or (isinstance(doc, float) and pd.isna(doc)) else str(doc).strip()
        if doc and re.fullmatch(r"\d+\.0", doc):
            doc = doc[:-2]
        conta = str(r.get(mp["conta"])).strip() if "conta" in mp and r.get(mp["conta"]) is not None else None
        if saldo is not None:
            ultimo_saldo = saldo
        linhas.append({"linha": linha, "data": data, "descricao": desc, "documento": doc or None,
                       "valor": round(valor, 2), "saldo": saldo, "conta": conta, "dados_originais": bruto})

    out = pd.DataFrame(linhas, columns=["linha", "data", "descricao", "documento", "valor", "saldo", "conta",
                                        "dados_originais"])
    if saldo_inicial is None and not out.empty and out["saldo"].notna().any():
        primeiro = out[out["saldo"].notna()].iloc[0]
        saldo_inicial = round(float(primeiro["saldo"]) - float(primeiro["valor"]), 2)
    return ResultadoMapeamento(out, erros, saldo_inicial, ultimo_saldo, len(df))


def hashes_lancamentos(df: pd.DataFrame, conta_id: int) -> list[str]:
    """Hash estável de cada lançamento. Lançamentos idênticos no mesmo arquivo recebem um índice de
    ocorrência, para que duplicidades reais do arquivo sejam mantidas (e apontadas pelo motor), mas a
    reimportação do mesmo período não crie cópias."""
    vistos: dict[str, int] = {}
    hashes = []
    for r in df.itertuples():
        base = "|".join([str(conta_id), r.data.isoformat(), f"{r.valor:.2f}",
                         normalizar_documento(r.documento) or "", normalizar_texto(r.descricao)])
        n = vistos.get(base, 0)
        vistos[base] = n + 1
        hashes.append(hashlib.sha256(f"{base}|{n}".encode()).hexdigest())
    return hashes
