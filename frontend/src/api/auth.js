import apiRequest from './client'

export function loginAdmin(email, password) {
  return apiRequest('/auth/login', {
    method: 'POST',
    body: JSON.stringify({
      email,
      password,
    }),
  })
}

export function getCurrentAdmin() {
  return apiRequest('/auth/me')
}