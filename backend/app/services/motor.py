"""Motor de conciliação bancária do ConciliaFácil.

O motor recebe dois DataFrames (banco e financeiro) já normalizados com as colunas
``id, data, descricao, documento, valor`` (e opcionalmente ``saldo`` e ``linha``) e devolve:

* correspondências exatas (conciliadas automaticamente);
* correspondências prováveis (NUNCA conciliadas automaticamente: aguardam aprovação);
* divergências tipificadas (E01..E10) com explicação didática e procedimento.

Ordem das etapas (da evidência mais forte para a mais fraca):

1. Exata ................ mesmo valor, mesma data e identificação (documento ou histórico) compatível.
   Duplicidades ......... cópias repetidas do mesmo lançamento no mesmo lado ..................... → E04
2. Provável 1:1 ......... valor igual (ou dentro da tolerância) e data dentro da tolerância
                          → E01 (diferença tolerada), E05 (data) ou E06 (histórico).
3. Agrupado (1 banco : N financeiro) .................................... → E08
4. Parcelado (N banco : 1 financeiro) ................................... → E07
5. Mesma operação com valor diferente (documento/histórico iguais) ...... → E01 ou E07
6. Sobras: tarifa (E09), inexistente no financeiro (E02) ou no banco (E03).
7. Saldo: saldo final banco × financeiro e consistência do saldo do extrato ............ → E10

Todos os valores são comparados em centavos (inteiros) para evitar erros de arredondamento.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date
from difflib import SequenceMatcher
from itertools import combinations

import pandas as pd

from .catalogo_erros import tipo
from .formatacao import data_br, moeda, normalizar_documento, normalizar_texto, tokens

PALAVRAS_TARIFA_PADRAO = [
    "TARIFA", "TAR ", "TAR.", "CESTA", "PACOTE SERV", "MANUTENCAO CONTA", "IOF", "JUROS", "ENCARGO",
    "ANUIDADE", "CUSTAS", "TAXA", "MENSALIDADE PACOTE", "COMISSAO",
]


@dataclass
class Parametros:
    tolerancia_dias: int = 3
    tolerancia_valor: float = 0.00  # em reais
    similaridade_minima: float = 0.55  # 0..1
    limite_parcial: float = 0.90  # banco <= 90% do financeiro com mesma identificação => parcial
    max_itens_agrupamento: int = 6
    palavras_tarifa: list[str] = field(default_factory=lambda: list(PALAVRAS_TARIFA_PADRAO))
    saldo_inicial_banco: float | None = None
    saldo_inicial_financeiro: float | None = None

    @classmethod
    def de_dict(cls, d: dict | None) -> "Parametros":
        d = dict(d or {})
        validos = {k: v for k, v in d.items() if k in cls.__dataclass_fields__ and v is not None}
        p = cls(**validos)
        if p.tolerancia_dias < 0 or p.tolerancia_valor < 0:
            raise ValueError("As tolerâncias não podem ser negativas.")
        if not 0 < p.similaridade_minima <= 1:
            raise ValueError("A similaridade mínima deve estar entre 0 e 1.")
        return p

    def como_dict(self) -> dict:
        return asdict(self)


@dataclass
class Item:
    id: int
    lado: str  # banco | financeiro
    data: date
    descricao: str
    documento: str | None
    centavos: int
    saldo_centavos: int | None
    linha: int
    desc_norm: str = ""
    doc_norm: str | None = None
    toks: set = field(default_factory=set)

    @property
    def valor(self) -> float:
        return self.centavos / 100

    @property
    def origem_txt(self) -> str:
        return "Extrato bancário" if self.lado == "banco" else "Planilha financeira"


@dataclass
class CorrespondenciaRes:
    nivel: str  # exata | provavel
    bancarios: list[int]
    financeiros: list[int]
    pontuacao: float
    criterios: list[str]
    chave: int = 0  # índice local para ligar divergências

    @property
    def situacao(self) -> str:
        return "conciliada" if self.nivel == "exata" else "pendente"


@dataclass
class DivergenciaRes:
    tipo: str
    tipo_nome: str
    gravidade: str
    data: date | None
    historico: str
    valor_bancario: float | None
    valor_financeiro: float | None
    diferenca: float | None
    origem: str
    onde: str
    explicacao: str
    procedimento: str
    causas_possiveis: list[str]
    lancamentos_bancarios: list[int]
    lancamentos_financeiros: list[int]
    correspondencia_chave: int | None = None


@dataclass
class Resultado:
    correspondencias: list[CorrespondenciaRes]
    divergencias: list[DivergenciaRes]
    resumo: dict


# =========================================================================== utilidades
def similaridade(a: Item, b: Item) -> float:
    """Similaridade de históricos (0..1) combinando palavras em comum e sequência de caracteres."""
    if not a.desc_norm or not b.desc_norm:
        return 0.0
    if a.toks and b.toks:
        inter = len(a.toks & b.toks)
        jacc = inter / len(a.toks | b.toks)
        cobertura = inter / min(len(a.toks), len(b.toks))
    else:
        jacc = cobertura = 0.0
    seq = SequenceMatcher(None, a.desc_norm, b.desc_norm).ratio()
    return round(max(jacc, seq, cobertura * 0.9), 3)


def _doc_rel(a: Item, b: Item) -> str:
    """'igual', 'diferente' ou 'ausente' (quando um dos lados não tem documento)."""
    if not a.doc_norm or not b.doc_norm:
        # documento de um lado pode estar escrito no histórico do outro
        if a.doc_norm and len(a.doc_norm) >= 3 and a.doc_norm in b.desc_norm.replace(" ", ""):
            return "igual"
        if b.doc_norm and len(b.doc_norm) >= 3 and b.doc_norm in a.desc_norm.replace(" ", ""):
            return "igual"
        return "ausente"
    return "igual" if a.doc_norm == b.doc_norm else "diferente"


def _para_itens(df: pd.DataFrame, lado: str) -> list[Item]:
    itens = []
    if df is None or df.empty:
        return itens
    for i, r in enumerate(df.to_dict("records")):
        d = r["data"]
        if isinstance(d, pd.Timestamp):
            d = d.date()
        saldo = r.get("saldo")
        saldo_c = None if saldo is None or pd.isna(saldo) else int(round(float(saldo) * 100))
        desc = "" if r.get("descricao") is None or pd.isna(r.get("descricao")) else str(r["descricao"])
        doc_raw = r.get("documento")
        doc = None if doc_raw is None or (isinstance(doc_raw, float) and pd.isna(doc_raw)) else str(doc_raw)
        it = Item(
            id=int(r["id"]), lado=lado, data=d, descricao=desc, documento=doc,
            centavos=int(round(float(r["valor"]) * 100)), saldo_centavos=saldo_c,
            linha=int(r.get("linha") or i + 2),
        )
        it.desc_norm = normalizar_texto(desc)
        it.doc_norm = normalizar_documento(doc)
        it.toks = tokens(it.desc_norm)
        itens.append(it)
    itens.sort(key=lambda x: (x.data, x.linha, x.id))
    return itens


def _ref(it: Item) -> str:
    doc = f", documento {it.documento}" if it.documento else ""
    return (f"{it.origem_txt}, linha {it.linha}: {data_br(it.data)} — \"{it.descricao}\"{doc} — "
            f"{moeda(it.valor)}")


def _natureza(c: int) -> str:
    return "entrada (crédito)" if c > 0 else "saída (débito)"


# =========================================================================== motor
class MotorConciliacao:
    def __init__(self, parametros: Parametros | None = None):
        self.p = parametros or Parametros()
        self.tol_c = int(round(self.p.tolerancia_valor * 100))

    # ------------------------------------------------------------------ API pública
    def conciliar(self, banco: pd.DataFrame, financeiro: pd.DataFrame) -> Resultado:
        self.banco = _para_itens(banco, "banco")
        self.fin = _para_itens(financeiro, "financeiro")
        self.livre_b = {i.id: i for i in self.banco}
        self.livre_f = {i.id: i for i in self.fin}
        self.corresp: list[CorrespondenciaRes] = []
        self.diverg: list[DivergenciaRes] = []

        self._etapa_exata()
        self._etapa_duplicados()
        self._etapa_provavel_1x1()
        self._etapa_agrupado()
        self._etapa_parcelado()
        self._etapa_valor_diferente()
        self._etapa_sobras()
        self._etapa_saldo()

        return Resultado(self.corresp, self.diverg, self._resumo())

    # ------------------------------------------------------------------ auxiliares
    def _nova_corresp(self, nivel, bancos: list[Item], fins: list[Item], pont, criterios) -> CorrespondenciaRes:
        c = CorrespondenciaRes(nivel, [b.id for b in bancos], [f.id for f in fins], round(pont, 3), criterios,
                               chave=len(self.corresp))
        self.corresp.append(c)
        for b in bancos:
            self.livre_b.pop(b.id, None)
        for f in fins:
            self.livre_f.pop(f.id, None)
        return c

    def _div(self, codigo, *, data, historico, vb, vf, onde, detalhe, bancos, fins, corresp=None,
             gravidade=None, extra_proc=""):
        t = tipo(codigo)
        dif = None
        if vb is not None and vf is not None:
            dif = round(vb - vf, 2)
        elif vb is not None:
            dif = round(vb, 2)
        elif vf is not None:
            dif = round(-vf, 2)
        self.diverg.append(DivergenciaRes(
            tipo=codigo, tipo_nome=t.nome, gravidade=gravidade or t.gravidade, data=data,
            historico=historico[:500], valor_bancario=vb, valor_financeiro=vf, diferenca=dif,
            origem=t.origem, onde=onde, explicacao=f"{t.resumo} {detalhe}".strip(),
            procedimento=(extra_proc + " " + t.procedimento).strip(), causas_possiveis=list(t.causas),
            lancamentos_bancarios=[b.id for b in bancos], lancamentos_financeiros=[f.id for f in fins],
            correspondencia_chave=corresp.chave if corresp else None,
        ))

    def _dias(self, a: Item, b: Item) -> int:
        return abs((a.data - b.data).days)

    # ------------------------------------------------------------------ 1. exata
    def _etapa_exata(self):
        """Exata = mesmo valor + mesma data + identificação compatível.

        Identificação compatível: documento igual, OU histórico semelhante, OU (sem conflito de documento e
        o valor é único dos dois lados dentro da janela de tolerância — não há outro candidato possível).
        """
        tol = self.p.tolerancia_dias
        cont_b: dict[int, int] = {}
        cont_f: dict[int, int] = {}
        for b in self.banco:
            for f in self.fin:
                if b.centavos == f.centavos and abs((b.data - f.data).days) <= tol:
                    cont_b[b.id] = cont_b.get(b.id, 0) + 1
                    cont_f[f.id] = cont_f.get(f.id, 0) + 1
        pares = []
        for b in self.banco:
            for f in self.fin:
                if b.centavos != f.centavos or b.data != f.data:
                    continue
                rel = _doc_rel(b, f)
                if rel == "diferente":
                    continue
                sim = similaridade(b, f)
                if rel == "igual":
                    pares.append((1.0, b, f, "documento igual"))
                elif sim >= self.p.similaridade_minima:
                    pares.append((0.9 + sim / 10, b, f, f"histórico semelhante ({sim:.0%})"))
                elif cont_b.get(b.id) == 1 and cont_f.get(f.id) == 1:
                    pares.append((0.85, b, f, "valor único no período (sem outro candidato)"))
        pares.sort(key=lambda x: (-x[0], x[1].linha, x[2].linha))
        for pont, b, f, motivo in pares:
            if b.id in self.livre_b and f.id in self.livre_f:
                self._nova_corresp("exata", [b], [f], pont, ["valor igual", "data igual", motivo])

    # ------------------------------------------------------------------ 2. provável 1:1
    def _etapa_provavel_1x1(self):
        pares = []
        for b in self.livre_b.values():
            for f in self.livre_f.values():
                dv = abs(b.centavos - f.centavos)
                if dv > self.tol_c or (b.centavos > 0) != (f.centavos > 0):
                    continue
                dias = self._dias(b, f)
                if dias > self.p.tolerancia_dias:
                    continue
                rel = _doc_rel(b, f)
                sim = similaridade(b, f)
                identidade = rel == "igual" or (rel != "diferente" and sim >= self.p.similaridade_minima)
                # pontuação: identidade pesa mais, depois proximidade de data e de valor
                pont = 0.5 + (0.25 if identidade else 0) + 0.15 * (1 - dias / (self.p.tolerancia_dias + 1)) \
                    + 0.1 * sim - (0.05 if dv else 0)
                pares.append((pont, b, f, dv, dias, rel, sim, identidade))
        pares.sort(key=lambda x: (-x[0], x[1].linha, x[2].linha))
        for pont, b, f, dv, dias, rel, sim, ident in pares:
            if b.id not in self.livre_b or f.id not in self.livre_f:
                continue
            crit = []
            crit.append("valor igual" if dv == 0 else f"diferença de valor dentro da tolerância ({moeda(dv / 100)})")
            crit.append("data igual" if dias == 0 else f"datas com {dias} dia(s) de diferença")
            if rel == "igual":
                crit.append("documento igual")
            elif rel == "diferente":
                crit.append("documento diferente")
            crit.append(f"histórico {sim:.0%} semelhante")
            c = self._nova_corresp("provavel", [b], [f], min(pont, 0.99), crit)

            if dv:
                self._div("E01", data=b.data, historico=b.descricao, vb=b.valor, vf=f.valor, bancos=[b], fins=[f],
                          corresp=c, gravidade="baixa",
                          onde=f"Coluna VALOR. {_ref(b)} × {_ref(f)}.",
                          detalhe=(f"A diferença é de {moeda(abs(b.valor - f.valor))}, dentro da tolerância configurada "
                                   f"de {moeda(self.p.tolerancia_valor)}, por isso foi sugerida como correspondência "
                                   f"provável. Aprove se a diferença for aceitável (arredondamento, centavos)."))
            elif dias:
                self._div("E05", data=b.data, historico=b.descricao, vb=b.valor, vf=f.valor, bancos=[b], fins=[f],
                          corresp=c,
                          onde=f"Coluna DATA. Banco: {data_br(b.data)} × Financeiro: {data_br(f.data)} "
                               f"({dias} dia(s) de diferença). {_ref(b)} × {_ref(f)}.",
                          detalhe=(f"O valor de {moeda(b.valor)} é o mesmo nos dois lados, mas o banco registrou em "
                                   f"{data_br(b.data)} e o financeiro em {data_br(f.data)}."
                                   + ("" if ident else " Atenção: o histórico também é diferente.")))
            else:
                self._div("E06", data=b.data, historico=b.descricao, vb=b.valor, vf=f.valor, bancos=[b], fins=[f],
                          corresp=c,
                          onde=(f"Coluna HISTÓRICO/DOCUMENTO. Banco: \"{b.descricao}\""
                                f"{' (doc ' + b.documento + ')' if b.documento else ''} × Financeiro: "
                                f"\"{f.descricao}\"{' (doc ' + f.documento + ')' if f.documento else ''}."),
                          detalhe=(f"Data ({data_br(b.data)}) e valor ({moeda(b.valor)}) são iguais, mas os históricos "
                                   f"têm apenas {sim:.0%} de semelhança"
                                   + (" e os números de documento são diferentes." if rel == "diferente" else ".")))

    # ------------------------------------------------------------------ 3. agrupado (1 banco : N financeiro)
    def _subconjunto_soma(self, alvo: int, candidatos: list[Item], minimo=2) -> list[Item] | None:
        cands = candidatos[:18]
        for n in range(minimo, min(self.p.max_itens_agrupamento, len(cands)) + 1):
            melhor = None
            for combo in combinations(cands, n):
                if abs(sum(c.centavos for c in combo) - alvo) <= self.tol_c:
                    melhor = combo
                    break
            if melhor:
                return list(melhor)
        return None

    def _etapa_agrupado(self):
        for b in sorted(self.livre_b.values(), key=lambda x: -abs(x.centavos)):
            if b.id not in self.livre_b:
                continue
            cands = [f for f in self.livre_f.values()
                     if (f.centavos > 0) == (b.centavos > 0) and abs(f.centavos) < abs(b.centavos)
                     and self._dias(b, f) <= self.p.tolerancia_dias]
            if len(cands) < 2:
                continue
            cands.sort(key=lambda f: (-similaridade(b, f), self._dias(b, f)))
            grupo = self._subconjunto_soma(b.centavos, cands)
            if not grupo:
                continue
            grupo.sort(key=lambda x: (x.data, x.linha))
            soma = sum(f.centavos for f in grupo) / 100
            c = self._nova_corresp("provavel", [b], grupo, 0.7,
                                   [f"soma de {len(grupo)} lançamentos do financeiro = {moeda(soma)}",
                                    f"datas dentro de {self.p.tolerancia_dias} dia(s)"])
            lista = "; ".join(f"linha {f.linha}: {data_br(f.data)} \"{f.descricao}\" {moeda(f.valor)}" for f in grupo)
            self._div("E08", data=b.data, historico=b.descricao, vb=b.valor, vf=soma, bancos=[b], fins=grupo,
                      corresp=c,
                      onde=f"{_ref(b)} corresponde à soma de: {lista}.",
                      detalhe=(f"O banco registrou um único movimento de {moeda(b.valor)} em {data_br(b.data)}, "
                               f"e a soma de {len(grupo)} lançamentos do financeiro dá exatamente {moeda(soma)}."))

    # ------------------------------------------------------------------ 4. parcelado (N banco : 1 financeiro)
    def _etapa_parcelado(self):
        for f in sorted(self.livre_f.values(), key=lambda x: -abs(x.centavos)):
            if f.id not in self.livre_f:
                continue
            cands = [b for b in self.livre_b.values()
                     if (b.centavos > 0) == (f.centavos > 0) and abs(b.centavos) < abs(f.centavos)
                     and abs((b.data - f.data).days) <= max(self.p.tolerancia_dias, 31)
                     and (_doc_rel(b, f) == "igual" or similaridade(b, f) >= self.p.similaridade_minima)]
            if len(cands) < 2:
                continue
            cands.sort(key=lambda b: (b.data, b.linha))
            grupo = self._subconjunto_soma(f.centavos, cands)
            if not grupo:
                continue
            soma = sum(b.centavos for b in grupo) / 100
            c = self._nova_corresp("provavel", grupo, [f], 0.7,
                                   [f"{len(grupo)} movimentos no banco somam {moeda(soma)}", "mesma identificação"])
            lista = "; ".join(f"linha {b.linha}: {data_br(b.data)} {moeda(b.valor)}" for b in grupo)
            self._div("E07", data=f.data, historico=f.descricao, vb=soma, vf=f.valor, bancos=grupo, fins=[f],
                      corresp=c,
                      onde=f"{_ref(f)} foi pago em {len(grupo)} parcelas no banco: {lista}.",
                      detalhe=(f"O financeiro registrou {moeda(f.valor)} de uma só vez, mas no banco o valor entrou/saiu "
                               f"em {len(grupo)} partes que, somadas, dão {moeda(soma)}."))

    # ------------------------------------------------------------------ 5. mesma operação, valor diferente
    def _etapa_valor_diferente(self):
        pares = []
        for b in self.livre_b.values():
            for f in self.livre_f.values():
                if self._dias(b, f) > self.p.tolerancia_dias:
                    continue
                rel = _doc_rel(b, f)
                sim = similaridade(b, f)
                if rel == "diferente":
                    continue
                forte = rel == "igual" or sim >= max(self.p.similaridade_minima, 0.75)
                if not forte:
                    continue
                pont = (0.6 if rel == "igual" else 0.5) + 0.1 * sim - 0.01 * self._dias(b, f)
                pares.append((pont, b, f, rel, sim))
        pares.sort(key=lambda x: (-x[0], x[1].linha, x[2].linha))
        for pont, b, f, rel, sim in pares:
            if b.id not in self.livre_b or f.id not in self.livre_f:
                continue
            ident = "documento igual" if rel == "igual" else f"histórico {sim:.0%} semelhante"
            c = self._nova_corresp("provavel", [b], [f], pont, [ident, "valores diferentes"])
            mesmo_sinal = (b.centavos > 0) == (f.centavos > 0)
            onde = f"Coluna VALOR. {_ref(b)} × {_ref(f)}."
            if not mesmo_sinal:
                self._div("E01", data=b.data, historico=b.descricao, vb=b.valor, vf=f.valor, bancos=[b], fins=[f],
                          corresp=c, onde=onde,
                          detalhe=(f"Além do valor, a NATUREZA está invertida: no banco é uma {_natureza(b.centavos)} e "
                                   f"no financeiro foi lançada como {_natureza(f.centavos)}."),
                          extra_proc="Corrija o tipo do lançamento (entrada/saída) no financeiro.")
            elif abs(b.centavos) < abs(f.centavos) * self.p.limite_parcial:
                pct = abs(b.centavos) / abs(f.centavos)
                self._div("E07", data=b.data, historico=b.descricao, vb=b.valor, vf=f.valor, bancos=[b], fins=[f],
                          corresp=c, onde=onde,
                          detalhe=(f"O banco registrou {moeda(b.valor)}, que é {pct:.0%} do valor de {moeda(f.valor)} "
                                   f"previsto no financeiro. Faltam {moeda(abs(f.valor) - abs(b.valor))}."))
            else:
                self._div("E01", data=b.data, historico=b.descricao, vb=b.valor, vf=f.valor, bancos=[b], fins=[f],
                          corresp=c, onde=onde,
                          detalhe=(f"Banco: {moeda(b.valor)}; financeiro: {moeda(f.valor)}. Diferença de "
                                   f"{moeda(abs(b.valor - f.valor))} "
                                   f"({'banco maior' if abs(b.centavos) > abs(f.centavos) else 'banco menor'})."))

    # ------------------------------------------------------------------ 6. sobras
    def _chave_dup(self, it: Item):
        return (it.data, it.centavos, it.doc_norm or it.desc_norm)

    def _etapa_duplicados(self):
        """Executada logo após a etapa exata: a cópia repetida não pode "roubar" outro lançamento."""
        for lado, livres, todos in (("banco", self.livre_b, self.banco), ("financeiro", self.livre_f, self.fin)):
            vistos: dict = {}
            for it in todos:  # ordem cronológica/linha: a primeira ocorrência é a "original"
                k = self._chave_dup(it)
                if k in vistos and it.id in livres:
                    orig = vistos[k]
                    livres.pop(it.id)
                    bancos, fins = ([orig, it], []) if lado == "banco" else ([], [orig, it])
                    quem = "no extrato do banco" if lado == "banco" else "no financeiro"
                    self._div("E04", data=it.data, historico=it.descricao,
                              vb=it.valor if lado == "banco" else None, vf=it.valor if lado == "financeiro" else None,
                              bancos=bancos, fins=fins,
                              onde=f"Original: {_ref(orig)}. Repetido: {_ref(it)}.",
                              detalhe=(f"O lançamento \"{it.descricao}\" de {moeda(it.valor)} em {data_br(it.data)} "
                                       f"aparece duas vezes {quem} (linhas {orig.linha} e {it.linha}). A primeira "
                                       f"ocorrência foi tratada normalmente; a repetida não tem correspondente."))
                else:
                    vistos.setdefault(k, it)

    def _etapa_sobras(self):
        palavras = [normalizar_texto(p) for p in self.p.palavras_tarifa if p.strip()]
        for b in list(self.livre_b.values()):
            texto = f" {b.desc_norm} "
            eh_tarifa = b.centavos < 0 and any(
                re.search(rf"(^|\s){re.escape(p)}(\s|$)", texto) for p in palavras if p)
            if eh_tarifa:
                self._div("E09", data=b.data, historico=b.descricao, vb=b.valor, vf=None, bancos=[b], fins=[],
                          onde=f"{_ref(b)}. Nenhum lançamento correspondente no financeiro.",
                          detalhe=(f"Em {data_br(b.data)} o banco debitou {moeda(abs(b.valor))} com o histórico "
                                   f"\"{b.descricao}\", que indica tarifa/encargo bancário."))
            else:
                self._div("E02", data=b.data, historico=b.descricao, vb=b.valor, vf=None, bancos=[b], fins=[],
                          onde=f"{_ref(b)}. Nenhum lançamento correspondente no financeiro.",
                          detalhe=(f"Em {data_br(b.data)} houve uma {_natureza(b.centavos)} de {moeda(abs(b.valor))} "
                                   f"no banco (\"{b.descricao}\") que não foi encontrada na planilha financeira, "
                                   f"nem com {self.p.tolerancia_dias} dia(s) de tolerância."))
            self.livre_b.pop(b.id)
        for f in list(self.livre_f.values()):
            self._div("E03", data=f.data, historico=f.descricao, vb=None, vf=f.valor, bancos=[], fins=[f],
                      onde=f"{_ref(f)}. Nenhum movimento correspondente no extrato bancário.",
                      detalhe=(f"O financeiro registrou uma {_natureza(f.centavos)} de {moeda(abs(f.valor))} em "
                               f"{data_br(f.data)} (\"{f.descricao}\"), mas esse valor não passou pela conta "
                               f"bancária no período."))
            self.livre_f.pop(f.id)

    # ------------------------------------------------------------------ 7. saldo
    def _etapa_saldo(self):
        self.saldo_info: dict = {}
        # 7a. consistência do saldo informado no próprio extrato
        anterior = None
        saldo_ini_extrato = None
        for b in self.banco:
            if b.saldo_centavos is None:
                continue
            if anterior is None:
                saldo_ini_extrato = b.saldo_centavos - b.centavos
            else:
                esperado = anterior + b.centavos
                if esperado != b.saldo_centavos:
                    salto = (b.saldo_centavos - esperado) / 100
                    self._div("E10", data=b.data, historico=b.descricao, vb=b.saldo_centavos / 100,
                              vf=esperado / 100, bancos=[b], fins=[],
                              onde=(f"Coluna SALDO do extrato, linha {b.linha} ({data_br(b.data)}): saldo informado "
                                    f"{moeda(b.saldo_centavos / 100)}; saldo calculado (saldo anterior "
                                    f"{moeda(anterior / 100)} + movimento {moeda(b.valor)}) = {moeda(esperado / 100)}."),
                              detalhe=(f"O próprio extrato tem um salto de {moeda(salto)} no saldo. Isso indica que "
                                       f"existe pelo menos um movimento no banco que não veio no arquivo importado "
                                       f"(extrato incompleto) ou que o arquivo foi alterado."))
            anterior = b.saldo_centavos

        ini_b = self.p.saldo_inicial_banco
        if ini_b is None and saldo_ini_extrato is not None:
            ini_b = saldo_ini_extrato / 100
        ini_b = ini_b or 0.0
        ini_f = self.p.saldo_inicial_financeiro if self.p.saldo_inicial_financeiro is not None else ini_b
        soma_b = sum(b.centavos for b in self.banco) / 100
        soma_f = sum(f.centavos for f in self.fin) / 100
        final_b = round(ini_b + soma_b, 2)
        if anterior is not None:  # o saldo final real é o último saldo do extrato
            final_b = anterior / 100
        final_f = round(ini_f + soma_f, 2)
        dif = round(final_b - final_f, 2)
        self.saldo_info = {"saldo_inicial_banco": round(ini_b, 2), "saldo_inicial_financeiro": round(ini_f, 2),
                           "saldo_final_banco": final_b, "saldo_final_financeiro": final_f, "diferenca_saldo": dif}
        if abs(dif) >= 0.01:
            explicado = round(sum((d.diferenca or 0) for d in self.diverg if d.tipo != "E10"), 2)
            dif_inicial = round(ini_b - ini_f, 2)
            nao_explicado = round(dif - explicado, 2)
            partes = [f"Saldo final no banco: {moeda(final_b)}. Saldo final no financeiro: {moeda(final_f)}. "
                      f"Diferença: {moeda(dif)}."]
            partes.append(f"{moeda(explicado)} dessa diferença vêm das divergências de lançamentos desta conciliação.")
            if abs(dif_inicial) >= 0.01:
                partes.append(f"{moeda(dif_inicial)} vêm de saldos iniciais diferentes "
                              f"(banco {moeda(ini_b)} × financeiro {moeda(ini_f)}).")
            if abs(nao_explicado - dif_inicial) >= 0.01:
                partes.append(f"{moeda(nao_explicado - dif_inicial)} não são explicados por nenhum lançamento: "
                              f"verifique se o extrato está completo.")
            self._div("E10", data=self.banco[-1].data if self.banco else None,
                      historico="Saldo final do período", vb=final_b, vf=final_f, bancos=[], fins=[],
                      onde="Saldo final do período (conta inteira). " + " ".join(partes[1:]),
                      detalhe=partes[0])

    # ------------------------------------------------------------------ resumo
    def _resumo(self) -> dict:
        exatas = [c for c in self.corresp if c.nivel == "exata"]
        provaveis = [c for c in self.corresp if c.nivel == "provavel"]
        b_conc = sum(len(c.bancarios) for c in exatas)
        f_conc = sum(len(c.financeiros) for c in exatas)
        total = len(self.banco) + len(self.fin)
        por_tipo: dict[str, int] = {}
        for d in self.diverg:
            por_tipo[d.tipo] = por_tipo.get(d.tipo, 0) + 1
        entradas_b = sum(b.centavos for b in self.banco if b.centavos > 0) / 100
        saidas_b = sum(-b.centavos for b in self.banco if b.centavos < 0) / 100
        entradas_f = sum(f.centavos for f in self.fin if f.centavos > 0) / 100
        saidas_f = sum(-f.centavos for f in self.fin if f.centavos < 0) / 100
        return {
            "total_bancarios": len(self.banco),
            "total_financeiros": len(self.fin),
            "correspondencias_exatas": len(exatas),
            "correspondencias_provaveis": len(provaveis),
            "lancamentos_conciliados": b_conc + f_conc,
            "lancamentos_pendentes": total - b_conc - f_conc,
            "divergencias": len(self.diverg),
            "divergencias_por_tipo": por_tipo,
            "percentual_conciliado": round(100 * (b_conc + f_conc) / total, 1) if total else 0.0,
            "entradas_banco": entradas_b, "saidas_banco": saidas_b,
            "entradas_financeiro": entradas_f, "saidas_financeiro": saidas_f,
            **self.saldo_info,
        }
