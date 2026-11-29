import axios, { AxiosError } from 'axios'

/** Default timeout for fast CRUD reads. */
export const API_TIMEOUT_MS = 30_000
/** Timeout for calls that legitimately run a pipeline (generation, verification, assistant). */
export const LONG_API_TIMEOUT_MS = 120_000

/**
 * Production can point at the Render backend with VITE_API_URL (or the legacy
 * VITE_API_BASE_URL). Local development falls back to Vite's relative /api proxy.
 */
export function resolveApiBaseUrl(): string {
  const configured = (
    import.meta.env.VITE_API_URL || import.meta.env.VITE_API_BASE_URL || ''
  ).trim()
  if (!configured) return '/api/v1'

  const base = configured.replace(/\/+$/, '')
  if (base.endsWith('/api/v1')) return base
  if (base.endsWith('/api')) return `${base}/v1`
  return `${base}/api/v1`
}

export const API_BASE_URL = resolveApiBaseUrl()

export class ApiError extends Error {
  readonly code: string

  constructor(message: string, code: string) {
    super(message)
    this.name = 'ApiError'
    this.code = code
  }
}

function createClient(timeout: number) {
  const client = axios.create({
    baseURL: API_BASE_URL,
    headers: { 'Content-Type': 'application/json' },
    timeout,
  })

  client.interceptors.response.use(
    (response) => response.data,
    (error: AxiosError<any>) => {
      const isTimeout =
        error.code === 'ECONNABORTED' ||
        String(error.message || '').toLowerCase().includes('timeout')

      if (isTimeout) {
        return Promise.reject(
          new ApiError('The request took too long. Please check your connection and retry.', 'TIMEOUT')
        )
      }

      const payload = error.response?.data
      const raw = payload?.detail ?? payload?.error ?? error.message ?? 'Network communication error'
      const message = typeof raw === 'string' ? raw : JSON.stringify(raw)
      const code = payload?.error_code ?? `HTTP_${error.response?.status ?? 'NETWORK'}`
      return Promise.reject(new ApiError(message, code))
    }
  )

  return client
}

export const apiClient = createClient(API_TIMEOUT_MS)
export const longRequestClient = createClient(LONG_API_TIMEOUT_MS)

/** Helper for callers that need to cancel in-flight requests (e.g. asset switches). */
export function createRequestController(): AbortController {
  return new AbortController()
}
