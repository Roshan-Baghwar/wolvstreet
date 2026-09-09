import apiRequest from './client'

export function getStudentEnrollments(studentId) {
  return apiRequest(`/enrollments?student_id=${encodeURIComponent(studentId)}`)
}

export function getEnrollmentReadiness(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/readiness`)
}

export function createEnrollment(payload) {
  return apiRequest('/enrollments', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function getEnrollmentManagement(params = {}) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== '' && value != null) query.set(key, value)
  })
  const suffix = query.toString()
  return apiRequest(`/enrollments/management${suffix ? `?${suffix}` : ''}`)
}
