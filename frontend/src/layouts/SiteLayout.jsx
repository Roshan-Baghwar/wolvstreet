import { useEffect, useRef } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { PAIR_COLUMNS, S_OFFSET } from '../components/brand/wordmarkGeometry'
import SiteFooter from '../components/navigation/SiteFooter'
import SiteHeader from '../components/navigation/SiteHeader'
import { useReveal } from '../hooks/useReveal'

// The wordmark geometry is exposed to every page as custom properties, so any
// section can align to the S line or the letter-pair columns.
const GRID = { '--ws-s-offset': S_OFFSET, '--ws-pair-columns': PAIR_COLUMNS }

export default function SiteLayout() {
  const { pathname } = useLocation()
  const main = useRef(null)
  useReveal(main, pathname)
  useEffect(() => { window.scrollTo(0, 0) }, [pathname])

  return (
    <div className="ws-site" style={GRID}>
      <a className="ws-skip" href="#main">Skip to content</a>
      <SiteHeader />
      <main id="main" className="ws-main" ref={main} tabIndex={-1}>
        <Outlet />
      </main>
      <SiteFooter />
    </div>
  )
}
