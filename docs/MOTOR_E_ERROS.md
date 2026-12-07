# Motor de conciliação e catálogo de divergências

O motor fica em `backend/app/services/motor.py`. Ele recebe os lançamentos do banco e do financeiro de **uma conta**
em **um período** e compara tudo em **centavos** (números inteiros), para não haver erro de arredondamento.

Convenção de sinal: **valor positivo = entrada (crédito)**, **valor negativo = saída (débito)**.

## Etapas (da evidência mais forte para a mais fraca)

| # | Etapa | Regra | Resultado |
|---|---|---|---|
| 1 | Exata | Mesmo valor **e** mesma data **e** identificação compatível: documento igual, histórico semelhante ou valor único no período (não existe outro candidato) | Conciliado automaticamente |
| 2 | Duplicidades | Sobra que repete outro lançamento do **mesmo lado** (mesma data, valor e documento/histórico) | E04 |
| 3 | Provável 1:1 | Valor igual (ou dentro da tolerância de valor) e data dentro da tolerância de dias | E01 (diferença tolerada), E05 ou E06 |
| 4 | Agrupado | 1 movimento do banco = soma de 2 a N lançamentos do financeiro | E08 |
| 5 | Parcelado | 2 a N movimentos do banco (mesma identificação) = 1 lançamento do financeiro | E07 |
| 6 | Mesma operação com valor diferente | Documento igual ou histórico muito semelhante, data dentro da tolerância | E01 ou E07 (parcial) |
| 7 | Sobras do banco | Débito com palavra de tarifa (TARIFA, CESTA, IOF, JUROS, ENCARGO...) | E09 |
| 7 | Sobras do banco | Demais | E02 |
| 7 | Sobras do financeiro | — | E03 |
| 8 | Saldo | Saldo do extrato inconsistente em alguma linha, ou saldo final banco ≠ financeiro | E10 |

**Regra de ouro:** apenas a etapa 1 concilia automaticamente. Tudo que é "provável" vira uma sugestão que o
usuário precisa **aprovar** (ou rejeitar). A IA também não pode aprovar nada.

## Parâmetros (configuráveis por conciliação)

| Parâmetro | Padrão | Efeito |
|---|---|---|
| Tolerância de datas | 3 dias | Diferença máxima de dias para sugerir correspondência provável |
| Tolerância de valor | R$ 0,00 | Diferença de valor aceita na etapa provável (ex.: centavos de arredondamento) |
| Similaridade mínima | 0,55 | Semelhança mínima dos históricos (0 a 1) |
| Limite parcial | 0,90 | Banco ≤ 90% do valor do financeiro (mesma identificação) = pagamento parcial |
| Máx. itens agrupados | 6 | Quantos lançamentos podem compor um pagamento agrupado |
| Palavras de tarifa | lista padrão | Termos que identificam tarifas bancárias |
| Saldos iniciais | do extrato | Se não informados, o saldo inicial vem da linha "SALDO ANTERIOR" do extrato |

A semelhança de históricos ignora acentos, pontuação e palavras genéricas dos bancos (PIX, TED, RECEBIDO,
ENVIADO, BOLETO, PAGTO...), para que "PIX RECEBIDO MARIA SOUZA" seja reconhecido como "Mensalidade Maria Souza".

## Catálogo de divergências

| Código | Nome | Gravidade | Quando aparece |
|---|---|---|---|
| E01 | Valor diferente | Alta (Baixa se dentro da tolerância) | Mesma operação, valores diferentes; inclui natureza invertida (entrada × saída) |
| E02 | Lançamento inexistente no financeiro | Alta | Movimento no banco sem correspondente no financeiro |
| E03 | Lançamento inexistente no banco | Alta | Lançamento no financeiro que não passou pelo banco |
| E04 | Lançamento duplicado | Alta | Lançamento repetido no financeiro ou cobrança em dobro no banco |
| E05 | Data divergente | Baixa | Mesmo valor e identificação, datas diferentes dentro da tolerância |
| E06 | Histórico diferente | Baixa | Mesma data e valor, mas histórico/documento diferentes |
| E07 | Possível pagamento parcial | Média | Banco recebeu/pagou só parte, ou em parcelas |
| E08 | Possível pagamento agrupado | Média | Um movimento do banco cobre vários lançamentos do financeiro |
| E09 | Tarifa bancária não registrada | Média | Tarifa/encargo cobrado pelo banco e não lançado |
| E10 | Divergência de saldo | Alta | Saldo final não fecha, ou o saldo do próprio extrato "pula" (linha faltando no arquivo) |

Para cada divergência o sistema registra: **código** (ex.: `DIV-00001-006`), data, histórico, valor bancário,
valor financeiro, diferença, tipo, gravidade, **origem do problema**, **onde está** (arquivo, linha, coluna e
valores de cada lado), **explicação simples**, **causas possíveis** e **procedimento recomendado**.

### Como a divergência de saldo é explicada

A diferença de saldo é decomposta em: (a) soma das diferenças das divergências de lançamentos, (b) diferença entre
os saldos iniciais e (c) valor **não explicado** por nenhum lançamento, que normalmente indica extrato incompleto.
Nos arquivos de exemplo, os R$ 45,00 não explicados correspondem a uma tarifa que foi debitada no banco mas não veio
no arquivo exportado; o motor detecta isso pelo salto do saldo na linha 11 do extrato.

## Arquivos de exemplo × gabarito

| Tipo | Banco (linha) | Financeiro (linha) | Situação montada |
|---|---|---|---|
| E01 | 10 | 10 | Energia: banco R$ 1.287,45 × financeiro R$ 1.248,90 (mesmo documento) |
| E02 | 12 | — | PIX recebido de João P. Silva não lançado |
| E03 | — | 17 | Manutenção de esteiras lançada e não paga |
| E04 | — | 5 e 6 | Aluguel lançado duas vezes |
| E05 | 14 | 12 | Repasse da Prefeitura: banco 18/11 × financeiro 16/11 |
| E06 | 15 | 14 | Material de limpeza: documento e histórico diferentes |
| E07 | 16 | 15 | Clube parceiro pagou R$ 1.500 de R$ 3.000 |
| E08 | 18 | 18, 19 e 20 | Lote de fornecedores R$ 4.750 = 3 notas |
| E09 | 19 e 20 | — | Tarifa de pacote e IOF |
| E10 | 11 | — | Salto de R$ 45,00 no saldo do extrato |
| E10 | — | — | Saldo final do período não fecha |
