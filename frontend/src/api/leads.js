import apiRequest from './client.js'

export function getLeads() {
  return apiRequest('/leads')
}

export function updateLeadStatus(leadId, status) {
  return apiRequest(`/leads/${leadId}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  })
}

export function convertLeadToStudent(leadId) {
  return apiRequest(`/leads/${leadId}/convert`, {
    method: 'POST',
  })
}

export function createLead(payload) {
  return apiRequest('/leads', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
