import apiRequest from './client.js'

export function getEnrollmentConsents(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/consents`)
}

export function getPublishedConsentTemplates() {
  return apiRequest('/consent-templates?status=published')
}

export function listConsentTemplates({ documentType = '', status = '', limit = 200, offset = 0 } = {}) {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  if (documentType) params.set('document_type', documentType)
  if (status) params.set('status', status)
  return apiRequest(`/consent-templates?${params}`)
}

export function createConsentTemplate({ documentType, title, version, effectiveDate, document }) {
  const body = new FormData()
  body.append('document_type', documentType)
  body.append('title', title)
  body.append('version', version)
  if (effectiveDate) body.append('effective_date', `${effectiveDate}T00:00:00`)
  body.append('document', document)
  return apiRequest('/consent-templates', { method: 'POST', body })
}

export function publishConsentTemplate(templateId, expectedPublishedId = 'none') {
  const expected = encodeURIComponent(expectedPublishedId || 'none')
  return apiRequest(`/consent-templates/${templateId}/publish?expected_published_id=${expected}`, { method: 'POST' })
}

export function retireConsentTemplate(templateId) {
  return apiRequest(`/consent-templates/${templateId}/retire`, { method: 'POST' })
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
