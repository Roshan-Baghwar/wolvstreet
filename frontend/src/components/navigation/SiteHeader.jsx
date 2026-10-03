import { useEffect, useRef, useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { ACCESS, PRIMARY_NAVIGATION } from '../../content/site'
import '../actions/actions.css'
import './SiteHeader.css'

// WOLVSTREET | Academy Lab Floor Mind | Desk About | [Access] — one quiet tier;
// the name lives below. Under 900px the navigation folds behind Menu.
export default function SiteHeader() {
  const [open, setOpen] = useState(false)
  const button = useRef(null)
  const close = () => setOpen(false)

  useEffect(() => {
    if (!open) return undefined
    const onKey = event => {
      if (event.key === 'Escape') {
        setOpen(false)
        button.current?.focus()
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [open])

  return (
    <header className="ws-header">
      <Link className="ws-mark" to="/" onClick={close}>WOLVSTREET</Link>
      <nav id="ws-navigation" className={`ws-nav${open ? ' is-open' : ''}`} aria-label="Primary">
        <ul>
          {PRIMARY_NAVIGATION.flatMap(group => group.links.map(([to, label], index) => (
            <li key={to} className={[
              index === 0 && group.id !== 'environments' && 'ws-nav-group-start',
              index === group.links.length - 1 && group.id === 'environments' && 'ws-nav-group-end',
            ].filter(Boolean).join(' ') || undefined}>
              <NavLink to={to} onClick={close}>{label}</NavLink>
            </li>
          )))}
        </ul>
      </nav>
      <NavLink className="ws-button ws-access" to={ACCESS.to} onClick={close}>{ACCESS.label}</NavLink>
      <button ref={button} type="button" className="ws-menu-button" aria-expanded={open} aria-controls="ws-navigation" onClick={() => setOpen(value => !value)}>
        {open ? 'Close' : 'Menu'}
      </button>
    </header>
  )
}
