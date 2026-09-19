import { useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { CheckCircle2 } from 'lucide-react'
import { createLead } from '../../api/leads'
import InteractionArrow from './InteractionArrow'
import { publicLeadContext } from './publicLeadContext'

export default function EnquiryForm({ floor = false, mind = false, general = false, lab = false, career = false, roles = [], safetyNote = '' }) {
  const [searchParams] = useSearchParams()
  const requestedRole = roles.some(role => role.slug === searchParams.get('role')) ? searchParams.get('role') : roles[0]?.slug
  const busy = useRef(false)
  const [state, setState] = useState('idle')
  const [error, setError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  async function submit(event) {
    event.preventDefault()
    if (busy.current) return
    const form = event.currentTarget
    const data = new FormData(form)
    const payload = Object.fromEntries(['full_name', 'email', 'phone', 'message'].map(key => [key, String(data.get(key) || '').trim()]))
    const invalid = {}
    for (const [name, label] of [['full_name', 'your name'], ['email', 'a valid email address'], ['phone', 'your phone number']]) {
      if (!payload[name] || !form.elements.namedItem(name).validity.valid) invalid[name] = `Please enter ${label}.`
    }
    setFieldErrors(invalid)
    if (Object.keys(invalid).length) { form.elements.namedItem(Object.keys(invalid)[0]).focus(); return }
    busy.current = true
    setState('loading')
    setError('')
    try {
      const role = roles.find(item => item.slug === data.get('career_role'))
      await createLead({ ...payload, ...publicLeadContext(career ? 'career' : lab ? 'lab' : general ? data.get('interested_in') : floor ? 'wolvs_floor' : mind ? null : 'academy', payload.message, role?.title) })
      setState('success')
    } catch (err) { setError(err.message || 'We could not send your enquiry. Please try again.'); setState('error') }
    finally { busy.current = false }
  }
  function field(name, label, type, autoComplete, maxLength, placeholder) {
    return <div className="pub-field"><label htmlFor={`lead-${name}`}>{label}</label><input id={`lead-${name}`} name={name} type={type} autoComplete={autoComplete} placeholder={placeholder} required maxLength={maxLength} aria-invalid={Boolean(fieldErrors[name])} aria-describedby={fieldErrors[name] ? `lead-${name}-error` : undefined} onChange={() => setFieldErrors(previous => ({ ...previous, [name]: undefined }))} />{fieldErrors[name] && <p id={`lead-${name}-error`} className="pub-form-error">{fieldErrors[name]}</p>}</div>
  }
  return <section id={career ? 'apply' : 'enquire'} tabIndex={-1} className="pub-section pub-enquiry pub-wrap" data-reveal>
    <div><span className="pub-eyebrow">{career ? 'Careers / Expression of interest' : lab ? 'WOLVS Lab enquiry' : general ? 'Start a conversation' : floor || mind ? 'Be part of what comes next' : 'Your next step'}</span><h2>{career ? 'Tell us about your process.' : lab ? 'Prepare your next step.' : general ? 'What’s on\nyour mind?' : floor ? 'Stay close to\nwhat’s next.' : mind ? 'Make space for\nwhat matters.' : 'A better process\nstarts here.'}</h2><p>{career ? 'Select a planned role and summarise relevant experience, markets, risk discipline and evidence you could provide later. Do not paste sensitive account information.' : lab ? 'Tell us whether you are a current Academy student or graduate, and share your preparation goals. The team can discuss readiness and availability. Do not send account credentials or KYC documents.' : general ? 'Ask about Academy, WOLVS Lab, the upcoming Floor, or WOLVSTREET. Share your question and the team can contact you using your details.' : floor ? 'Register your interest in WOLVS Floor. We’ll use these details to contact you about the planned experience and availability.' : mind ? 'Register your interest in WOLVS Mind. We’ll use these details to contact you about the planned experience and availability.' : 'Tell us a little about yourself. Start a conversation about the three-month Academy programme and whether it fits your learning goals.'}</p><span className="pub-form-note">{career ? 'The team will review your expression of interest and may contact suitable candidates. No response timeline or interview is promised.' : floor || mind ? 'Registering interest does not reserve a place or confirm a launch date.' : 'An enquiry is a conversation, not an enrolment or payment.'}</span></div>
    <div className="pub-form-panel">{state === 'success' ? <div role="status" className="pub-success"><CheckCircle2 size={32} aria-hidden="true" /><h3>{career ? 'Your expression of interest is with us.' : floor || mind ? 'Your interest is registered.' : 'Your enquiry is with us.'}</h3><p>{career ? 'Thank you. The team will review it and contact suitable candidates. No interview or response deadline is guaranteed.' : 'Thank you. The WOLVSTREET team can contact you using the details you provided.'}</p></div> : <form onSubmit={submit} noValidate aria-busy={state === 'loading'}>
      {field('full_name', 'Full name', 'text', 'name', 200, 'Your name')}
      {field('email', 'Email address', 'email', 'email', 254, 'you@example.com')}
      {field('phone', 'Phone number', 'tel', 'tel', 40, 'Include your country code')}
      {general && <div className="pub-field"><label htmlFor="lead-interest">I’m interested in</label><select id="lead-interest" name="interested_in" defaultValue=""><option value="">General enquiry</option><option value="academy">WOLVS Academy</option><option value="lab">WOLVS Lab</option><option value="wolvs_floor">WOLVS Floor</option></select></div>}
      {career && <div className="pub-field"><label htmlFor="career-role">Planned role</label><select id="career-role" name="career_role" key={requestedRole} defaultValue={requestedRole}>{roles.map(role => <option key={role.slug} value={role.slug}>{role.title}</option>)}</select></div>}
      <div className="pub-field"><label htmlFor="lead-message">{career ? 'Experience summary' : 'What would you like us to know?'} <span>(optional)</span></label><textarea id="lead-message" name="message" rows={career ? 6 : 3} maxLength={career || lab || general ? 2940 : 3000} placeholder={career ? 'Relevant experience, markets, risk process, and redacted evidence you could provide later' : 'Your experience, goals, or questions'} /></div>
      {career && <p className="pub-form-note pub-careers-warning">{safetyNote}</p>}
      <p className="pub-form-note">By submitting, you ask WOLVSTREET to contact you about {career ? 'a planned career role' : lab ? 'WOLVS Lab' : general ? 'your enquiry' : floor ? 'Floor' : mind ? 'WOLVS Mind' : 'Academy'} using these details. Read our <Link to="/privacy-policy">Privacy Policy</Link>.</p>
      {error && <p className="pub-form-error" role="alert">{error}</p>}
      <button className="pub-action" type="submit" disabled={state === 'loading'}><span className="pub-action-label">{state === 'loading' ? 'Sending…' : career ? 'Send expression of interest' : floor || mind ? 'Register interest' : 'Send enquiry'}</span><InteractionArrow /></button>
      <span className="pub-sr-only" role="status">{state === 'loading' ? 'Sending your details. Please wait.' : ''}</span>
    </form>}</div>
  </section>
}
