# Lusorbe (Aegis)

Monorepo: `apps/` · `services/` · `infra/`

## Instalação rápida

```bash
# Instalação nova em Linux, macOS ou WSL, num sistema de ficheiros POSIX
python3 infra/scripts/init_env.py
docker compose -f docker-compose.yml -f docker-compose.local.yml up --build -d
curl -fsS http://127.0.0.1:8000/health
```

O gerador exige Python 3.9+ e cria dois ficheiros privados (modo 600).
O `.env` da raiz contém as palavras-passe locais do PostgreSQL e Redis.
`services/api-python/.env` contém as chaves da API e é lido pelo Compose.
Não copies o modelo da raiz para a API. Em instalações existentes, verifica os
dois ficheiros manualmente. Não apagues as chaves nem os volumes para repetir a instalação.
O gerador preserva ficheiros existentes e recusa configurações parciais.

A sobreposição local desativa a administração DNS e as credenciais Cloudflare.
As contas continuam em memória e perdem-se ao reiniciar a API.
Para parar sem eliminar os volumes, usa
`docker compose -f docker-compose.yml -f docker-compose.local.yml down`.
Para o frontend fora do Docker, instala as dependências com `bash infra/scripts/setup.sh`.

### Validação e rotação local

Usa o gerador para criar valores independentes. A configuração local exige
32 bytes por segredo, em Base64 URL-safe com preenchimento para SESSION_ENC_KEY
e 64 caracteres hexadecimais para os restantes. Usa uma linha NOME=valor por
entrada, sem aspas nos segredos. A validação de formato não comprova aleatoriedade.
Em instalações anteriores, verifica as credenciais dos serviços de dados antes
de migrar. Alterar a palavra-passe no ficheiro não atualiza os volumes existentes.

Para renovar SECRET_KEY, SESSION_ENC_KEY, SESSION_JWT_SECRET e AUTH_ENUM_SECRET,
para a instância e executa os comandos seguintes individualmente. Confirma com
RODAR apenas se aceitares encerrar sessões e perder as contas em memória no
reinício. O processo substitui o ficheiro da API de forma atómica e mantém os
outros campos. Não cria cópias das chaves antigas. Se cancelares, volta a
iniciar a instância com os valores anteriores.

```bash
python3 infra/scripts/local_stack.py stop
python3 infra/scripts/init_env.py --rotate-api
python3 infra/scripts/local_stack.py start
```

Para testar sem tocar nos teus ficheiros, usa `python3 infra/scripts/test_keys.py`.

### Opção A — só frontend (mais rápido)

```bash
pnpm run dev
# http://localhost:5173
```

API Python à parte (opcional):

```bash
cd services/api-python && poetry install && poetry run uvicorn src.app.main:app --env-file .env --reload
```

### Opção B — stack core (Docker, sem Rust/.NET)

```bash
pnpm run up
# frontend  http://localhost:5173
# api       http://localhost:8000
```

### Opção C — stack completa

```bash
pnpm run up:full
```

| Serviço    | URL |
|------------|-----|
| Frontend   | http://localhost:5173 |
| API Python | http://localhost:8000 |
| API Rust   | http://localhost:3000 (só `full`) |
| API .NET   | http://localhost:8080 (só `full`) |

Parar: `pnpm run down` · Logs: `pnpm run logs`

## Estrutura

```
apps/frontend          React + Vite + TypeScript
services/api-python    FastAPI (auth, risk) — backend principal
services/api-rust      Axum (skeleton)
services/api-dotnet    ASP.NET (skeleton)
infra/scripts          setup e manutenção
```

## Pré-requisitos

| Caminho | Precisas de |
|---------|-------------|
| Frontend only | Node 24 + pnpm 10 |
| API Python local | Python 3.12 + Poetry |
| Docker core/full | Docker Desktop |

## Segurança

- Nunca commits `.env`
- Portas Docker só em `127.0.0.1`
- Ver `SECURITY.md` e `CONTRIBUTING.md`
