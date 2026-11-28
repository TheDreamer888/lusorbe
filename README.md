# Lusorbe (Aegis)

Monorepo: `apps/` · `services/` · `infra/`

## Instalação rápida

```bash
cp .env.example .env          # edita POSTGRES_PASSWORD, REDIS_PASSWORD, secrets
bash infra/scripts/setup.sh  # ou: pnpm run setup
```

### Opção A — só frontend (mais rápido)

```bash
pnpm run dev
# http://localhost:5173
```

API Python à parte (opcional):

```bash
cd services/api-python && poetry install && poetry run uvicorn src.app.main:app --reload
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
