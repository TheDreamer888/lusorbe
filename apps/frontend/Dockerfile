# App Lusorbe (estática) servida pelo Caddy. Contexto de build: a raiz do repositório,
# porque a app depende do SDK do workspace (packages/sdk).
#   docker build -f apps/frontend/Dockerfile --build-arg VITE_API_BASE_URL=https://api.exemplo.pt .
# Imagens fixas por versão e digest (verificadas no Docker Hub; ver docs/deploy.md).

# --- build ---
FROM node:24.22.3-alpine@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS build
WORKDIR /repo
ARG VITE_API_BASE_URL=http://localhost:8000
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL
COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
COPY packages/sdk/package.json packages/sdk/
COPY apps/frontend/package.json apps/frontend/
RUN corepack enable && corepack prepare pnpm@10.15.1 --activate \
	&& pnpm install --frozen-lockfile --ignore-scripts --filter frontend...
COPY packages/sdk packages/sdk
COPY apps/frontend apps/frontend
RUN pnpm --filter frontend build

# --- runtime ---
FROM caddy:2.11.9-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0
COPY apps/frontend/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /repo/apps/frontend/dist /srv
ENV SITE_ADDRESS=:80
EXPOSE 80 443
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1/healthz || exit 1
