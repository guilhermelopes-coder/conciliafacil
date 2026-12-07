# Arquitetura

```
conciliafacil/
├── docker-compose.yml        # db (PostgreSQL) + backend (FastAPI) + frontend (Nginx)
├── .env.example              # variáveis de ambiente (copie para .env)
├── backend/
│   ├── app/
│   │   ├── main.py           # aplicação FastAPI, tratamento de erros, criação das tabelas
│   │   ├── config.py         # configurações via variáveis de ambiente
│   │   ├── database.py       # conexão SQLAlchemy
│   │   ├── models.py         # tabelas
│   │   ├── schemas.py        # validação de entrada (Pydantic)
│   │   ├── security.py       # JWT, bcrypt, permissões por perfil
│   │   ├── auditoria.py      # histórico de alterações
│   │   ├── seed.py           # administrador, bancos, dados de demonstração
│   │   ├── routers/          # auth, cadastros, importacao, conciliacoes (inclui divergências e IA), painel
│   │   └── services/
│   │       ├── importador.py     # leitura Excel/CSV com Pandas, mapeamento, normalização, hashes
│   │       ├── motor.py          # MOTOR DE CONCILIAÇÃO
│   │       ├── catalogo_erros.py # textos didáticos E01..E10
│   │       ├── conciliacao.py    # executa o motor e grava resultados
│   │       ├── ia_gemini.py      # integração Gemini (somente leitura)
│   │       └── relatorios.py     # Excel e PDF
│   ├── scripts/gerar_exemplos.py # planilhas de exemplo + gabarito
│   ├── exemplos/                 # arquivos de exemplo gerados
│   └── tests/                    # pytest (motor, importador, API)
├── frontend/
│   └── src/
│       ├── api.ts, auth.tsx, types.ts, format.ts
│       ├── components/ (Layout, ui, Divergencia)
│       └── pages/ (Login, Dashboard, Importar, Conciliacao, Divergencias, Relatorios, Historico, Configuracoes)
└── docs/
```

## Banco de dados

| Tabela | Conteúdo |
|---|---|
| `usuarios` | nome, e-mail, senha (bcrypt), perfil, ativo |
| `empresas` | nome, CNPJ |
| `bancos` | código e nome |
| `contas_bancarias` | empresa, banco, agência, número |
| `modelos_importacao` | mapeamento de colunas e opções de leitura |
| `arquivos_importados` | nome, **hash SHA-256 do arquivo**, tipo, conta, contagens, período, saldos, avisos |
| `lancamentos_bancarios` / `lancamentos_financeiros` | data, histórico, documento, valor, saldo, linha de origem, dados originais, **hash do lançamento** (único por conta) |
| `conciliacoes` | conta, período, parâmetros, resumo, situação (ativa/substituída), resumo da IA |
| `correspondencias` (+ `correspondencia_bancario`, `correspondencia_financeiro`) | pares/grupos encontrados, nível, situação, critérios |
| `divergencias` | código, tipo, gravidade, situação, valores, origem, onde, explicação, procedimento, justificativa, explicação da IA |
| `historico_alteracoes` | auditoria: usuário, ação, entidade, detalhes, IP, data/hora |

As tabelas são criadas automaticamente na inicialização (`create_all`). Para evoluções futuras do esquema em
produção, recomenda-se adotar Alembic para migrações.

## Principais rotas da API (`/docs` para a lista completa)

| Método e rota | Função |
|---|---|
| `POST /api/auth/login` | Login (retorna token) |
| `POST /api/importacao/previa` | Lê o arquivo e sugere o mapeamento |
| `POST /api/importacao` | Importa (409 se o arquivo já foi importado, salvo `forcar=true`) |
| `GET/POST /api/modelos-importacao` | Modelos de importação |
| `POST /api/conciliacoes` | Executa o motor |
| `GET /api/conciliacoes/{id}/correspondencias` | Correspondências exatas e prováveis |
| `POST /api/correspondencias/{id}/aprovar` · `/rejeitar` | Decisão do usuário |
| `GET /api/divergencias` | Lista com filtros (data, banco, tipo, valor, situação, gravidade) |
| `POST /api/divergencias/{id}/resolver` · `/ignorar` · `/aprovar` · `/reabrir` | Ações |
| `POST /api/divergencias/{id}/explicar-ia` | Explicação do Gemini |
| `POST /api/conciliacoes/{id}/resumo-ia` · `/perguntar` | Resumo e perguntas |
| `GET /api/divergencias/exportar` | Excel/CSV |
| `GET /api/relatorios/{id}?formato=xlsx\|pdf` | Relatórios |
| `GET /api/dashboard` · `GET /api/historico` | Painel e auditoria |
