import { ButtonLink } from '../components/actions/Actions'
import PageIntro from '../components/page/PageIntro'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

// The single quiet entry point for participants. Sign-in is a later task;
// until then this states what exists rather than showing a form.
export default function Access() {
  useDocumentTitle('Access')
  return (
    <PageIntro label="Participants" title="Access" status="Not yet open" line="Participant access opens with the environments. The Academy can be explored without an account.">
      <ButtonLink to="/academy">Explore the Academy</ButtonLink>
    </PageIntro>
  )
}
