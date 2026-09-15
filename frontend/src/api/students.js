import apiRequest from './client'

export function getStudents() {
  return apiRequest('/students')
}

export function createStudent(student) {
  return apiRequest('/students', {
    method: 'POST',
    body: JSON.stringify(student),
  })
}

export function getStudent(studentId) {
  return apiRequest(`/students/${studentId}`)
}

export function getLabEligibility(studentId) {
  return apiRequest(`/students/${studentId}/lab-eligibility`)
}
