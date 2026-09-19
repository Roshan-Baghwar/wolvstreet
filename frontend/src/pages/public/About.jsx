import { Action, ProductCard, SectionHeading } from './PublicLayout'
import { business } from './publicConfig'

export function PageIntro({ eyebrow, title, children }) {
  return <section className="pub-wrap pub-page-intro"><span className="pub-eyebrow">{eyebrow}</span><h1>{title}</h1><p>{children}</p></section>
}

export default function About() {
  return <>
    <PageIntro eyebrow="About WOLVSTREET" title="Develop the trader behind every decision.">We’re building a trading education and trader-development ecosystem around structured learning, disciplined practice, and professional environments.</PageIntro>
    <section className="pub-wrap pub-section pub-split" data-reveal>
      <SectionHeading eyebrow="Why we exist" title="Information is everywhere.\nStructure takes work." />
      <div className="pub-prose"><p>Learning to trade can become a collection of disconnected ideas. When learning happens in isolation, it can be difficult to turn knowledge into a process you can follow and review.</p><p>Weak risk discipline and a lack of accountability can make that gap wider. WOLVSTREET focuses on the habits, understanding, and routines that support more considered decisions.</p></div>
    </section>
    <section className="pub-philosophy pub-section" data-reveal><div className="pub-wrap"><SectionHeading eyebrow="Our approach" title="Learn. Practise. Review." /><div className="pub-floor-experience">{[['Structured learning', 'Develop foundations before layering on complexity. Academy connects market understanding with risk and execution.'], ['Deliberate practice', 'Work toward repeatable routines. The planned Floor extends that philosophy into a guided trading environment.'], ['Honest review', 'Reflect on decisions and process, with discipline and accountability as ongoing practices.']].map(([title, copy]) => <article key={title}><h3>{title}</h3><p>{copy}</p></article>)}</div></div></section>
    <section className="pub-wrap pub-section" data-reveal><SectionHeading eyebrow="The ecosystem" title="Education, preparation and planned development." /><div className="pub-products pub-products-ecosystem"><ProductCard /><ProductCard lab /><ProductCard floor /><ProductCard mind /></div></section>
    <section className="pub-wrap pub-section pub-split" data-reveal><SectionHeading eyebrow="Our principles" title="A standard to return to." /><ul className="pub-audience">{['Capital is sacred.', 'Rules override emotion.', 'Survival comes before profit.', 'Consistency is built through process.'].map(text => <li key={text}>{text}</li>)}</ul></section>
    <section className="pub-wrap pub-final"><span className="pub-eyebrow">Where we are today</span><h2>Building with intention.</h2><p>{business.brand} is currently an {business.status}. Academy provides core education, Lab offers preparation for Academy students and graduates, while Floor and WOLVS Mind remain in development. Careers accepts early expressions of interest for planned roles. Our ambition is to build useful learning and trading environments through careful, steady work.</p><Action to="/contact">Talk to the team</Action></section>
  </>
}
