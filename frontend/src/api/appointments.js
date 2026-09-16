import apiRequest from './client.js'

const queryString = (filters = {}) => {
  const query = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== '' && value != null) query.set(key, String(value))
  })
  const value = query.toString()
  return value ? `?${value}` : ''
}

export const listAppointments = filters => apiRequest(`/admin/appointments${queryString(filters)}`)
export const scheduleAppointment = (leadId, payload) => apiRequest(`/admin/leads/${leadId}/appointments`, { method: 'POST', body: JSON.stringify(payload) })
export const updateAppointmentStatus = (appointmentId, status) => apiRequest(`/admin/appointments/${appointmentId}/status`, { method: 'PATCH', body: JSON.stringify({ status }) })
export const rescheduleAppointment = (appointmentId, payload) => apiRequest(`/admin/appointments/${appointmentId}/reschedule`, { method: 'POST', body: JSON.stringify(payload) })
