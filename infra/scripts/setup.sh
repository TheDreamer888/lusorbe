#!/usr/bin/env bash
# Instalação rápida: env + frontend. Opcional: Docker core.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

echo "==> Lusorbe setup"

if [[ ! -f .env ]]; then
  cp .env.example .env
  echo "Criado .env a partir de .env.example — edita passwords/secrets."
else
  echo ".env já existe"
fi

if [[ ! -f services/api-python/.env ]]; then
  cp .env services/api-python/.env
  echo "Criado services/api-python/.env"
fi

if ! command -v pnpm >/dev/null 2>&1; then
  echo "Activa pnpm: corepack enable && corepack prepare pnpm@10.15.1 --activate"
  exit 1
fi

echo "==> pnpm install (frontend)"
pnpm install --frozen-lockfile --ignore-scripts

echo
echo "Pronto."
echo "  Dev local:  pnpm run dev"
echo "  Stack core: pnpm run up"
echo "  Stack full: pnpm run up:full"
