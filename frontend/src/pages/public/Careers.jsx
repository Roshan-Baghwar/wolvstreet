import { Action, SectionHeading } from './PublicLayout'
import Accordion from './Accordion'
import EnquiryForm from './EnquiryForm'
import { careerRoles, careersSafetyNote, careersDisclaimer, careersFaqs } from './careersContent'

const baseline = ['At least 2 years of practical trading experience', 'Experience across one or more of Forex, CFDs, global markets, Futures or funded-account environments', 'Strong risk management, position sizing and drawdown control', 'A documented or demonstrable trading process', 'Trading-journal and performance-record discipline', 'Understanding of leverage and account protection', 'Professional conduct, emotional discipline and honest communication about losses', 'Willingness to work within strict company rules', 'No assured-return or gambling mentality', 'No mandatory degree; demonstrable competence, communication and discipline matter']

export default function Careers() {
  return <>
    <section className="pub-wrap pub-page-intro pub-careers-intro"><span className="pub-eyebrow">Careers / Early expressions of interest</span><h1>Build disciplined traders.<br />Build WOLVSTREET.</h1><p>We are assembling the people who may teach, guide, operate and trade within the WOLVSTREET ecosystem. These openings are planned; interview dates, salaries and joining dates are not yet final.</p></section>
    <section className="pub-philosophy pub-section" data-reveal><div className="pub-wrap pub-split"><SectionHeading eyebrow="Shared baseline" title="Process, evidence and professional discipline.">Experience in every market is not required. Demonstrable competence and conduct matter more than a mandatory degree.</SectionHeading><ul className="pub-audience">{baseline.map(item => <li key={item}>{item}</li>)}</ul></div></section>
    <section className="pub-section pub-wrap" data-reveal><SectionHeading eyebrow="Planned openings" title="Three roles. Clear responsibilities.">Review each draft role and send an early expression of interest. Submission does not guarantee an interview.</SectionHeading><div className="pub-career-list">{careerRoles.map(role => <article id={role.slug} key={role.slug} className="pub-career-role"><div className="pub-career-role-head"><div><span className="pub-eyebrow">{role.status}</span><h2>{role.title}</h2><p>{role.purpose}</p></div><Action to={`/careers?role=${role.slug}#apply`}>Express interest</Action></div><div className="pub-career-columns"><section><h3>Responsibilities</h3><ul>{role.responsibilities.map(item => <li key={item}>{item}</li>)}</ul></section><section><h3>Requirements</h3><ul>{role.requirements.map(item => <li key={item}>{item}</li>)}</ul></section><section><h3>Preferred evidence</h3><ul>{role.evidence.map(item => <li key={item}>{item}</li>)}</ul><p className="pub-callout">{role.note}</p></section></div></article>)}</div></section>
    <section className="pub-section pub-wrap pub-split" data-reveal><SectionHeading eyebrow="Careers FAQ" title="Before you express interest." /><div className="pub-faq">{careersFaqs.map(([question, answer]) => <Accordion key={question} question={question}>{answer}</Accordion>)}</div></section>
    <aside className="pub-wrap pub-careers-safety" aria-label="Applicant credential safety"><p>{careersSafetyNote}</p></aside>
    <EnquiryForm career roles={careerRoles} safetyNote={careersSafetyNote} />
    <aside className="pub-wrap pub-academy-disclaimer" aria-label="Careers early-interest disclaimer"><p>{careersDisclaimer}</p></aside>
  </>
}
