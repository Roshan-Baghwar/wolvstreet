import { PageIntro } from './About'
import { Action } from './PublicLayout'
import Accordion from './Accordion'
import { faqGroups } from './faqContent'

export default function FAQ() {
  return <>
    <PageIntro eyebrow="Frequently asked questions" title="Clarity before your next step.">Understand the programme, fees, WOLVS Lab, independent accounts, and the responsibilities that remain yours.</PageIntro>
    <div className="pub-wrap pub-faq-categories">{faqGroups.map(([category, questions]) => <section key={category} className="pub-faq-category"><h2>{category}</h2><div>{questions.map(([question, answer]) => <Accordion key={question} question={question}>{answer}</Accordion>)}</div></section>)}</div>
    <section className="pub-wrap pub-final"><h2>Still have a question?</h2><Action to="/contact">Contact the team</Action></section>
  </>
}
