// The one seam to the WOLVSTREET backend. The browser API is same-origin:
// every host routes /api/* to the backend, so requests go to the relative
// /api/v1 and there is no cross-origin API URL or CORS (architecture D-14,
// D-43). In development Vite proxies /api (vite.config.js).
//
// Errors (Issue #94): branch on `status` and the stable `code` (the backend's
// `detail.code`), never on `message`, which is display text. Request-schema
// validation (422) has no code: its `detail` is a list, exposed per field as
// `fields` (the backend strips `input` and `ctx`, so no submitted value comes
// back). A 429 carries `retryAfter`, the seconds from its Retry-After header.
// A body that is not JSON (the host check's plain-text 400) still becomes an
// ApiError. Status 0 means the request never reached WOLVSTREET.
const API_BASE_URL = '/api/v1'

export class ApiError extends Error {
  constructor(message, { status, code = '', fields = {}, retryAfter = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
    this.retryAfter = retryAfter
  }
}

function describe(data) {
  const detail = data?.detail
  if (typeof detail === 'string') return { message: detail }
  if (detail && typeof detail.message === 'string') return { message: detail.message, code: typeof detail.code === 'string' ? detail.code : '' }
  if (Array.isArray(detail)) return { message: detail.map(item => item.msg || 'Invalid input').join('; '), fields: fieldErrors(detail) }
  return { message: 'Something went wrong.' }
}

// FastAPI's validation list, keyed by the field it names (the last string in
// `loc`, so ['body', 'email'] is `email`). The first message per field wins.
function fieldErrors(items) {
  const fields = {}
  for (const item of items) {
    const name = Array.isArray(item?.loc) ? item.loc.findLast(part => typeof part === 'string' && part !== 'body') : undefined
    if (name && typeof item.msg === 'string' && !(name in fields)) fields[name] = item.msg
  }
  return fields
}

// Retry-After is delta-seconds or an HTTP date (RFC 9110 §10.2.3); anything
// else is ignored rather than guessed.
export function parseRetryAfter(value, now = Date.now()) {
  const text = value?.trim()
  if (!text) return null
  if (/^\d+$/.test(text)) return Number(text)
  // Only an IMF-fixdate ("Fri, 09 Oct 2026 10:01:30 GMT"): Date.parse also
  // accepts bare numbers such as "-5" as years.
  if (!/^[A-Z][a-z]{2}, \d{2} [A-Z][a-z]{2} \d{4} \d{2}:\d{2}:\d{2} GMT$/.test(text)) return null
  const date = Date.parse(text)
  return Number.isNaN(date) ? null : Math.max(0, Math.ceil((date - now) / 1000))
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
    const { message, code, fields } = describe(await response.json().catch(() => null))
    throw new ApiError(message, { status: response.status, code, fields, retryAfter: parseRetryAfter(response.headers.get('Retry-After')) })
  }
  return response.status === 204 ? null : response.json()
}
