import { Action, MarketGeometry, SectionHeading } from './PublicLayout'
import EnquiryForm from './EnquiryForm'
import Accordion from './Accordion'
import { academyFaqs, academyDisclaimer } from './academyContent'
import { labPrice } from './labContent'

const curriculum = [
  ['01', 'Markets covered', 'Foundations and instruments', 'Financial-market fundamentals, Forex market structure, CFD mechanics and leveraged-product risks, XAU/USD analysis and trading concepts, and Futures markets.'],
  ['02', 'Plan and manage risk', 'Analysis and execution principles', 'Technical analysis, market structure, trade planning and execution principles. Practise position sizing, drawdown and daily-loss management within a risk-management framework.'],
  ['03', 'Build professional habits', 'Psychology and performance', 'Trading psychology and discipline, trading journals and performance review. Understand how third-party funded-account programs work, including common evaluation, consistency and payout rules.'],
]
const journey = [
  ['Education', 'Build your preparation', 'Complete Academy training and readiness preparation. You may choose the optional WOLVS Lab membership, subject to eligibility and availability.'],
  ['Optional / Independent', 'Choose and operate your account', 'If you choose a third-party evaluation, independently select and purchase it, then personally make all trading decisions and execute all trades under the provider’s rules.'],
  ['Conditional / Verified', 'Reach a qualifying payout milestone', 'Request any payout directly from the provider. Reaching the defined milestone and completing verification may support eligibility for a separate WOLVS reward under applicable terms.'],
]
export default function Academy() {
  return <>
    <section className="pub-hero pub-wrap pub-product-hero">
      <div className="pub-hero-copy"><span className="pub-eyebrow">WOLVS Academy / Three-month trader development</span><h1>Learn the markets.<br /><em>Train on Gold.</em></h1><p>Build market knowledge, practical trading skills and professional risk discipline through a structured three-month programme. Prepare to make independent decisions and understand funded-account evaluations.</p><Action to="/academy#enquire">Enquire about Academy</Action></div>
      <MarketGeometry /><div className="pub-hero-foot"><span>EDUCATION FIRST. RISK ALWAYS.</span><span>THREE MONTHS / ONE STRUCTURED JOURNEY</span></div>
    </section>
    <section className="pub-section pub-wrap pub-split" data-reveal>
      <SectionHeading eyebrow="Who it’s for" title="A clearer way\nto learn.">For learners ready to replace scattered information with structure.</SectionHeading><ul className="pub-audience">{['Beginners seeking structured foundations', 'Self-taught traders with fragmented knowledge', 'Traders struggling with risk and consistency', 'Learners who want a disciplined training environment'].map(item => <li key={item}>{item}</li>)}</ul>
    </section>
    <section className="pub-section pub-wrap" data-reveal>
      <SectionHeading eyebrow="Included in the Academy course fee" title="Three months. A stronger foundation.">The core paid programme combines market education, focused study of Gold (XAU/USD) and professional risk management. These curriculum areas span the full course.</SectionHeading>
      <div className="pub-stages">{curriculum.map(([number, title, subtitle, copy]) => <article className="pub-route-card" key={number}><span className="pub-stage-number">{number}</span><h3>{title}</h3><h4>{subtitle}</h4><p>{copy}</p></article>)}</div>
    </section>
    <section className="pub-philosophy pub-section" data-reveal><div className="pub-wrap pub-split">
      <SectionHeading eyebrow="Understanding funded-account programs" title="Preparation for independent trading.">Our training is informed by practical experience trading funded accounts. Learn to assess provider-specific rules, plan risk and review your own performance.</SectionHeading>
      <div className="pub-prose"><h3>Student-owned accounts</h3><p>Any third-party CFD or Futures funded-account evaluation is separate from WOLVS Academy. Students independently select and purchase accounts using their own identity, email, payment details and required KYC information.</p><p>The student retains exclusive access, personally makes every trading decision and executes every trade. WOLVS does not hold credentials, access or operate student accounts, or purchase, pay for or reimburse evaluations.</p></div>
    </div></section>
    <section className="pub-section pub-wrap" data-reveal>
      <SectionHeading eyebrow="Separate optional product" title="WOLVS Lab">Academy teaches the foundations and trading process. WOLVS Lab provides ongoing funded-evaluation preparation for current Academy students and graduates.</SectionHeading><p>{labPrice}. Membership is separate from the Academy fee, subject to readiness screening and availability.</p><ul className="pub-audience"><li>Risk-framework and readiness preparation</li><li>Historical review and performance accountability</li><li>Payout-readiness support for independent accounts</li></ul><Action to="/lab">Explore WOLVS Lab</Action>
    </section>
    <section className="pub-section pub-wrap" data-reveal>
      <SectionHeading eyebrow="Independent student journey" title="Preparation. Choice. Verification.">Third-party evaluations are optional. Each provider applies its own rules, and progression or payment is never assured.</SectionHeading>
      <div className="pub-stages">{journey.map(([status, title, copy]) => <article className="pub-route-card" key={title}><span className="pub-eyebrow">{status}</span><h3>{title}</h3><p>{copy}</p></article>)}</div>
    </section>
    <section className="pub-section pub-wrap" data-reveal>
      <SectionHeading eyebrow="Two distinct outcomes" title="Your payout. A separate WOLVS reward.">Evaluation passes, payouts, rewards and income are not guaranteed.</SectionHeading>
      <div className="pub-academy-rewards pub-stages">
        <article className="pub-route-card"><span className="pub-eyebrow">Third-party provider</span><h3>Paid directly to you</h3><p>You request any third-party payout and the provider pays it directly to you under its rules. WOLVS does not receive, divide or claim a share of your payout, and cannot guarantee the provider will approve or pay it.</p></article>
        <article className="pub-route-card"><span className="pub-eyebrow">Conditional Academy reward</span><h3>Subject to verification</h3><p>Eligible Academy students and graduates who independently reach the defined qualifying payout milestone may become eligible for a separate WOLVS reward. Passing an evaluation alone may not be sufficient.</p><p>The student-owned account must be operated exclusively by the student. Results and payouts require verification through an approved process, alongside applicable Academy consent and reward conditions. Lab membership is separate.</p></article>
      </div>
      <p className="pub-callout">WOLVS may reject unverifiable, manipulated, shared, copied or rule-violating activity. Any WOLVS reward is subject to verification and applicable terms.</p>
    </section>
    <section className="pub-section pub-wrap pub-split" data-reveal><SectionHeading eyebrow="Programme clarity" title="Know what\nyou’re joining.">Course education, optional Lab preparation and independent third-party accounts each have a distinct role.</SectionHeading><div className="pub-faq">{academyFaqs.map(([question, answer]) => <Accordion key={question} question={question}>{answer}</Accordion>)}</div></section>
    <aside className="pub-wrap pub-academy-disclaimer" aria-label="Academy education and account independence disclaimer"><p>{academyDisclaimer}</p><Action to="/risk-disclosure" secondary>Read the risk disclosure</Action></aside>
    <EnquiryForm />
  </>
}
