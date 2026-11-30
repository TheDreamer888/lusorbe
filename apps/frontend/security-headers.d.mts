export function securityHeaders(apiBase: string): Record<string, string>
export function toHeadersFile(headers: Record<string, string>): string
export function toCaddySnippet(headers: Record<string, string>): string
