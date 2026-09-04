import apiRequest from './client'

export function getCohorts() {
  return apiRequest('/cohorts')
}

export function getCohort(cohortId) {
  return apiRequest(`/cohorts/${cohortId}`)
}

export function createCohort(payload) {
  return apiRequest('/cohorts', { method: 'POST', body: JSON.stringify(payload) })
}

export function updateCohort(cohortId, payload) {
  return apiRequest(`/cohorts/${cohortId}`, { method: 'PATCH', body: JSON.stringify(payload) })
}

export function getCohortSummary(cohortId) {
  return apiRequest(`/cohorts/${cohortId}/summary`)
}

export function getCohortSummaries() {
  return apiRequest('/cohorts/management/summaries')
}
