import apiRequest from './client'

const query = params => new URLSearchParams(params || {}).toString()
export const getLegacyEvaluationCycles = (params, signal) => apiRequest(`/admin/legacy/evaluation-cycles?${query(params)}`, { signal })
export const getLegacyEvaluationCycle = (id, signal) => apiRequest(`/admin/legacy/evaluation-cycles/${id}`, { signal })
export const getLegacyEvaluationPayments = (params, signal) => apiRequest(`/admin/legacy/evaluation-payments?${query(params)}`, { signal })
export const getLegacyRewards = (params, signal) => apiRequest(`/admin/legacy/rewards?${query(params)}`, { signal })
