import apiRequest from './client'

export function listProducts() {
  return apiRequest('/products')
}

export const getProducts = listProducts

export function getProduct(productId) {
  return apiRequest(`/products/${productId}`)
}

export function createProduct(payload) {
  return apiRequest('/products', { method: 'POST', body: JSON.stringify(payload) })
}

export function updateProduct(productId, payload) {
  return apiRequest(`/products/${productId}`, { method: 'PATCH', body: JSON.stringify(payload) })
}

export function getProductSummary(productId) {
  return apiRequest(`/products/${productId}/summary`)
}

export function getProductManagementSummaries() {
  return apiRequest('/products/management/summaries')
}
