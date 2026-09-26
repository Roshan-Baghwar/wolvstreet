const API_BASE_URL = (import.meta.env?.VITE_API_BASE_URL || 'http://localhost:8000/api/v1').replace(/\/$/, '')

async function apiRequest(path, options = {}) {
  const token = localStorage.getItem('wolvs_access_token')
  const isFormData = options.body instanceof FormData
  const { responseType, ...fetchOptions } = options

  const headers = {
    ...(options.body && !isFormData ? { 'Content-Type': 'application/json' } : {}),
    ...(options.headers || {}),
  }

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...fetchOptions, headers })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('Unable to reach WOLVSTREET. Check your connection and try again.')
  }

  if (response.status === 401 && token && !['/auth/login', '/auth/token'].includes(path) && localStorage.getItem('wolvs_access_token') === token) {
    localStorage.removeItem('wolvs_access_token')
    window.dispatchEvent(new Event('wolvs:session-expired'))
  }

  if (!response.ok) {
    let detail = 'Something went wrong.'
    let reasonCode = ''

    try {
      const data = await response.json()
      if (typeof data.detail === 'string') detail = data.detail
      else if (data.detail && typeof data.detail.message === 'string') {
        detail = data.detail.message
        reasonCode = typeof data.detail.reason_code === 'string' ? data.detail.reason_code : ''
      }
      else if (Array.isArray(data.detail)) detail = data.detail.map(item => item.msg || 'Invalid input').join('; ')
    } catch {
      // Response wasn't JSON.
    }

    const error = new Error(detail)
    error.status = response.status
    error.reasonCode = reasonCode
    throw error
  }

  if (response.status === 204) {
    return null
  }

  if (responseType === 'blob') {
    return response.blob()
  }

  return response.json()
}

export default apiRequest
