"""Funções de formatação no padrão brasileiro e normalização de textos."""
import re
import unicodedata
from datetime import date


def moeda(valor: float | int | None) -> str:
    if valor is None:
        return "—"
    negativo = valor < 0
    texto = f"{abs(float(valor)):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-R$ {texto}" if negativo else f"R$ {texto}"


def data_br(d: date | None) -> str:
    return d.strftime("%d/%m/%Y") if d else "—"


def sem_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


_STOP = {"DE", "DA", "DO", "DAS", "DOS", "E", "A", "O", "REF", "REFERENTE", "PGTO", "PAGTO", "PAG", "PAGAMENTO",
         "LTDA", "ME", "SA", "S", "EIRELI", "NF", "NFE", "DOC", "N", "NO", "NUM", "AO", "EM", "PARA", "P",
         # palavras genéricas usadas pelos bancos, que não ajudam a identificar a operação
         "PIX", "RECEBIDO", "RECEB", "REC", "ENVIADO", "ENV", "TED", "TRANSF", "TRANSFERENCIA", "CRED", "DEB",
         "CREDITO", "DEBITO", "BOLETO", "COMPRA", "CARTAO", "DEP", "DEPOSITO", "CX", "ELETR", "INTERNET", "SISPAG"}


def normalizar_texto(texto: str | None) -> str:
    if not texto:
        return ""
    t = sem_acentos(str(texto)).upper()
    t = re.sub(r"[^A-Z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def tokens(texto_normalizado: str) -> set[str]:
    return {t for t in texto_normalizado.split() if t not in _STOP and len(t) > 1}


def normalizar_documento(doc) -> str | None:
    if doc is None:
        return None
    t = str(doc).strip()
    if t.lower() in {"", "nan", "none", "nat", "-"}:
        return None
    if re.fullmatch(r"\d+\.0", t):  # números lidos do Excel como float
        t = t[:-2]
    t = re.sub(r"[^A-Za-z0-9]", "", sem_acentos(t)).upper().lstrip("0")
    return t or None
