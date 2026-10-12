import { Link } from 'react-router-dom'
import { appUrl, isCrossOrigin, isSiteCrossOrigin, siteUrl } from '../../app/appUrl'
import './actions.css'

// The C3 button: a solid rectangle, ink on bone and ultramarine on ink.
export function ButtonLink({ to, className = '', children, ...rest }) {
  return <Link to={to} className={`ws-button ${className}`.trim()} {...rest}>{children}</Link>
}

// The C3 button into the application host: a router link on the same
// origin, a plain link when the application is on its own host (appUrl).
// `to` is a fixed internal path, never a value from the address bar.
export function AppButtonLink({ to, className = '', children, ...rest }) {
  const classes = `ws-button ${className}`.trim()
  return isCrossOrigin()
    ? <a href={appUrl(to)} className={classes} {...rest}>{children}</a>
    : <Link to={to} className={classes} {...rest}>{children}</Link>
}

// The C3 text link: condensed caps over a 2px ultramarine rule.
export function TextLink({ to, arrow = true, className = '', children, ...rest }) {
  return (
    <Link to={to} className={`ws-text-link ${className}`.trim()} {...rest}>
      <span>{children}{arrow && <> <span aria-hidden="true">→</span></>}</span>
    </Link>
  )
}

// A text link into the application host: a router link on the same origin,
// a plain link when the application is on its own host (appUrl).
export function AppTextLink({ to, arrow = true, className = '', children, ...rest }) {
  const label = <span>{children}{arrow && <> <span aria-hidden="true">→</span></>}</span>
  const classes = `ws-text-link ${className}`.trim()
  return isCrossOrigin()
    ? <a href={appUrl(to)} className={classes} {...rest}>{label}</a>
    : <Link to={to} className={classes} {...rest}>{label}</Link>
}

// A text link from the application host to the public site: a router link on
// the same origin, a plain link when the public site is on its own host
// (siteUrl). `origin` defaults to VITE_SITE_ORIGIN.
export function SiteTextLink({ to, origin, arrow = true, className = '', children, ...rest }) {
  const label = <span>{children}{arrow && <> <span aria-hidden="true">→</span></>}</span>
  const classes = `ws-text-link ${className}`.trim()
  return isSiteCrossOrigin(origin)
    ? <a href={siteUrl(to, origin)} className={classes} {...rest}>{label}</a>
    : <Link to={to} className={classes} {...rest}>{label}</Link>
}
