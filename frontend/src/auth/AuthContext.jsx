/* oxlint-disable react/only-export-components -- auth provider and hook form one module */
import { createContext, useContext, useEffect, useMemo, useState } from 'react'
import { getCurrentAdmin, loginAdmin } from '../api/auth'

const TOKEN_KEY = 'wolvs_access_token'
const AuthContext = createContext(null)

export function AuthProvider({ children }) {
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
        if (isCurrent) setAdmin(profile)
      } catch (error) {
        if (error.status === 401) {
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
    const { access_token: accessToken } = await loginAdmin(email, password)
    localStorage.setItem(TOKEN_KEY, accessToken)

    try {
      const profile = await getCurrentAdmin()
      setAdmin(profile)
      return profile
    } catch (error) {
      localStorage.removeItem(TOKEN_KEY)
      setAdmin(null)
      throw error
    }
  }

  function logout() {
    localStorage.removeItem(TOKEN_KEY)
    setAdmin(null)
  }

  const value = useMemo(
    () => ({
      admin,
      isAuthenticated: Boolean(admin),
      isLoading,
      login,
      logout,
    }),
    [admin, isLoading],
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
