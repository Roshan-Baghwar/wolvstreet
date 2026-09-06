import { Link } from 'react-router-dom'
import { PageIntro } from './About'
import { business } from './publicConfig'
import { legalContent } from './legalContent'

export default function LegalPage({ policy }) {
  const content = legalContent[policy]
  return <><PageIntro eyebrow="Information / Policies" title={content.title}>{content.intro}</PageIntro><article className="pub-wrap pub-legal"><p className="pub-policy-date">Last updated: <time dateTime={business.policyUpdated}>6 September 2026</time></p><nav className="pub-legal-index" aria-label={`${content.title} contents`}>{content.sections.map(([title], index) => <a key={title} href={`#policy-${index + 1}`}>{index + 1}. {title}</a>)}</nav>{content.sections.map(([title, text], index) => <section id={`policy-${index + 1}`} tabIndex={-1} key={title}><h2>{index + 1}. {title}</h2><p>{text}</p></section>)}<section><h2>Contact</h2><p>For questions or requests, use our <Link to="/contact">contact form</Link> or write to <a href={`mailto:${business.email}`}>{business.email}</a>. The listed email is provisional; the enquiry form provides another way to reach the team.</p></section><nav className="pub-policy-links" aria-label="Related policies"><Link to="/terms-and-conditions">Terms and Conditions</Link><Link to="/privacy-policy">Privacy Policy</Link><Link to="/refund-policy">Refund Policy</Link><Link to="/risk-disclosure">Risk Disclosure</Link></nav></article></>
}
