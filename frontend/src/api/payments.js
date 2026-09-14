import apiRequest from './client'

export function getEnrollmentPayments(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/payments`)
}
