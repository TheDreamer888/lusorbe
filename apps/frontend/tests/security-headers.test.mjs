import assert from 'node:assert/strict'
import test from 'node:test'
import { securityHeaders, toCaddySnippet, toHeadersFile } from '../security-headers.mjs'

test('a política só deixa falar com a própria app e com a API configurada', () => {
  const h = securityHeaders('https://api.lusorbe.example/qualquer/caminho')
  const csp = h['Content-Security-Policy']
  assert.match(csp, /connect-src 'self' https:\/\/api\.lusorbe\.example;/)
  assert.match(csp, /script-src 'self';/)
  assert.match(csp, /frame-ancestors 'none'/)
  assert.match(csp, /object-src 'none'/)
  assert.equal(h['X-Frame-Options'], 'DENY')
  assert.equal(h['Referrer-Policy'], 'no-referrer')
})

test('um endereço de API inválido falha o build em vez de gerar uma política errada', () => {
  assert.throws(() => securityHeaders('não é um url'), /VITE_API_BASE_URL/)
})

test('o mesmo conjunto sai nos dois formatos', () => {
  const h = securityHeaders('https://api.lusorbe.example')
  const file = toHeadersFile(h)
  const caddy = toCaddySnippet(h)
  for (const [k, v] of Object.entries(h)) {
    assert.ok(file.includes(`  ${k}: ${v}`), `_headers sem ${k}`)
    assert.ok(caddy.includes(`\t${k} "${v.replaceAll('"', '\\"')}"`), `Caddy sem ${k}`)
  }
  assert.ok(caddy.includes('-Server'))
})

test('em desenvolvimento (API em http://localhost) não força HTTPS', () => {
  const dev = securityHeaders('http://localhost:8000')
  assert.doesNotMatch(dev['Content-Security-Policy'], /upgrade-insecure-requests/)
  assert.equal(dev['Strict-Transport-Security'], undefined)
  const prod = securityHeaders('https://api.lusorbe.example')
  assert.match(prod['Content-Security-Policy'], /upgrade-insecure-requests/)
  assert.ok(prod['Strict-Transport-Security'])
})