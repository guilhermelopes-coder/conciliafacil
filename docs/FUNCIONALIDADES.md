# Guia de funcionalidades

## Perfis de acesso

| Perfil | Pode |
|---|---|
| Administrador | Tudo: usuários, empresas, contas, bancos, excluir importações, além do que o analista faz |
| Analista | Importar planilhas, executar conciliações, aprovar/rejeitar, resolver e ignorar divergências |
| Consulta | Somente visualizar telas, relatórios e histórico |

## 1. Dashboard
Indicadores da conciliação selecionada (por padrão, a mais recente): total de lançamentos bancários e financeiros,
quantidade conciliada, pendente e de erros, saldo bancário, saldo financeiro, diferença entre saldos, percentual de
conciliação, erros em aberto por gravidade, gráfico de entradas e saídas por dia (banco ou financeiro) e
divergências por tipo (com atalho para a lista filtrada).

## 2. Importar planilhas
1. Escolha **Extrato bancário** ou **Planilha financeira**, a **conta bancária** e, se quiser, um **modelo de importação**.
2. Selecione o arquivo (.xlsx, .xls ou .csv). O sistema mostra uma prévia e **sugere o mapeamento** das colunas.
3. Ajuste o mapeamento: Data (obrigatória), Descrição/histórico, Número do documento, Valor de entrada, Valor de
   saída, Valor total (com sinal), Saldo, Tipo (C/D) e Conta. Use *Valor total* **ou** *Entrada/Saída*.
4. Opções: linha do cabeçalho, aba do Excel, separador do CSV, separador decimal, formato da data e inversão de sinal.
5. **Salvar modelo**: guarda o mapeamento e as opções para reutilizar nos próximos meses.
6. **Importar lançamentos**: o resultado mostra quantos foram importados, quantos já existiam e as linhas com erro
   (com o número da linha e o motivo).

Proteções contra duplicidade:
- **Arquivo repetido**: se o mesmo arquivo já foi importado na conta, o sistema avisa e só importa com sua confirmação.
- **Lançamento repetido**: lançamentos já existentes de importações anteriores são ignorados automaticamente.
- **Repetição dentro do arquivo**: é mantida e sinalizada, pois pode ser uma duplicidade real (o motor gera E04).

Linhas de saldo do extrato ("SALDO ANTERIOR", "SALDO DO DIA"...) não viram lançamentos; o saldo anterior é usado
como saldo inicial da conciliação.

## 3. Conciliação bancária
Informe conta, período e tolerâncias e clique em **Conciliar**. Cada execução fica registrada; executar de novo o
mesmo período mantém a anterior no histórico como "substituída" (as importações mensais nunca apagam o histórico).

Abas do resultado:
- **Prováveis**: sugestões lado a lado (banco × financeiro) com critérios, confiança e tipo de divergência.
  Botões **Aprovar conciliação** e **Rejeitar**. Nada é conciliado sem sua aprovação.
- **Exatas**: correspondências conciliadas automaticamente.
- **Não conciliados**: lançamentos sem nenhum par.
- **Resumo e perguntas (IA)**: resumo executivo e chat para perguntar sobre as divergências.

## 4. Divergências
Tabela com filtros de **data**, **banco**, **tipo de erro**, **valor** (mínimo/máximo), **situação**, **gravidade**,
conciliação e busca por texto. Em cada linha:
- **Entender erro**: abre os dois lançamentos lado a lado, os valores e a diferença, *onde está a divergência*
  (arquivo, linha e coluna), a explicação simples, a origem, as causas possíveis, o procedimento recomendado e o botão
  para pedir a explicação da IA.
- **Visualizar lançamento bancário / financeiro**: mostra o lançamento e os dados originais da linha da planilha.
- **Aprovar conciliação** (quando há uma correspondência sugerida), **Marcar como resolvido**,
  **Ignorar com justificativa** (obrigatória, mínimo 10 caracteres) e **Reabrir**.
- **Exportar divergências** em Excel ou CSV, respeitando os filtros.

Todas as ações ficam registradas no histórico.

## 5. Relatórios
Para cada conciliação, gera **Excel** (uma aba por seção) ou **PDF** com: resumo geral, lançamentos conciliados,
pendentes, divergências, diferenças de valores, tarifas não identificadas e duplicidades. Pode incluir todas as
divergências, só as pendentes ou só as tratadas. O PDF inclui o resumo da IA quando ele já foi gerado.

## 6. Histórico
Trilha de auditoria com data/hora, usuário, ação, detalhes e IP: logins, importações, conciliações, aprovações,
rejeições, resoluções, justificativas, consultas à IA, exportações e alterações de cadastro.

## 7. Configurações
- **Empresas e contas**: cadastro de empresas (CNPJ validado), bancos e contas bancárias.
- **Usuários e permissões**: criar usuários, mudar perfil, ativar/desativar.
- **Modelos de importação**: lista e exclusão dos modelos salvos.
- **Parâmetros de conciliação**: valores padrão de tolerâncias; status da IA.
- **Minha conta**: troca de senha.

## Inteligência artificial (Gemini)
Configure `GEMINI_API_KEY` no `.env` do servidor (modelo em `GEMINI_MODEL`, padrão `gemini-3.6-flash`). A IA:
explica por que um lançamento não foi conciliado e onde está a divergência, em linguagem para quem não é contador;
sugere como resolver e possíveis causas; gera o resumo da conciliação; responde perguntas.

Limites: a IA recebe apenas os dados da conciliação, **não tem nenhuma função que altere valores, exclua
lançamentos ou confirme conciliações**, e é instruída a orientar o usuário a usar os botões do sistema.
Sem chave configurada, o sistema mostra as explicações geradas pelo próprio motor.
