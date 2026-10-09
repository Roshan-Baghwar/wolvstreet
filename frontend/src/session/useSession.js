import { createContext, useContext } from 'react'

export const SessionContext = createContext(null)

// The application host's session view (SessionProvider, mounted by AppLayout).
export function useSession() {
  const value = useContext(SessionContext)
  if (!value) throw new Error('useSession is only available inside the application layout')
  return value
}
