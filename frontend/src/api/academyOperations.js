import apiRequest from './client'

export function getCohortSessions(cohortId) {
  return apiRequest(`/cohorts/${cohortId}/sessions`)
}

export function createCohortSession(cohortId, payload) {
  return apiRequest(`/cohorts/${cohortId}/sessions`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function getAcademySession(sessionId) {
  return apiRequest(`/academy/sessions/${sessionId}`)
}

export function updateAcademySessionStatus(sessionId, status) {
  return apiRequest(`/academy/sessions/${sessionId}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function getSessionRoster(sessionId) {
  return apiRequest(`/academy/sessions/${sessionId}/roster`)
}

export function createAttendance(sessionId, payload) {
  return apiRequest(`/academy/sessions/${sessionId}/attendance`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updateAttendance(attendanceId, payload) {
  return apiRequest(`/attendance/${attendanceId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function getStudentAttendance(studentId) {
  return apiRequest(`/students/${studentId}/attendance`)
}
