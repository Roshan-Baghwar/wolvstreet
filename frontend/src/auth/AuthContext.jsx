/* oxlint-disable react/only-export-components -- auth provider and hook form one module */
import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { getCurrentAdmin, loginAdmin } from '../api/auth'
import { TOKEN_KEY, hasAdminAccess, signInAdministrator } from './adminSession'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [sessionExpired, setSessionExpired] = useState(false)
  useEffect(() => {
    const expire = () => { setAdmin(null); setSessionExpired(true) }
    window.addEventListener('wolvs:session-expired', expire)
    return () => window.removeEventListener('wolvs:session-expired', expire)
  }, [])
  const [admin, setAdmin] = useState(null)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let isCurrent = true
    const token = localStorage.getItem(TOKEN_KEY)

    if (!token) {
      setIsLoading(false)
      return () => {
        isCurrent = false
      }
    }

    async function validateSession() {
      try {
        const profile = await getCurrentAdmin()
        if (!isCurrent || localStorage.getItem(TOKEN_KEY) !== token) return
        if (hasAdminAccess(profile)) setAdmin(profile)
        else {
          localStorage.removeItem(TOKEN_KEY)
          setAdmin(null)
        }
      } catch (error) {
        if (isCurrent && error.status === 401 && localStorage.getItem(TOKEN_KEY) === token) {
          localStorage.removeItem(TOKEN_KEY)
        }
        if (isCurrent) setAdmin(null)
      } finally {
        if (isCurrent) setIsLoading(false)
      }
    }

    validateSession()

    return () => {
      isCurrent = false
    }
  }, [])

  async function login(email, password) {
    try {
      const profile = await signInAdministrator(email, password, {
        login: loginAdmin,
        fetchProfile: getCurrentAdmin,
        storage: localStorage,
      })
      setAdmin(profile)
      setSessionExpired(false)
      return profile
    } catch (error) {
      setAdmin(null)
      throw error
    }
  }

  function logout() {
    setSessionExpired(false)
    localStorage.removeItem(TOKEN_KEY)
    setAdmin(null)
  }

  const value = useMemo(
    () => ({
      admin,
      sessionExpired,
      isAuthenticated: Boolean(admin),
      isLoading,
      login,
      logout,
    }),
    [admin, isLoading, sessionExpired],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)

  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider.')
  }

  return context
}
