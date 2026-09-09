import apiRequest from './client.js'

export function getEnrollmentConsents(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/consents`)
}

export function getPublishedConsentTemplates() {
  return apiRequest('/consent-templates?status=published')
}

export function uploadConsentDocument(enrollmentId, documentType, templateVersionId, document, ipAddress = null) {
  const body = new FormData()
  body.append('document_type', documentType)
  body.append('template_version_id', templateVersionId)
  body.append('document', document)
  if (ipAddress) body.append('ip_address', ipAddress)
  return apiRequest(`/enrollments/${enrollmentId}/consents/upload`, { method: 'POST', body })
}

export function verifyConsent(consentId) {
  return apiRequest(`/consents/${consentId}/verify`, { method: 'POST' })
}

export function rejectConsent(consentId, reason) {
  return apiRequest(`/consents/${consentId}/reject`, { method: 'POST', body: JSON.stringify({ reason }) })
}

export function getConsentDocument(consentId) {
  return apiRequest(`/consents/${consentId}/document`, { responseType: 'blob' })
}

export function getConsentTemplateDocument(templateId) {
  return apiRequest(`/consent-templates/${templateId}/document`, { responseType: 'blob' })
}
