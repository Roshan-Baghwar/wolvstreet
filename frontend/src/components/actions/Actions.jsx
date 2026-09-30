import { Link } from 'react-router-dom'
import './actions.css'

// The C3 button: a solid rectangle, ink on bone and ultramarine on ink.
export function ButtonLink({ to, className = '', children, ...rest }) {
  return <Link to={to} className={`ws-button ${className}`.trim()} {...rest}>{children}</Link>
}

// The C3 text link: condensed caps over a 2px ultramarine rule.
export function TextLink({ to, arrow = true, className = '', children, ...rest }) {
  return (
    <Link to={to} className={`ws-text-link ${className}`.trim()} {...rest}>
      <span>{children}{arrow && <> <span aria-hidden="true">→</span></>}</span>
    </Link>
  )
}
