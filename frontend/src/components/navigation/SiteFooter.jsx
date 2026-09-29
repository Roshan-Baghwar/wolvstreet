import { Link } from 'react-router-dom'
import { FOOTER_NOTE } from '../../content/site'
import './SiteFooter.css'

export default function SiteFooter() {
  return (
    <footer className="ws-footer ws-on-ink">
      <Link className="ws-footer-mark" to="/">WOLVSTREET</Link>
      <p>{FOOTER_NOTE}</p>
    </footer>
  )
}
