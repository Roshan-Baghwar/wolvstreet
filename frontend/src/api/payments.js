import apiRequest from './client'

export function getEnrollmentPayments(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/payments`)
}

export function createManualPayment(enrollmentId, payload) {
  return apiRequest(`/enrollments/${enrollmentId}/payments`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function updatePaymentStatus(paymentId, payload) {
  return apiRequest(`/payments/${paymentId}/status`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  })
}

export function createPaymentLink(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/payments/link`, { method: 'POST' })
}
