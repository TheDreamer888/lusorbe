#!/usr/bin/env bash
# Instalação rápida: env + frontend. Opcional: Docker core.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

echo "==> Lusorbe setup"

python3 infra/scripts/init_env.py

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
