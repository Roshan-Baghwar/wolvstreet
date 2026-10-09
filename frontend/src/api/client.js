// The one seam to the WOLVSTREET backend. The browser API is same-origin:
// every host routes /api/* to the backend, so requests go to the relative
// /api/v1 and there is no cross-origin API URL or CORS (architecture D-14,
// D-43). In development Vite proxies /api (vite.config.js).
//
// Errors (Issue #94): branch on `status` and the stable `code` (the backend's
// `detail.code`), never on `message`, which is display text. Request-schema
// validation (422) has no code: its `detail` is a list. A body that is not
// JSON (the host check's plain-text 400) still becomes an ApiError.
const API_BASE_URL = '/api/v1'

export class ApiError extends Error {
  constructor(message, { status, code = '' } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

function describe(data) {
  const detail = data?.detail
  if (typeof detail === 'string') return { message: detail }
  if (detail && typeof detail.message === 'string') return { message: detail.message, code: typeof detail.code === 'string' ? detail.code : '' }
  if (Array.isArray(detail)) return { message: detail.map(item => item.msg || 'Invalid input').join('; ') }
  return { message: 'Something went wrong.' }
}

export async function apiRequest(path, { json, headers, ...options } = {}) {
  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: { ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}), ...headers },
      ...(json !== undefined ? { body: JSON.stringify(json) } : {}),
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError('Unable to reach WOLVSTREET. Check your connection and try again.', { status: 0 })
  }
  if (!response.ok) {
    const { message, code } = describe(await response.json().catch(() => null))
    throw new ApiError(message, { status: response.status, code })
  }
  return response.status === 204 ? null : response.json()
}
