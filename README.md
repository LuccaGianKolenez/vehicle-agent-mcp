# Vehicle Agent MCP

Sistema de busca de automóveis via **Model Context Protocol (MCP)**, com servidor/cliente STDIO, seed de dados realista e agente conversacional no terminal. Pensado para avaliação técnica e para servir de base para agentes MCP mais elaborados.

## Visão rápida
- Consulta veículos em SQLite via tool MCP (`search_vehicles`) – o CLI nunca acessa o banco diretamente.
- Seed determinístico com **100+ veículos** realistas (Faker + regras de mercado).
- Parser de filtros em linguagem natural com fallback heurístico de LLM offline.
- Fluxo testado ponta a ponta (seed, busca e diálogo do agente).
- Stack mínima e sem dependências externas obrigatórias.

## Tecnologias principais
- **Python 3.10+**
- **MCP SDK** (`mcp[cli]`) para server/client STDIO
- **SQLAlchemy 2.x** para ORM e schema
- **Pydantic 2** + **pydantic-settings** para validação e configurações
- **Faker** para geração de dados
- **Rich** para UX no terminal
- **Pytest / pytest-asyncio** para testes

## Estrutura de pastas
```
Vehicle-Agent-MCP/
  src/
    cli/           # agente conversacional de terminal
    db/            # engine, sessão e seed do SQLite
    domain/        # enums, esquemas Pydantic e modelos SQLAlchemy
    llm/           # interface de LLM + providers (offline/HTTP/OpenAI compat)
    mcp_server/    # servidor MCP expondo a tool search_vehicles
    mcp_client/    # client que inicia o server via STDIO
  tests/           # cenários cobrindo seed, filtros e diálogo
  data/            # banco SQLite gerado pelo seed
```

## Pré-requisitos
- Python **3.10+**
- **Poetry** (recomendado) ou `venv` + `pip`
- Acesso a shell capaz de compilar dependências nativas (padrão em Linux/macOS)

## Passo a passo: do zero até rodar
### Opção 1 (recomendada): Docker com Postgres
1) Clone o repositório e entre na pasta:
```bash
git clone https://github.com/LuccaGianKolenez/Vehicle-Agent-MCP.git
cd Vehicle-Agent-MCP
```
2) Copie o `.env` de exemplo. A URL de Postgres para o serviço `db` já vem pronta em `DB_URL_DOCKER` (ela tem prioridade sobre `DB_URL_LOCAL`, então o container sempre usará Postgres):

```bash
cp .env.example .env
```
3) Suba tudo (API + Postgres + seed automático):
 ```bash
  docker compose up --build
  ```
4) Verifique se está saudável e testável:
  ```bash
  docker compose ps
  curl http://localhost:${API_PORT:-8000}/health
  ```
5) Abra a documentação interativa (Swagger UI) para testar as rotas sem sair do navegador:
   ```bash
   open http://localhost:${API_PORT:-8000}/docs  # macOS
   # ou
   xdg-open http://localhost:${API_PORT:-8000}/docs  # Linux
   ```
   (se preferir, a especificação JSON fica em `/openapi.json`).

6) Faça uma busca de exemplo via REST:
  ```bash
  curl -X POST "http://localhost:${API_PORT:-8000}/search" \
    -H "Content-Type: application/json" \
    -d '{"brand": "Honda", "price_max": 120000}'
  ```
7) Precisa resetar? Pare e remova o volume de dados:
  ```bash
  docker compose down -v
  ```

### Opção 2: Ambiente local (sem Docker)
1) Clone o repositório e entre na pasta:
```bash
git clone https://github.com/LuccaGianKolenez/Vehicle-Agent-MCP.git
cd Vehicle-Agent-MCP
```
2) Escolha e crie o ambiente Python:
- **Poetry (recomendado):**
  ```bash
  poetry install --with dev
  ```
- **venv + pip:**
  ```bash
  python -m venv .venv
  source .venv/bin/activate  # Windows: .venv\Scripts\activate
  pip install -e .
  ```
3) Copie o `.env`. Por padrão, a aplicação usa `DB_URL_LOCAL` (SQLite) quando não estiver no Docker:
```bash
cp .env.example .env
```
4) Faça o seed inicial (gera `data/vehicles.db` com 100+ registros):
```bash
poetry run python -m src.db.seed
```
5) Rode o CLI ou a API:
```bash
# CLI MCP conversacional
poetry run python -m src.cli.main

# ou API FastAPI em modo dev
poetry run uvicorn src.rest.api:app --reload
```
6) Teste a API local:
```bash
curl -X POST http://127.0.0.1:8000/search \
  -H "Content-Type: application/json" \
  -d '{"brand": "Toyota"}'
```
7) Prefere experimentar via navegador? Abra o Swagger UI:
```bash
open http://127.0.0.1:8000/docs  # macOS
# ou
xdg-open http://127.0.0.1:8000/docs  # Linux
```
O schema em JSON fica disponível em `http://127.0.0.1:8000/openapi.json`.

### Como inspecionar o Postgres do Docker via DBeaver
Use os valores abaixo para criar uma nova conexão PostgreSQL no DBeaver enquanto o `docker compose up` estiver rodando:
- **Host:** `localhost`
- **Port:** `${PG_PORT:-5432}` (ou a porta publicada no `.env`)
- **Database:** `vehicles`
- **Usuário:** `postgres`
- **Senha:** `postgres`
- **Driver:** PostgreSQL (o padrão do DBeaver)

Se mudar a porta publicada no `.env`, ajuste apenas o campo **Port** na conexão.

#### Não aparecem tabelas no DBeaver?
1. Garanta que os containers estão no ar e saudáveis:
   ```bash
   docker compose up -d
   docker compose ps
   ```
2. Reexecute o seed dentro do container da API (ele cria o schema e popula os dados fictícios):
   ```bash
   docker compose exec api python -m src.db.seed
   ```
3. Confirme se as tabelas estão presentes diretamente no Postgres:
   ```bash
   docker compose exec db psql -U postgres -d vehicles -c "\\dt"
   ```
   O comando deve listar tabelas como `vehicles` e `vehicle_features` no schema `public`.
4. No DBeaver, atualize/refresh o schema `public` depois de rodar o seed. Se estiver conectado ao banco errado (por exemplo, `postgres`), ajuste o campo **Database** para `vehicles` e reconecte.

## Variáveis de ambiente
Duplique o exemplo e ajuste o necessário:
```bash
cp .env.example .env
```
Principais chaves (precedência: `DB_URL` > `DB_URL_DOCKER` > `DB_URL_LOCAL` > default SQLite):

- `DB_URL_LOCAL` – default `sqlite:///data/vehicles.db` para uso local
- `DB_URL_DOCKER` – default `postgresql+psycopg://postgres:postgres@db:5432/vehicles` usado pelo serviço `api` do Docker Compose
- `DB_URL` – override manual opcional para cenários avançados
- `API_PORT` / `PG_PORT` – opcionais para publicar as portas do container (útil se 8000/5432 já estiverem em uso)
- `LLM_PROVIDER` – `none` (heurístico offline), `mock_http` ou `openai_compat`
- `LLM_API_KEY` / `LLM_MODEL` – usados apenas para providers externos

### Integração opcional com AWS

- `AWS_REGION` – região usada pelo boto3 (ex.: `us-east-1`).
- `AWS_EXPORT_BUCKET` – se definido, os exports gerados pelo endpoint `/export` e pelo CLI são enviados para esse bucket com chave `exports/{dataset_hash}/{timestamp}_<arquivo>` e retornam `s3_location` + `download_url` (presigned).
- `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` – opcionais; se não forem informados, o boto3 usa perfil local/chain padrão.
- `LLM_PROVIDER=bedrock` – habilita o provider `BedrockLLM` (usa o client `bedrock-runtime` via boto3). Sem credenciais válidas ele volta para o comportamento padrão.

### Política recomendada para o bucket S3
Se utilizar o recurso de export para S3, aplique uma política mínima ao bucket (substitua o nome conforme necessário):

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "s3:PutObject",
                "s3:GetObject"
            ],
            "Resource": "arn:aws:s3:::vehicle-agent-exports/*"
        },
        {
            "Effect": "Allow",
            "Action": [
                "s3:ListBucket"
            ],
            "Resource": "arn:aws:s3:::vehicle-agent-exports"
        }
    ]
}
```

## Banco e seed
Crie o schema e popule com veículos fictícios:
```bash
poetry run python -m src.db.seed
```
O script garante **>=100 registros**, aplica constraints/índices e pode ser reexecutado com segurança.

## Execução rápida
- **Agente interativo no terminal (inicia client + server MCP):**
  ```bash
  poetry run python -m src.cli.main
  ```
  Exemplos: “Procuro SUV automático até 120 mil”, “Honda 2019 a 2022 flex”.
- **Client MCP isolado (teste manual):**
  ```bash
  poetry run python -m src.mcp_client.client
  ```

## Como usar (passo a passo)
### 1) CLI conversacional
1. Garanta que o banco está seedado (executar uma vez):
   ```bash
   poetry run python -m src.db.seed
   ```
2. Inicie o agente:
   ```bash
   poetry run python -m src.cli.main
   ```
3. Converse normalmente. Ao exibir resultados, o agente perguntará se deseja exportar:
   - **csv** ou **parquet**: grava em `exports/` (criada automaticamente) e informa o caminho. Se `AWS_EXPORT_BUCKET` estiver configurada, o arquivo também é enviado para S3 e a URL é mostrada.
   - **api/rest**: imprime no terminal o payload JSON pronto para consumo.
   - **n**: segue sem exportar.

### 2) API REST
1. Suba o servidor (FastAPI):
   ```bash
   poetry run uvicorn src.rest.api:app --reload
   ```
2. Teste as rotas principais:
   - Busca:
     ```bash
     curl -X POST http://127.0.0.1:8000/search \
       -H "Content-Type: application/json" \
       -d '{"brand": "Honda", "price_max": 120000}'
     ```
   - Exportação (gera arquivo e faz download via HTTP):
     ```bash
     curl -X POST "http://127.0.0.1:8000/export?format=csv" \
       -H "Content-Type: application/json" \
       -d '{"brand": "Toyota"}' --output resultados.csv
3. Inspecione o health check em `GET /health`.
4. Explore e execute chamadas direto pelo Swagger UI em `GET /docs` (ou `/openapi.json` para a especificação pura).

### 2.1) Coleção do Postman
- Importe `postman/vehicle-agent.postman_collection.json` no Postman.
- Mantenha a variável `baseUrl` apontando para o servidor (padrão `http://localhost:8000`).
- Use os exemplos de corpo já preenchidos para testar `/search` e `/export` rapidamente.

### 3) Banco de dados e pooling
- Use `DB_URL` para overrides manuais ou deixe `DB_URL_DOCKER`/`DB_URL_LOCAL` assumirem automaticamente o Postgres do Docker ou o SQLite local (ex.: `postgresql+psycopg://user:pass@host:5432/db`).

- O pool de conexões já vem configurado (`QueuePool` com pre-ping, overflow e timeout); para SQLite local nada muda.
- Para Postgres o bootstrap é automático: se o database não existir, o engine cria a base via conexão na `postgres`. Também são aplicados `statement_timeout` de 5s, `timezone=UTC` e `pool_use_lifo` para reduzir latência em workloads concorrentes.

#### 3.1) Como usar Postgres na prática
1. Garanta que a URL aponta para o banco de destino e que o usuário tem permissão de **criar databases** ao conectar-se na base de manutenção (`postgres`). Exemplo local com Docker:
   ```bash
   export DB_URL="postgresql+psycopg://postgres:postgres@localhost:5432/vehicles"
   docker run --rm -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres:16
   ```
2. Rode o seed normalmente (`python -m src.db.seed`). O helper `ensure_postgres_database` detecta a falta do database `vehicles`, cria com `CREATE DATABASE` e só então reaproveita a URL original para subir o engine.
3. Suba o CLI ou a API como de costume. Todas as queries herdam o mesmo tuning de produção: `statement_timeout=5s`, `timezone=UTC`, `pool_pre_ping=True` e `pool_use_lifo=True` (menor latência quando há muitas requisições simultâneas).
4. Se precisar apontar para um cluster gerenciado sem permissão de criar bases, crie a database manualmente e mantenha o restante igual — o helper detecta a existência e não tenta recriar.

### 3.2) Rodando tudo via Docker
1. Gere seu `.env`; o Compose já injeta `DB_URL_DOCKER` apontando para o serviço `db` (`postgresql+psycopg://postgres:postgres@db:5432/vehicles`).
2. Construa e suba os serviços (Postgres + API):
   ```bash
   docker compose up --build
   ```
3. Verifique se está tudo saudável (o compose já espera o Postgres e faz healthcheck da API):
   ```bash
   docker compose ps
   docker compose logs -f api
   curl http://localhost:${API_PORT:-8000}/health
   ```
4. O container da API executa o seed automaticamente antes de iniciar o FastAPI em `http://localhost:${API_PORT:-8000}`.
5. Para limpar o ambiente, pare os serviços e remova o volume de dados:
   ```bash
   docker compose down -v
   ```

#### 3.2.1) Portas e overrides
- Porta da API: variável `API_PORT` no `.env` (default `8000`). Se tiver algo rodando em 8000, defina `API_PORT=8080` e suba novamente.
- Porta do Postgres: variável `PG_PORT` no `.env` (default `5432`). Útil se você já tiver outro Postgres local ativo.
- A URL padrão do Postman (`baseUrl`) deve refletir a porta configurada (ex.: `http://localhost:8080`).

#### 3.2.2) Comandos úteis (diagnóstico)
- Reiniciar somente a API após alterar código:
  ```bash
  docker compose build api && docker compose up -d api
  ```
- Executar o seed manualmente (idempotente) caso queira atualizar dados:
  ```bash
  docker compose exec api python -m src.db.seed
  ```
- Conferir se a base Postgres foi criada e está acessível:
  ```bash
  docker compose exec db pg_isready -U postgres -d vehicles
  ```

## Testes automatizados
```bash
poetry run pytest -q
```
Cobrem seed mínimo, filtros da tool e fluxo de diálogo com LLM determinístico.

## Fluxo arquitetural
```
Usuário → Agente CLI → MCP Client → (STDIO) → MCP Server → SQLite
```
O isolamento via MCP facilita trocar o backend (PostgreSQL, HTTP API, etc.) mantendo o CLI intacto.

## Padrões e dicas avançadas
- Provider de LLM é injetável; `LLM_PROVIDER=none` usa heurística offline estável para testes.
- A tool `search_vehicles` aceita múltiplos filtros (marca, ano, combustível, transmissão, preço, body type, km, etc.).
- O parser de filtros é determinístico, permitindo snapshots de testes confiáveis.
- Seed usa `faker.Vehicle` com ajustes para coerência de preço/ano/combustível.
- Estruture novos providers MCP no módulo `mcp_server` reaproveitando o contrato existente.
- Toda comunicação do CLI com o banco passa pelo servidor MCP, útil para auditoria e segurança.
- Índices e constraints em `Vehicle` priorizam buscas por marca/ano/faixa de preço.
- O projeto roda totalmente offline; credenciais externas são opcionais para avaliação.
- Ajuste `data/` no `.gitignore` se for versionar bancos de demonstração.

## Funcionalidades extras
- Exportação direta dos resultados em **CSV ou Parquet** via CLI, ou consumo programático pela nova **API REST** (`uvicorn src.rest.api:app --reload`).
- Suporte a **PostgreSQL** configurável por `DB_URL` (ou automaticamente via `DB_URL_DOCKER` no compose), com **connection pooling** padrão para uso em produção.
- Resultados ranqueados por **similaridade semântica** considerando filtros (marca/modelo) e **perfil de usuário** opcional.

## Problemas comuns e como resolver
- **Porta 8000 ou 5432 já em uso**: defina `API_PORT` ou `PG_PORT` no `.env` e rode `docker compose up -d` novamente.
- **Falha ao criar database no Postgres**: verifique se o usuário tem permissão de `CREATE DATABASE` ou crie a base `vehicles` manualmente; o helper `ensure_postgres_database` não repete o comando se a base já existir.
- **API sem responder ao healthcheck**: rode `docker compose logs -f api` e confira se o seed terminou. O container reinicia automaticamente em caso de falha.
- **Volumes antigos com dados inválidos**: limpe com `docker compose down -v` e suba de novo.
- **Erro de exportação para CSV/Parquet** fora do Docker: garanta que `pandas` e `pyarrow` estejam instalados (`poetry install --with dev`).

## Ideias para qualidade de dados
- **Validações contratuais**: crie testes de contrato com `pytest` e Pydantic/Pandera para garantir ranges de preço/ano, combustível permitido, quilometragem mínima e ausência de `null` em campos-chave.
- **Checks de integridade no seed**: antes de persistir, rode asserts de unicidade (placa/VIN), coerência entre `year` e `price`, além de regras de consistência entre `fuel_type` e `transmission`.
- **Perfilamento automático**: adicione um notebook ou script usando `pandas-profiling`/`ydata-profiling` para gerar relatórios HTML do `vehicles.db`, facilitando detectar outliers ou distribuição quebrada após novos seeds.
- **Monitoramento em produção**: exporte métricas de qualidade (percentual de registros válidos, linhas descartadas, duplicatas) para logs estruturados ou Prometheus; alerte se cair abaixo de thresholds definidos.
- **Auditoria e rastreabilidade**: inclua colunas de `created_at`/`source` e registre hashes de datasets exportados para que seja possível reproduzir buscas e investigar divergências de dados.

### Como validar qualidade (local e Docker)
- **Contrato + métricas**: `poetry run python -m src.db.quality --fail-under 0.98` (local) ou `docker compose run --rm api python -m src.db.quality --fail-under 0.98` (usa o Postgres do Compose). O comando loga contagem total, válidas, inválidas, duplicatas e `dataset_hash` para auditoria.
- **Profiling HTML**: `poetry run python -m src.db.quality --profile-html data/reports/vehicles-profile.html` gera um relatório ydata-profiling; no Docker, use `docker compose run --rm -v $PWD/data:/app/data api python -m src.db.quality --profile-html data/reports/vehicles-profile.html` para salvar o HTML em `data/reports`.
- **Export com rastreabilidade**: toda exportação CSV/Parquet gera um `.meta.json` ao lado com `dataset_hash`, colunas e `created_at`. Isso facilita comparar resultados entre rodadas ou ambientes.

## Notas rápidas
- Prefiro manter as strings limpas: normalizo acentuação e caracteres especiais antes de jogar no parser, assim os filtros tem um melhor acerto.
- Uso conversores numéricos para preço/ano/quilometragem ficarem em Decimal/float consistente, evitando surpresa de formato.
- Quando estou sem LLM, a heurística offline resolve o básico do diálogo e prioriza filtros bem claros.
- O collection do Postman já cobre health, search e export; só aponto o `baseUrl` e testo rápido.
- As APIs REST aceitam o mesmo payload do CLI, então alterno entre terminal e HTTP sem reescrever nada.
- Posso exportar buscas direto em CSV ou Parquet, ou puxar via `/export` e salvar do lado do cliente.

