# Publicar a app

A app (`apps/frontend`) é um site estático: o build gera HTML, JS e CSS em
`apps/frontend/dist`. Não precisa de servidor próprio. Usa rotas com `#`, por isso
funciona em qualquer alojamento sem regras de reescrita.

O único valor obrigatório é o endereço da API, definido no build:

```bash
VITE_API_BASE_URL=https://api.exemplo.pt pnpm --filter frontend build
```

O build escreve também os cabeçalhos de segurança (política de conteúdo, proteção
contra iframes, HSTS quando a API usa HTTPS) a partir de
`apps/frontend/security-headers.mjs`, em dois formatos:

| Ficheiro em `dist/` | Usado por |
|---|---|
| `_headers` | Cloudflare Pages, Netlify e outros que leem este formato |
| `security-headers.caddy` | a imagem Docker (Caddy) |

Assim, qualquer das opções abaixo serve a mesma política.

## Opção 1 — Alojamento estático (recomendado)

Cloudflare Pages ou Netlify:

- comando de build: `pnpm install --frozen-lockfile --ignore-scripts && pnpm --filter frontend build`
- pasta a publicar: `apps/frontend/dist`
- variável de ambiente do build: `VITE_API_BASE_URL`

Os cabeçalhos de `_headers` são aplicados automaticamente.

GitHub Pages e CDNs que não leem `_headers` servem a app, mas sem esses cabeçalhos;
nesse caso configura-os no próprio CDN com os valores de `dist/_headers`.

## Opção 2 — Docker (Caddy)

A imagem constrói a app e serve-a com o Caddy. O contexto é a raiz do repositório,
porque a app usa o SDK do workspace:

```bash
docker build -f apps/frontend/Dockerfile --build-arg VITE_API_BASE_URL=https://api.exemplo.pt -t lusorbe-app .
docker run -p 8080:80 lusorbe-app                                   # só HTTP (atrás de outro proxy)
docker run -p 80:80 -p 443:443 -e SITE_ADDRESS=app.exemplo.pt lusorbe-app   # HTTPS automático
```

- `SITE_ADDRESS=:80` (por omissão) serve só HTTP, para usar atrás de um proxy ou balanceador.
- `SITE_ADDRESS=app.exemplo.pt` pede e renova o certificado HTTPS sozinho (Let's Encrypt);
  o domínio tem de apontar para a máquina e as portas 80 e 443 têm de estar abertas.
- `/healthz` responde `ok` para verificações de saúde.

No `docker compose`, `VITE_API_BASE_URL` e `SITE_ADDRESS` vêm do `.env`.

As imagens base estão fixas por versão e digest (`node:24.22.3-alpine`,
`caddy:2.11.9-alpine`), verificadas no Docker Hub antes de as usar. Ao atualizar,
escolhe versões com pelo menos 7 dias e atualiza o digest.

## API atrás de um proxy

A API tem uma firewall própria (`services/api-python/src/app/firewall.py`): limite de
pedidos por IP, bloqueio de sondagens (`/.env`, `/wp-admin`…) e de corpos grandes.
Em produção (`ENV=production`) também esconde `/docs` e `/openapi.json`.

Se a API estiver atrás da Cloudflare ou de um balanceador, o uvicorn tem de ler o
IP real do visitante, senão todos parecem o mesmo IP e o limite bloqueia toda a gente:

```bash
uvicorn src.app.main:app --proxy-headers --forwarded-allow-ips=<IP do proxy>
```

Em produção a firewall também bloqueia IPs de listas públicas de redes maliciosas
(FireHOL nível 1, Spamhaus DROP, Emerging Threats), descarregadas a cada 6 h pela
própria API, e pedidos com assinaturas de ataque no caminho ou na query (SQL, XSS,
travessia de diretórios, metadados cloud, scanners). O servidor precisa de saída
HTTPS para esses três endereços; `FIREWALL_THREAT_FEEDS=off` desliga as listas.

Limites ajustáveis por variável de ambiente: `FIREWALL_RATE_PER_MINUTE` (120),
`FIREWALL_STRIKES_BEFORE_BAN` (20), `FIREWALL_BAN_SECONDS` (900),
`FIREWALL_MAX_BODY_BYTES` (1 MiB).

## Cloudflare

Se o domínio passar pela Cloudflare, a proteção da zona (HTTPS, TLS, regras de
firewall e limite de pedidos) está como código em `infra/cloudflare/`. Ver o
README dessa pasta.

## Verificação no CI

O job **Frontend image (Caddy)** constrói a imagem, valida o Caddyfile, arranca o
contentor e confirma a página, a política de conteúdo com o endereço da API, a
proteção contra iframes, que o cabeçalho `Server` não é exposto e que `_headers`
não é servido.
