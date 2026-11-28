import axios, { AxiosError } from 'axios'

/** Default timeout for fast CRUD reads. */
export const API_TIMEOUT_MS = 30_000
/** Timeout for calls that legitimately run a pipeline (generation, verification, assistant). */
export const LONG_API_TIMEOUT_MS = 120_000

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
    baseURL: '/api/v1',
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
