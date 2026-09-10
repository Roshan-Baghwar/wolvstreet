import apiRequest from './client.js'

export function getLabMembership(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/lab-membership`)
}

export function createInitialLabOrder(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/lab-billing-orders/initial`, { method: 'POST' })
}

export function createLabRenewalOrder(enrollmentId) {
  return apiRequest(`/enrollments/${enrollmentId}/lab-billing-orders/renewal`, { method: 'POST' })
}

export function recordLabManualSettlement(orderId, amount, externalReference) {
  return apiRequest(`/lab-billing-orders/${orderId}/manual-settlement`, {
    method: 'POST', body: JSON.stringify({ amount, external_reference: externalReference }),
  })
}

export function createLabPaymentLink(orderId) {
  return apiRequest(`/lab-billing-orders/${orderId}/payment-link`, { method: 'POST' })
}

export function scheduleLabCancellation(subscriptionId) {
  return apiRequest(`/lab-subscriptions/${subscriptionId}/cancel-at-period-end`, { method: 'POST' })
}

export function undoLabCancellation(subscriptionId) {
  return apiRequest(`/lab-subscriptions/${subscriptionId}/undo-cancellation`, { method: 'POST' })
}

export function reconcileLabMemberships(apply = true) {
  return apiRequest(`/admin/lab-memberships/reconcile?apply=${apply}`, { method: 'POST' })
}
