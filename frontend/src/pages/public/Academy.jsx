import { Action, MarketGeometry, SectionHeading } from './PublicLayout'
import EnquiryForm from './EnquiryForm'
import Accordion from './Accordion'

const stages = [
  ['01', 'Foundations', 'Market understanding', 'Build a coherent understanding of markets and the foundations of a considered trading process.'],
  ['02', 'Execution', 'Strategy and risk discipline', 'Connect strategy with execution, risk management, and rules that support deliberate decisions.'],
  ['03', 'Development', 'Practice and review', 'Bring the process together through practice, reflection, and the development of professional habits.'],
]
const faqs = [
  ['What does the Academy fee cover?', 'The Academy fee covers the complete three-month course. Students pay for the full programme; optional evaluations are separately paid and are not included in the course fee.'],
  ['Are evaluations compulsory?', 'No. Academy may offer optional evaluation opportunities at programme milestones. Each milestone evaluation is an independent paid opportunity. Evaluations do not guarantee funded trading, employment, income, or investment returns.'],
  ['What happens after a successful evaluation?', 'Passing an evaluation and completing the applicable reward lifecycle can make a student eligible for early course completion. Early completion is optional. A successful student may continue attending the remaining course because the full programme has already been paid for.'],
  ['Can I participate in later milestones after passing?', 'Passing one milestone does not remove later milestone opportunities. Each opportunity requires its own evaluation fee and participation, subject to the applicable programme eligibility rules.'],
]
export default function Academy() {
  return <>
    <section className="pub-hero pub-wrap pub-product-hero"><div className="pub-hero-copy"><span className="pub-eyebrow">WOLVS Academy / Three-month trader development</span><h1>Learn the market.<br />Train the process.<br /><em>Build discipline.</em></h1><p>Move from fragmented learning toward a structured trading process. Develop your knowledge, approach to risk, and habits over a complete three-month programme.</p><Action to="/academy#enquire">Enquire about Academy</Action></div><MarketGeometry /><div className="pub-hero-foot"><span>EDUCATION FIRST. RISK ALWAYS.</span><span>THREE MONTHS / ONE STRUCTURED JOURNEY</span></div></section>
    <section className="pub-section pub-wrap pub-split" data-reveal><SectionHeading eyebrow="Who it’s for" title="A clearer way\nto learn.">For learners ready to replace scattered information with structure.</SectionHeading><ul className="pub-audience">{['Beginners seeking structured foundations', 'Self-taught traders with fragmented knowledge', 'Traders struggling with risk and consistency', 'Learners who want a disciplined training environment'].map(item => <li key={item}>{item}</li>)}</ul></section>
    <section className="pub-section pub-wrap" data-reveal><SectionHeading eyebrow="The programme journey" title="Progress with purpose.">Three high-level stages. A continuous focus on the trader behind the decisions.</SectionHeading><div className="pub-stages">{stages.map(([number, title, subtitle, copy]) => <article key={number}><span className="pub-stage-number">{number}</span><span className="pub-eyebrow">Month {number}</span><h3>{title}</h3><h4>{subtitle}</h4><p>{copy}</p></article>)}</div></section>
    <section className="pub-philosophy pub-section" data-reveal><div className="pub-wrap"><SectionHeading eyebrow="How Academy is different" title="Training beyond the chart." /><div className="pub-values">{[['Structured progression', 'Build understanding in a deliberate sequence.'], ['Risk-first thinking', 'Treat capital preservation as a core discipline.'], ['Practical execution', 'Connect learning with considered decisions.'], ['Review and accountability', 'Reflect on the process behind each decision.'], ['Professional habits', 'Develop routines that support disciplined practice.']].map(([title, copy]) => <article key={title}><h3>{title}</h3><p>{copy}</p></article>)}</div></div></section>
    <section className="pub-section pub-wrap pub-split" data-reveal><SectionHeading eyebrow="Programme clarity" title="Know what\nyou’re joining.">A complete course, with optional milestone evaluations kept separate.</SectionHeading><div className="pub-faq">{faqs.map(([question, answer]) => <Accordion key={question} question={question}>{answer}</Accordion>)}</div></section>
    <EnquiryForm />
  </>
}
