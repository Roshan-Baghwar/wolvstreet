import { Link, useSearchParams } from 'react-router-dom'
import { Mail } from 'lucide-react'
import InteractionArrow from './InteractionArrow'
import { business } from './publicConfig'

// Online enquiry capture (the legacy Lead API) was retired in the Phase 2
// clean-slate reset. Until a V2 enquiry flow exists, this section points
// visitors to the WOLVSTREET mailbox instead of a form that cannot submit.
export default function EnquiryForm({ floor = false, mind = false, general = false, lab = false, career = false, roles = [], safetyNote = '' }) {
  const [searchParams] = useSearchParams()
  const requestedRole = roles.find(role => role.slug === searchParams.get('role')) || roles[0]
  const subject = career ? `Career: ${requestedRole?.title || 'Expression of interest'}` : lab ? 'WOLVS Lab enquiry' : floor ? 'WOLVS Floor interest' : mind ? 'WOLVS Mind interest' : general ? 'General enquiry' : 'WOLVS Academy enquiry'
  const mailto = `mailto:${business.email}?subject=${encodeURIComponent(subject)}`
  return <section id={career ? 'apply' : 'enquire'} tabIndex={-1} className="pub-section pub-enquiry pub-wrap" data-reveal>
    <div><span className="pub-eyebrow">{career ? 'Careers / Expression of interest' : lab ? 'WOLVS Lab enquiry' : general ? 'Start a conversation' : floor || mind ? 'Be part of what comes next' : 'Your next step'}</span><h2>{career ? 'Tell us about your process.' : lab ? 'Prepare your next step.' : general ? 'What’s on\nyour mind?' : floor ? 'Stay close to\nwhat’s next.' : mind ? 'Make space for\nwhat matters.' : 'A better process\nstarts here.'}</h2><p>{career ? 'Summarise relevant experience, markets, risk discipline and evidence you could provide later. Do not send sensitive account information.' : lab ? 'Share your preparation goals and questions about WOLVS Lab. Do not send account credentials or KYC documents.' : general ? 'Ask about Academy, WOLVS Lab, the upcoming Floor, or WOLVSTREET. Share your question and the team can reply by email.' : floor ? 'Register your interest in WOLVS Floor. We’ll use your email to contact you about the planned experience and availability.' : mind ? 'Register your interest in WOLVS Mind. We’ll use your email to contact you about the planned experience and availability.' : 'Tell us a little about yourself and your learning goals, and the team can reply by email.'}</p><span className="pub-form-note">{career ? 'The team will review your expression of interest and may contact suitable candidates. No response timeline or interview is promised.' : floor || mind ? 'Registering interest does not reserve a place or confirm a launch date.' : 'An enquiry is a conversation, not an enrolment or payment.'}</span></div>
    <div className="pub-form-panel"><div role="note" className="pub-success"><Mail size={32} aria-hidden="true" /><h3>Write to the WOLVSTREET team</h3><p>Email <a href={mailto}>{business.email}</a>{career && requestedRole ? ` with the subject “${subject}”` : ''}. Our listed email is provisional.</p>
      {career && safetyNote && <p className="pub-form-note pub-careers-warning">{safetyNote}</p>}
      <p className="pub-form-note">By writing to us, you ask WOLVSTREET to contact you using the details you send. Read our <Link to="/privacy-policy">Privacy Policy</Link>.</p>
      <a className="pub-action" href={mailto}><span className="pub-action-label">{career ? 'Email your expression of interest' : floor || mind ? 'Register interest by email' : 'Send an email'}</span><InteractionArrow /></a>
    </div></div>
  </section>
}
