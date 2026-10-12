import { EnvironmentAccessSection, InternalSection, ParticipantSection, PrincipleSection, PublicSection } from '../components/access/AccessSections'
import PageIntro from '../components/page/PageIntro'
import { INTRO } from '../content/access'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import './Home.css' // the shared section rhythm and split

// The Access boundary (UX specification §12, product architecture §48.1): how
// access works today. It explains public, participant and internal access and
// shows no form; participant sign-in is a later task.
export default function Access() {
  useDocumentTitle('Access')
  return (
    <>
      <PageIntro label={INTRO.label} title={INTRO.title} status={INTRO.status} line={INTRO.line} />
      <PublicSection />
      <ParticipantSection />
      <EnvironmentAccessSection />
      <InternalSection />
      <PrincipleSection />
    </>
  )
}
