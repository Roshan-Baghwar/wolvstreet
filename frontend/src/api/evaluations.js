import apiRequest from './client'

const post = (path, body) => apiRequest(path, { method: 'POST', ...(body ? { body: JSON.stringify(body) } : {}) })
const patch = (path, body) => apiRequest(path, { method: 'PATCH', body: JSON.stringify(body) })
export const getEvaluations = (params, signal) => apiRequest(`/admin/evaluations?${new URLSearchParams(params)}`, { signal })
export const getEvaluationLifecycle = (id, signal) => apiRequest(`/enrollments/${id}/evaluation-lifecycle`, { signal })
export const createEvaluationPayment = (id, number) => post(`/enrollments/${id}/evaluation-opportunities/${number}/payment`)
export const recordEvaluationPayment = (id, body) => patch(`/evaluation-payments/${id}/status`, body)
export const createEvaluationCycle = (id, number) => post(`/enrollments/${id}/evaluation-opportunities/${number}/cycle`)
export const createEvaluationAttempt = (id, body) => post(`/evaluation-cycles/${id}/evaluations`, body)
export const updateEvaluationAttempt = (id, body) => patch(`/evaluations/${id}/status`, body)
export const createEvaluationReward = (id, body) => post(`/evaluation-cycles/${id}/reward`, body)
export const disburseEvaluationReward = (id) => patch(`/rewards/${id}/disburse`, {})
export const completeAcademy = (id) => post(`/enrollments/${id}/complete`)
