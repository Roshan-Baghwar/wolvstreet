import { useEffect, useRef } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import AppHeader from '../components/navigation/AppHeader'
import { useIntentEntry } from '../intent/useIntentEntry'
import { SessionProvider } from '../session/SessionProvider'
import './AppLayout.css'

// The application host's shell (app.wolvstreet.com, UX DD-18): the same
// visual language as the public site, an operational header, no public
// navigation or footer. Only this layout holds the session view; the public
// SiteLayout never reads authentication state. Application pages are
// noindex (UX §16.4). An intent-bearing entry (D-18) is read here, on any
// application route.
export default function AppLayout() {
  const { pathname } = useLocation()
  const main = useRef(null)
  useIntentEntry()
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])
  useEffect(() => {
    const meta = document.createElement('meta')
    meta.name = 'robots'
    meta.content = 'noindex'
    document.head.append(meta)
    return () => meta.remove()
  }, [])

  return (
    <SessionProvider>
      <div className="ws-site ws-app">
        <a className="ws-skip" href="#main">Skip to content</a>
        <AppHeader />
        <main id="main" className="ws-main" ref={main} tabIndex={-1}>
          <Outlet />
        </main>
      </div>
    </SessionProvider>
  )
}
