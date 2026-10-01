import { CapabilitySection, CurrentStateSection, OperatesSection, StatementSection, StructureSection } from '../components/about/AboutSections'
import PageIntro from '../components/page/PageIntro'
import { INTRO } from '../content/about'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import '../components/home/PrinciplesSection.css' // the numbered ledger
import './Home.css' // the shared section rhythm and split

// The organisation page (UX specification §22): the statement, how WOLVSTREET
// is organised, how capability is developed, how it operates, and where it is.
export default function About() {
  useDocumentTitle('About')
  return (
    <>
      <PageIntro label={INTRO.label} title={INTRO.title} line={INTRO.line} />
      <StatementSection />
      <StructureSection />
      <CapabilitySection />
      <OperatesSection />
      <CurrentStateSection />
    </>
  )
}
