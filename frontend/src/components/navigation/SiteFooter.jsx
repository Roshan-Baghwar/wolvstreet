import { Link } from 'react-router-dom'
import { FOOTER_NAVIGATION, FOOTER_NOTE } from '../../content/site'
import './SiteFooter.css'

// The ink footer: the mark, the site's structure, and the conduct note.
export default function SiteFooter() {
  return (
    <footer className="ws-footer ws-on-ink">
      <div className="ws-footer-top">
        <Link className="ws-footer-mark" to="/">WOLVSTREET</Link>
        <nav className="ws-footer-nav" aria-label="Footer">
          {FOOTER_NAVIGATION.map(group => (
            <div key={group.id}>
              <p className="ws-info" id={`footer-${group.id}`}>{group.label}</p>
              <ul aria-labelledby={`footer-${group.id}`}>
                {group.links.map(([to, label]) => <li key={to}><Link to={to}>{label}</Link></li>)}
              </ul>
            </div>
          ))}
        </nav>
      </div>
      <p className="ws-footer-note">{FOOTER_NOTE}</p>
    </footer>
  )
}
