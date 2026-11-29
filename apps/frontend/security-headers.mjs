/**
 * Cabeçalhos de segurança da app — fonte única para todos os alojamentos.
 *
 * No build, `vite.config.ts` escreve a partir daqui:
 *   - `dist/_headers`               (Cloudflare Pages, Netlify e outros que leem este formato);
 *   - `dist/security-headers.caddy` (importado pelo Caddyfile da imagem Docker).
 * Assim, Docker e alojamento estático servem exatamente a mesma política.
 *
 * A política depende do endereço da API (VITE_API_BASE_URL), por isso é gerada
 * no build e não escrita à mão.
 */

/** @param {string} apiBase endereço da API, ex.: https://api.lusorbe.pt */
export function securityHeaders(apiBase) {
  let api
  try {
    api = new URL(apiBase)
  } catch {
    throw new Error(`VITE_API_BASE_URL inválido: ${apiBase}`)
  }
  const apiOrigin = api.origin
  // Em produção (API em https) obriga a HTTPS; em desenvolvimento (http://localhost) não,
  // senão o browser tentaria https://localhost e a app deixava de falar com a API.
  const secure = api.protocol === 'https:'
  const csp = [
    "default-src 'self'",
    "script-src 'self'",
    // As fórmulas (KaTeX) trazem atributos style no HTML que geram.
    "style-src 'self' 'unsafe-inline'",
    "font-src 'self' data:",
    "img-src 'self' data:",
    `connect-src 'self' ${apiOrigin}`,
    "object-src 'none'",
    "base-uri 'self'",
    // Formulários só para a própria app e para a API (login com chave de recuperação, etc.).
    `form-action 'self' ${apiOrigin}`,
    "frame-ancestors 'none'",
    ...(secure ? ['upgrade-insecure-requests'] : []),
  ].join('; ')

  /** @type {Record<string, string>} */
  const headers = {
    'Content-Security-Policy': csp,
    'X-Content-Type-Options': 'nosniff',
    'X-Frame-Options': 'DENY',
    'Referrer-Policy': 'no-referrer',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()',
    'Cross-Origin-Opener-Policy': 'same-origin',
  }
  if (secure) headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
  return headers
}

/** Formato `_headers` (Cloudflare Pages / Netlify). */
export function toHeadersFile(headers) {
  const lines = ['/*', ...Object.entries(headers).map(([k, v]) => `  ${k}: ${v}`)]
  // Os ficheiros com hash no nome nunca mudam: cache longa. O resto revalida sempre.
  lines.push('', '/assets/*', '  Cache-Control: public, max-age=31536000, immutable', '')
  return lines.join('\n')
}

/** Bloco para o Caddy (`import` dentro do site). */
export function toCaddySnippet(headers) {
  const esc = v => v.replaceAll('\\', '\\\\').replaceAll('"', '\\"')
  return [
    'header {',
    ...Object.entries(headers).map(([k, v]) => `\t${k} "${esc(v)}"`),
    '\t-Server',
    '}',
    'header /assets/* Cache-Control "public, max-age=31536000, immutable"',
    '',
  ].join('\n')
}
