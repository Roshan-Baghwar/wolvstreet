import apiRequest from './client'

export function getDashboardSummary() {
  return apiRequest('/admin/dashboard/summary')
}

export function getDashboardOperations() {
  return apiRequest('/admin/dashboard/operations')
}
