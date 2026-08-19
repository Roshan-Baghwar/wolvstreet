import apiRequest from './client'

export function getDashboardSummary() {
  return apiRequest('/admin/dashboard/summary')
}
