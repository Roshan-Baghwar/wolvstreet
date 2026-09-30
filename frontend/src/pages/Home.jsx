import AcademyOpenDoor from '../components/home/AcademyOpenDoor'
import DeskSection from '../components/home/DeskSection'
import EcosystemSection from '../components/home/EcosystemSection'
import InstitutionalOpening from '../components/home/InstitutionalOpening'
import PrinciplesSection from '../components/home/PrinciplesSection'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import './Home.css'

// The institutional homepage (UX specification §22.1): who WOLVSTREET is, how
// it is organised, the open door, its method, and how it operates.
export default function Home() {
  useDocumentTitle()
  return (
    <>
      <InstitutionalOpening />
      <EcosystemSection />
      <AcademyOpenDoor />
      <PrinciplesSection />
      <DeskSection />
    </>
  )
}
