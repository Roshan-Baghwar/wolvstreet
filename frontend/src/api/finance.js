import apiRequest from './client'

function queryString(params = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== '' && value !== null && value !== undefined) query.set(key, value)
  })
  const value = query.toString()
  return value ? `?${value}` : ''
}

export function getFinanceSummary() {
  return apiRequest('/admin/finance/summary')
}

export function getFinancePayments(params) {
  return apiRequest(`/admin/finance/payments${queryString(params)}`)
}

export function getFinanceCollections(params) {
  return apiRequest(`/admin/finance/collections${queryString(params)}`)
}

export function getFinanceSubscriptions(params) {
  return apiRequest(`/admin/finance/subscriptions${queryString(params)}`)
}

export function getFinanceRewards(params) {
  return apiRequest(`/admin/finance/rewards${queryString(params)}`)
}
