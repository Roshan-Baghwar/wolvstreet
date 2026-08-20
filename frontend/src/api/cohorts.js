import apiRequest from './client'

export function getCohorts() {
  return apiRequest('/cohorts')
}
