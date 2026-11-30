import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig, loadEnv, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'

import { securityHeaders, toCaddySnippet, toHeadersFile } from './security-headers.mjs'

const rootDir = path.dirname(fileURLToPath(import.meta.url))

/** Escreve os cabeçalhos de segurança para alojamento estático e para o Caddy (ver security-headers.mjs). */
function securityHeadersPlugin(apiBase: string): Plugin {
  let outDir = 'dist'
  return {
    name: 'lusorbe-security-headers',
    apply: 'build',
    configResolved(config) { outDir = path.resolve(config.root, config.build.outDir) },
    closeBundle() {
      const headers = securityHeaders(apiBase)
      fs.writeFileSync(path.join(outDir, '_headers'), toHeadersFile(headers))
      fs.writeFileSync(path.join(outDir, 'security-headers.caddy'), toCaddySnippet(headers))
    },
  }
}

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, rootDir, 'VITE_')
  const apiBase = process.env['VITE_API_BASE_URL'] ?? env['VITE_API_BASE_URL'] ?? 'http://localhost:8000'
  return {
    plugins: [react(), securityHeadersPlugin(apiBase)],
    resolve: {
      alias: {
        '@': path.resolve(rootDir, 'src'),
      },
    },
    server: {
      host: '127.0.0.1',
      port: 5173,
      strictPort: true,
    },
    preview: {
      host: '127.0.0.1',
      port: 5173,
      strictPort: true,
      // A pré-visualização local usa a mesma política que a produção.
      headers: securityHeaders(apiBase),
    },
  }
})
