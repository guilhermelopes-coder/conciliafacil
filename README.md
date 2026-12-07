# ConciliaFácil – Inteligência em Conciliação Bancária

Aplicação web de **conciliação bancária automatizada**. Importa extratos bancários e planilhas financeiras
(Excel ou CSV), compara os lançamentos, encontra as divergências e **explica cada erro em linguagem simples**,
com o lançamento de cada lado, onde está a diferença e o procedimento para corrigir.

| Camada | Tecnologia |
|---|---|
| Frontend | React 19 + TypeScript + Tailwind CSS 4 (Vite) |
| Backend | Python 3.13 + FastAPI + Pandas |
| Banco de dados | PostgreSQL 16 |
| IA | Google Gemini (pelo backend; chave em variável de ambiente) |
| Relatórios | Excel (openpyxl) e PDF (ReportLab) |

## Principais recursos

- Importação de `.xlsx`, `.xls` e `.csv`, com **mapeamento de colunas** (data, histórico, documento, entrada,
  saída, valor total, saldo, tipo C/D, conta) e **modelos de importação** reutilizáveis.
- Alerta de **arquivo já importado** e bloqueio de **lançamentos repetidos** entre importações.
- **Motor de conciliação** com três níveis: correspondência **exata** (conciliada automaticamente),
  **provável** (só concilia com aprovação do usuário) e **não conciliado**.
- Tolerâncias configuráveis de **datas** e **valores**.
- **10 tipos de divergência** (E01 a E10) com código, gravidade, origem, explicação e procedimento.
- Integração com **Gemini** para explicar divergências, gerar resumo e responder perguntas. A IA não altera dados.
- **Dashboard**, tela de **divergências** com filtros e ações, **relatórios** Excel/PDF e **histórico de auditoria**.
- **Login** com perfis **Administrador**, **Analista** e **Consulta**.
- Interface responsiva (computador, tablet e celular).

Documentação detalhada:

- [docs/FUNCIONALIDADES.md](docs/FUNCIONALIDADES.md): guia de uso de cada tela.
- [docs/MOTOR_E_ERROS.md](docs/MOTOR_E_ERROS.md): como o motor decide e o catálogo de erros.
- [docs/ARQUITETURA.md](docs/ARQUITETURA.md): estrutura do código, banco de dados e API.

---

## Instalação com Docker (recomendado)

Pré-requisitos: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/Mac) ou Docker + Docker Compose (Linux).

```bash
git clone https://github.com/guilhermelopes-coder/conciliafacil.git
cd conciliafacil
cp .env.example .env        # no Windows: copy .env.example .env
# edite o .env: troque JWT_SECRET e ADMIN_SENHA e, se quiser IA, preencha GEMINI_API_KEY
docker compose up -d --build
```

Acesse **http://localhost:8080** e entre com o e-mail e a senha definidos em `ADMIN_EMAIL` / `ADMIN_SENHA`
(padrão: `admin@conciliafacil.com.br` / `Admin@123`). **Troque a senha** em Configurações → Minha conta.

A documentação interativa da API fica em http://localhost:8080/docs.

Para parar: `docker compose down` (os dados continuam no volume `dados_postgres`).

## Instalação para desenvolvimento (sem Docker)

Pré-requisitos: Python 3.12+, Node.js 20+ e PostgreSQL 14+.

```bash
# 1) Banco de dados
createuser -P concilia            # senha: concilia
createdb -O concilia conciliafacil

# 2) Backend
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env            # ajuste DATABASE_URL para localhost
uvicorn app.main:app --reload --port 8000

# 3) Frontend (outro terminal)
cd frontend
npm install
npm run dev                         # http://localhost:5173 (encaminha /api para a porta 8000)
```

As tabelas são criadas automaticamente no primeiro início, junto com o administrador, a lista de bancos
brasileiros e (com `DADOS_DEMO=1`) uma empresa e conta de demonstração.

## Experimente com os arquivos de exemplo

A pasta [`backend/exemplos/`](backend/exemplos) contém um **extrato bancário** (`extrato_banco_2026-11.csv`) e uma
**planilha financeira** (`financeiro_2026-11.xlsx`) de novembro/2026, feitos para conter **todos os 10 tipos de
divergência**. O arquivo `gabarito_2026-11.json` lista as divergências esperadas.

1. Entre no sistema e vá em **Importar planilhas**.
2. Escolha **Extrato bancário**, selecione `extrato_banco_2026-11.csv` e clique em **Importar lançamentos**
   (as colunas são reconhecidas automaticamente).
3. Escolha **Planilha financeira**, selecione `financeiro_2026-11.xlsx` e importe.
4. Em **Conciliação bancária**, informe o período **01/11/2026 a 30/11/2026** e clique em **Conciliar**.
5. Veja as divergências, clique em **Entender erro** e aprove/rejeite as correspondências prováveis.

Para gerar os exemplos novamente: `python backend/scripts/gerar_exemplos.py`.

## Testes automatizados

```bash
cd backend
pytest                    # usa SQLite em memória
TEST_DATABASE_URL=postgresql+psycopg://concilia:concilia@localhost:5432/cf_teste pytest   # em PostgreSQL
```

Os testes conferem que o motor encontra exatamente as divergências do gabarito, a leitura de números e datas no
padrão brasileiro, e o fluxo completo da API (login, importação, alerta de arquivo repetido, conciliação, filtros,
aprovação, justificativa obrigatória, relatórios, auditoria e permissões).

## Segurança

- Senhas com bcrypt; login com token JWT (expira em 8 horas por padrão).
- Permissões verificadas no backend em todas as rotas.
- A chave do Gemini fica apenas no `.env` do servidor e nunca é enviada ao navegador.
- Todas as alterações (importações, conciliações, aprovações, justificativas, relatórios, logins) ficam no
  histórico de auditoria, com usuário, data/hora e IP.
- Em produção: use HTTPS, troque `JWT_SECRET`, `ADMIN_SENHA` e `POSTGRES_PASSWORD`, e faça backup do volume do banco.
