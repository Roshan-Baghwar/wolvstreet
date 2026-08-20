import apiRequest from './client'

export function getStudentEnrollments(studentId) {
  return apiRequest(`/enrollments?student_id=${encodeURIComponent(studentId)}`)
}

export function createEnrollment(payload) {
  return apiRequest('/enrollments', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
