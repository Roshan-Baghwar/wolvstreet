import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { Menu, X } from 'lucide-react'
import InteractionArrow from './InteractionArrow'
import { labPrice } from './labContent'
import './Public.css'
import './PublicMotion.css'
import './PublicPages.css'
import { business, headerLinks, footerGroups, publicMetadata, publicRouteAccent } from './publicConfig'

function BrandWordmark() {
  return <Link to="/" className="pub-wordmark" aria-label="WOLVSTREET home">WOLVSTREET<i aria-hidden="true" /></Link>
}

export function Action({ to, children, secondary = false }) {
  return <Link className={`pub-action${secondary ? ' pub-action-secondary' : ''}`} to={to}><span className="pub-action-label">{children}</span><InteractionArrow /></Link>
}

export function SectionHeading({ eyebrow, title, children }) {
  return <div className="pub-section-heading"><span className="pub-eyebrow">{eyebrow}</span><h2>{title.replaceAll('\\n', '\n')}</h2>{children && <p>{children}</p>}</div>
}

export function MarketGeometry({ floor = false }) {
  return <div className={`pub-geometry ${floor ? 'pub-geometry-floor' : ''}`} aria-hidden="true">
    <div className="pub-orbit pub-orbit-one" /><div className="pub-orbit pub-orbit-two" />
    <svg viewBox="0 0 600 380" fill="none"><path className="pub-chart-shadow" d="M0 300H65L110 235H175L210 270L280 165H350L390 200L455 95H515L560 45H600" /><path className="pub-chart" d="M0 300H65L110 235H175L210 270L280 165H350L390 200L455 95H515L560 45H600" /><circle cx="455" cy="95" r="7" /></svg>
    <div className="pub-geometry-label">{floor ? 'PREPARE / EXECUTE / REVIEW' : 'KNOWLEDGE / DISCIPLINE / EXECUTION'}</div>
  </div>
}

export function ProductCard({ floor = false, lab = false, mind = false, desk = false }) {
  const ref = useRef(null)
  const frame = useRef(null)
  useEffect(() => () => cancelAnimationFrame(frame.current), [])
  function move(event) {
    if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const { clientX, clientY } = event
    cancelAnimationFrame(frame.current)
    frame.current = requestAnimationFrame(() => {
      const box = ref.current.getBoundingClientRect()
      const x = Math.max(0, Math.min(1, (clientX - box.left) / box.width)) - 0.5
      const y = Math.max(0, Math.min(1, (clientY - box.top) / box.height)) - 0.5
      const range = floor || mind || desk ? 4 : 3
      ref.current.style.setProperty('--light-x', `${x * 180}px`)
      ref.current.style.setProperty('--light-y', `${y * 150}px`)
      ref.current.style.setProperty('--tilt-x', `${-y * range}deg`)
      ref.current.style.setProperty('--tilt-y', `${x * range}deg`)
      ref.current.style.setProperty('--depth-x', `${x * 8}px`)
      ref.current.style.setProperty('--depth-y', `${y * 8}px`)
    })
  }
  function reset() {
    cancelAnimationFrame(frame.current)
    ref.current.removeAttribute('style')
  }
  return <Link ref={ref} to={desk ? '/desk' : mind ? '/mind' : lab ? '/lab' : floor ? '/floor' : '/academy'} className={`pub-product ${desk ? 'pub-desk' : mind ? 'pub-mind' : lab ? 'pub-lab' : floor ? 'pub-cool' : ''}`} onPointerMove={move} onPointerLeave={reset} onPointerCancel={reset} onBlur={reset}>
    <div className="pub-card-top"><span className="pub-eyebrow">{desk ? '04 / Internal operation' : mind ? '04 / Trader mindset' : lab ? '02 / Funded trader preparation' : floor ? '03 / Guided trading' : '01 / Education'}</span><span className="pub-status">{desk ? 'Planned / Internal' : mind || floor ? 'Coming soon' : lab ? labPrice : 'Three-month programme'}</span></div>
    <div className="pub-card-art" aria-hidden="true">{floor || mind || desk ? <div className="pub-floor-grid" /> : [1, 2, 3].map(n => <span key={n}><small>0{n}</small></span>)}<b>{desk ? 'CONTROL.' : mind ? 'CLARITY.' : lab ? 'REFINE.' : floor ? 'FOCUS.' : 'EVOLVE.'}</b></div>
    <h3>WOLVS <span>{desk ? 'Desk' : mind ? 'Mind' : lab ? 'Lab' : floor ? 'Floor' : 'Academy'}</span></h3>
    <p>{desk ? 'A planned internal operation and career pathway for selected professional traders under company risk controls-not a customer product.' : mind ? 'A planned environment for building composure, clarity, and deliberate decision-making around the trading process.' : lab ? 'For current Academy students and graduates: risk systems, accountability and payout readiness for independent third-party evaluations.' : floor ? 'A guided trading environment for traders seeking structure, accountability, disciplined execution, and consistency.' : 'A structured three-month programme designed to develop trading knowledge, risk discipline, execution, and professional habits.'}</p>
    <div className="pub-card-link"><span className="pub-action-label">{desk ? 'Explore WOLVS Desk' : mind ? 'Discover WOLVS Mind' : lab ? 'Explore WOLVS Lab' : floor ? 'Discover the Floor' : 'Explore Academy'}</span><InteractionArrow /></div>
  </Link>
}



export default function PublicLayout() {
  const location = useLocation()
  const [menu, setMenu] = useState(false)
  const [scrolled, setScrolled] = useState(false)
  const menuButton = useRef(null)
  const site = useRef(null)
  const main = useRef(null)
  const previousPath = useRef(location.pathname)
  useEffect(() => {
    const update = () => setScrolled(window.scrollY > 24)
    update()
    window.addEventListener('scroll', update, { passive: true })
    return () => window.removeEventListener('scroll', update)
  }, [])
  useEffect(() => {
    setMenu(false)
    const [title, description] = publicMetadata[location.pathname] || ['Page not found — WOLVSTREET', 'Explore the WOLVSTREET ecosystem.']
    const oldTitle = document.title
    const meta = document.querySelector('meta[name="description"]')
    const oldDescription = meta?.content
    document.title = title
    if (meta) meta.content = description
    return () => { document.title = oldTitle; if (meta) meta.content = oldDescription }
  }, [location.pathname])
  useEffect(() => {
    const target = location.hash && document.getElementById(location.hash.slice(1))
    if (target) {
      target.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth' })
      target.focus({ preventScroll: true })
    } else {
      window.scrollTo(0, 0)
      if (previousPath.current !== location.pathname) main.current?.focus({ preventScroll: true })
    }
    previousPath.current = location.pathname
  }, [location.pathname, location.hash, location.key])
  useEffect(() => {
    // Content is visible by default; observation only adds a one-time reveal.
    if (!('IntersectionObserver' in window)) return
    const observer = new IntersectionObserver(entries => entries.forEach(entry => {
      if (entry.isIntersecting) { entry.target.classList.add('pub-visible'); observer.unobserve(entry.target) }
    }), { threshold: 0.08 })
    site.current.querySelectorAll('[data-reveal]').forEach(node => observer.observe(node))
    return () => observer.disconnect()
  }, [location.pathname])
  useEffect(() => {
    const update = () => site.current?.setAttribute('data-paused', String(document.hidden))
    update()
    document.addEventListener('visibilitychange', update)
    return () => document.removeEventListener('visibilitychange', update)
  }, [])
  return <div ref={site} className={`pub-site ${location.pathname === '/floor' ? 'pub-cool' : location.pathname === '/mind' ? 'pub-mind' : ''}`} data-route-accent={publicRouteAccent(location.pathname)}>
    <a className="pub-skip" href="#public-main">Skip to content</a>
    <header className={`pub-header ${scrolled ? 'pub-header-scrolled' : ''}`} onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setMenu(false) }} onKeyDown={event => { if (event.key === 'Escape' && menu) { setMenu(false); menuButton.current?.focus() } }}>
      <div className="pub-nav-row"><BrandWordmark />
        <button ref={menuButton} className="pub-menu-toggle" aria-label={menu ? 'Close navigation' : 'Open navigation'} aria-expanded={menu} aria-controls="public-navigation" onClick={() => setMenu(!menu)}>{menu ? <X /> : <Menu />}</button>
        <nav id="public-navigation" className={menu ? 'pub-nav pub-nav-open' : 'pub-nav'} aria-label="Public navigation">{headerLinks.map(([to, label]) => <NavLink key={to} className="pub-nav-link" to={to} onClick={() => setMenu(false)}>{label}</NavLink>)}<Link className="pub-nav-cta" to="/contact#enquire" onClick={() => setMenu(false)}><span className="pub-action-label">Enquire</span><InteractionArrow /></Link></nav>
      </div>
    </header>
    <main id="public-main" ref={main} tabIndex={-1}><Outlet /></main>
    <footer className="pub-footer"><div className="pub-wrap"><div className="pub-footer-top"><div className="pub-footer-brand"><BrandWordmark /><p>Capital. Discipline. Execution.</p><a href={`mailto:${business.email}`}>{business.email}</a></div><div className="pub-footer-groups">{footerGroups.map(([label, links]) => <nav key={label} aria-label={label}><h2>{label}</h2>{links.map(([to, text]) => <Link key={to} to={to}>{text}</Link>)}</nav>)}</div></div><div className="pub-footer-bottom"><span>© {new Date().getFullYear()} WOLVSTREET</span><p>Trading involves substantial risk of loss. Education and structured practice do not guarantee profits. You remain responsible for your trading decisions and capital.</p></div></div></footer>
  </div>
}
