import apiRequest from './client'

export const getAcademyBilling = (enrollmentId) => apiRequest(`/enrollments/${enrollmentId}/academy-billing`)
export const createAcademyBillingOrder = (enrollmentId) => apiRequest(`/enrollments/${enrollmentId}/academy-billing-orders`, { method: 'POST' })
export const settleAcademyBillingManually = (orderId, externalReference) => apiRequest(`/academy-billing-orders/${orderId}/manual-settlement`, { method: 'POST', body: JSON.stringify({ external_reference: externalReference }) })
export const createAcademyBillingLink = (orderId) => apiRequest(`/academy-billing-orders/${orderId}/payment-link`, { method: 'POST' })
