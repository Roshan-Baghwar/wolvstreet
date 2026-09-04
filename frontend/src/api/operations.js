import apiRequest from './client'

function queryString(filters = {}) {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) params.set(key, value)
  })
  const value = params.toString()
  return value ? `?${value}` : ''
}

export function getOperationsSummary() {
  return apiRequest('/admin/operations/summary')
}

export function getOperationsSessions(filters) {
  return apiRequest(`/admin/operations/sessions${queryString(filters)}`)
}
