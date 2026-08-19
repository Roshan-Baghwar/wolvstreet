const API_BASE_URL = 'http://localhost:8000/api/v1'

async function apiRequest(path, options = {}) {
  const token = localStorage.getItem('wolvs_access_token')

  const headers = {
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
    ...(options.headers || {}),
  }

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  })

  if (!response.ok) {
    let detail = 'Something went wrong.'

    try {
      const data = await response.json()
      detail = data.detail || detail
    } catch {
      // Response wasn't JSON.
    }

    const error = new Error(detail)
    error.status = response.status
    throw error
  }

  if (response.status === 204) {
    return null
  }

  return response.json()
}

export default apiRequest