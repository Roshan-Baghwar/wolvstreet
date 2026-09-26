// The admin console is for administrators only. Signing in proves identity;
// the ADMIN role returned by /auth/me is what grants console access.
export const TOKEN_KEY = 'wolvs_access_token'
export const ADMIN_ACCESS_DENIED = 'This account does not have access to the admin console.'

export function hasAdminAccess(profile) {
  return profile?.status === 'active' && Array.isArray(profile.roles) && profile.roles.includes('admin')
}

export async function signInAdministrator(email, password, { login, fetchProfile, storage }) {
  const { access_token: accessToken } = await login(email, password)
  storage.setItem(TOKEN_KEY, accessToken)
  try {
    const profile = await fetchProfile()
    if (!hasAdminAccess(profile)) throw new Error(ADMIN_ACCESS_DENIED)
    return profile
  } catch (error) {
    storage.removeItem(TOKEN_KEY)
    throw error
  }
}
