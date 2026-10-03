// The one seam to the WOLVSTREET backend. The browser API is same-origin:
// every host routes /api/* to the backend, so requests go to the relative
// /api/v1 and there is no cross-origin API URL or CORS (architecture D-14,
// D-43). In development Vite proxies /api (vite.config.js). Errors carry the
// backend's `detail` message and, when present, its `reason_code`.
const API_BASE_URL = '/api/v1'

export class ApiError extends Error {
  constructor(message, { status, reasonCode = '' } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.reasonCode = reasonCode
  }
}

function describe(data) {
  const detail = data?.detail
  if (typeof detail === 'string') return { message: detail }
  if (detail && typeof detail.message === 'string') return { message: detail.message, reasonCode: detail.reason_code || '' }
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
    const { message, reasonCode } = describe(await response.json().catch(() => null))
    throw new ApiError(message, { status: response.status, reasonCode })
  }
  return response.status === 204 ? null : response.json()
}
