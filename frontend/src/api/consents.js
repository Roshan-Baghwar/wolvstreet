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

export function uploadConsentDocument(enrollmentId, documentType, document, ipAddress = null) {
  const body = new FormData()
  body.append('document_type', documentType)
  body.append('document', document)
  if (ipAddress) body.append('ip_address', ipAddress)
  return apiRequest(`/enrollments/${enrollmentId}/consents/upload`, { method: 'POST', body })
}

export function getConsentDocument(consentId) {
  return apiRequest(`/consents/${consentId}/document`, { responseType: 'blob' })
}
