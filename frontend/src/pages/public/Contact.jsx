import { PageIntro } from './About'
import EnquiryForm from './EnquiryForm'
import { business } from './publicConfig'

export default function Contact() {
  return <>
    <PageIntro eyebrow="Contact" title="Start a useful conversation.">Ask about Academy or WOLVS Lab, register interest in the upcoming Floor, or send a general question. We’ll use your details to respond to your enquiry.</PageIntro>
    <div className="pub-wrap pub-contact-note"><span className="pub-eyebrow">Email</span><a href={`mailto:${business.email}`}>{business.email}</a><p>Our listed email is provisional. The enquiry form is available for contacting the team.</p></div>
    <EnquiryForm general />
  </>
}
