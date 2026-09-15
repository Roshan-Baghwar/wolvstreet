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

export function getAcademyLifecycle(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/academy-lifecycle`)
}

export function completeAcademyEnrollment(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/complete`, { method: 'POST' })
}

export function withdrawAcademyEnrollment(enrollmentId, reason) {
  return apiRequest(`/enrollments/${enrollmentId}/withdraw`, {
    method: 'POST', body: JSON.stringify({ reason }),
  })
}

export function reconcileAcademyLifecycle(enrollmentId, apply = false) {
  return apiRequest(`/admin/academy-lifecycle/reconcile?apply=${apply}&enrollment_id=${encodeURIComponent(enrollmentId)}`, { method: 'POST' })
}

export function reconcileAcademyLegacyTerm(enrollmentId, scheduledStart, scheduledEnd, reason) {
  return apiRequest(`/enrollments/${enrollmentId}/academy-lifecycle/reconcile-term`, {
    method: 'POST',
    body: JSON.stringify({ scheduled_start: scheduledStart, scheduled_end: scheduledEnd, reason }),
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
