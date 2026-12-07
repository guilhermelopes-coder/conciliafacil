"""Catálogo dos tipos de divergência com textos didáticos.

Cada tipo possui: nome, gravidade padrão, origem provável, causas comuns e procedimento
recomendado. O motor completa os textos com os dados do lançamento (datas, valores,
históricos) para que a explicação fique concreta e fácil de entender.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class TipoErro:
    codigo: str
    nome: str
    gravidade: str  # alta | media | baixa
    origem: str
    resumo: str  # explicação geral, em linguagem simples
    procedimento: str
    causas: list[str] = field(default_factory=list)


CATALOGO: dict[str, TipoErro] = {
    "E01": TipoErro(
        "E01", "Valor diferente", "alta",
        "Digitação no financeiro, juros/multa/desconto não lançados ou tarifa descontada do valor",
        "O banco e o financeiro registraram a mesma operação, mas com valores diferentes.",
        "1) Abra o comprovante (boleto, nota ou recibo) e confira o valor correto. "
        "2) Se o banco estiver certo, corrija o valor no financeiro ou lance a diferença como juros, multa, "
        "desconto ou tarifa. 3) Se o banco estiver errado, entre em contato com o gerente e peça o estorno.",
        ["Erro de digitação no sistema financeiro", "Juros ou multa por atraso pagos e não lançados",
         "Desconto concedido no pagamento", "Tarifa descontada junto com o pagamento"],
    ),
    "E02": TipoErro(
        "E02", "Lançamento inexistente no financeiro", "alta",
        "Movimento ocorreu no banco e não foi registrado no sistema financeiro",
        "O dinheiro entrou ou saiu da conta bancária, mas ninguém registrou essa operação no financeiro.",
        "1) Identifique a operação pelo histórico e pela data no extrato. 2) Procure o documento que "
        "originou a operação (nota, contrato, comprovante). 3) Lance a operação no financeiro com a mesma "
        "data e o mesmo valor do banco. 4) Se não reconhecer a operação, contate o banco imediatamente.",
        ["Esquecimento de lançamento", "Débito automático não previsto", "Recebimento por PIX não identificado",
         "Operação não autorizada (verificar com o banco)"],
    ),
    "E03": TipoErro(
        "E03", "Lançamento inexistente no banco", "alta",
        "Registrado no financeiro, mas não aparece no extrato bancário",
        "O financeiro registrou uma entrada ou saída que não aconteceu (ainda) na conta bancária.",
        "1) Verifique se o pagamento/recebimento realmente foi feito (comprovante, agendamento). "
        "2) Se foi agendado para outra data, ajuste a data no financeiro. 3) Se não foi feito, estorne ou "
        "cancele o lançamento no financeiro. 4) Confira se não foi lançado na conta bancária errada.",
        ["Pagamento agendado e ainda não compensado", "Cheque não compensado",
         "Lançamento feito na conta bancária errada", "Lançamento previsto que não se concretizou"],
    ),
    "E04": TipoErro(
        "E04", "Lançamento duplicado", "alta",
        "O mesmo lançamento aparece mais de uma vez",
        "A mesma operação foi registrada duas (ou mais) vezes, com a mesma data, valor e identificação.",
        "1) Compare os lançamentos repetidos (data, valor, documento). 2) Se for duplicidade no financeiro, "
        "exclua ou estorne a cópia extra. 3) Se for duplicidade no banco (cobrança em dobro), peça ao "
        "banco o estorno do valor cobrado a mais.",
        ["Importação ou digitação repetida no financeiro", "Cobrança em duplicidade pelo banco",
         "Boleto pago duas vezes"],
    ),
    "E05": TipoErro(
        "E05", "Data divergente", "baixa",
        "Diferença entre data de vencimento/emissão e data de compensação bancária",
        "O valor e a identificação conferem, mas a data registrada no financeiro é diferente da data do banco.",
        "1) Confirme a data real no extrato bancário. 2) Ajuste a data do lançamento no financeiro para a "
        "data de compensação, se a política da empresa exigir. 3) Aprove a conciliação se a diferença for "
        "apenas de compensação (D+1, D+2).",
        ["Compensação bancária em dia útil seguinte", "Lançamento feito pela data de vencimento",
         "Final de semana ou feriado"],
    ),
    "E06": TipoErro(
        "E06", "Histórico diferente", "baixa",
        "Descrição ou número de documento registrados de forma diferente nos dois lados",
        "Data e valor batem, mas a descrição (histórico) ou o número do documento são bem diferentes, "
        "então o sistema não tem certeza de que é a mesma operação.",
        "1) Confira se a operação é realmente a mesma (comprovante). 2) Se for, aprove a conciliação e, se "
        "possível, padronize o histórico no financeiro. 3) Se não for, rejeite e trate cada lado separadamente.",
        ["Banco usa abreviações próprias", "Histórico genérico no financeiro",
         "Número de documento digitado diferente"],
    ),
    "E07": TipoErro(
        "E07", "Possível pagamento parcial", "media",
        "Pagamento/recebimento feito em parte ou em parcelas",
        "O valor que passou pelo banco é apenas uma parte do valor registrado no financeiro "
        "(ou o valor do financeiro foi pago em várias parcelas no banco).",
        "1) Confirme com o cliente/fornecedor se o pagamento foi parcial. 2) No financeiro, baixe apenas o "
        "valor efetivamente pago e mantenha o saldo restante em aberto. 3) Se foi parcelado, registre cada "
        "parcela separadamente.",
        ["Cliente pagou apenas parte da fatura", "Acordo de parcelamento",
         "Retenção de impostos no pagamento"],
    ),
    "E08": TipoErro(
        "E08", "Possível pagamento agrupado", "media",
        "Um único movimento bancário corresponde a vários lançamentos do financeiro",
        "Um único valor no banco é a soma de vários lançamentos do financeiro (por exemplo, um pagamento "
        "em lote de várias notas).",
        "1) Confira o detalhamento do lote (borderô, relatório do banco ou comprovante). 2) Se a soma "
        "corresponder, aprove a conciliação agrupada. 3) Se não corresponder, rejeite e verifique item a item.",
        ["Pagamento em lote de fornecedores", "Cliente pagou várias faturas em um único depósito",
         "Repasse de cartão/adquirente agrupado"],
    ),
    "E09": TipoErro(
        "E09", "Tarifa bancária não registrada", "media",
        "Tarifa, juros, IOF ou encargo cobrado pelo banco e não lançado no financeiro",
        "O banco cobrou uma tarifa (ou encargo) que não foi registrada como despesa no financeiro.",
        "1) Confirme a tarifa na tabela de tarifas do banco ou no contrato. 2) Lance a despesa bancária no "
        "financeiro com a mesma data e valor. 3) Se a cobrança for indevida, peça o estorno ao banco.",
        ["Tarifa mensal de manutenção/cesta", "Tarifa de TED, DOC, PIX ou boleto", "IOF ou juros de cheque especial"],
    ),
    "E10": TipoErro(
        "E10", "Divergência de saldo", "alta",
        "Os saldos do banco e do financeiro não fecham",
        "O saldo final da conta no banco é diferente do saldo final calculado no financeiro.",
        "1) Resolva primeiro as demais divergências desta conciliação: elas explicam a maior parte da "
        "diferença. 2) Confira se o saldo inicial do financeiro é igual ao saldo do extrato no início do "
        "período. 3) Se o próprio extrato apresentar saldo inconsistente, solicite ao banco o extrato completo.",
        ["Lançamentos pendentes de um dos lados", "Saldo inicial diferente",
         "Extrato incompleto ou exportado parcialmente"],
    ),
}


def tipo(codigo: str) -> TipoErro:
    return CATALOGO[codigo]
