import apiRequest from './client'

export function getEnrollmentConsents(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/consents`)
}

export function createEnrollmentConsent(enrollmentId, payload) {
  return apiRequest(`/enrollments/${enrollmentId}/consents`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
