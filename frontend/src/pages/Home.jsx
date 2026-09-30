import { ButtonLink } from '../components/actions/Actions'
import Wordmark from '../components/brand/Wordmark'
import EnvironmentOverview from '../components/environments/EnvironmentOverview'
import { CONTINUATION } from '../content/site'
import { useDocumentTitle } from '../hooks/useDocumentTitle'
import './Home.css'

// The C3 opening: the name is the page's foundation and the definition
// continues it from the S. Final homepage content is a later task.
export default function Home() {
  useDocumentTitle()
  return (
    <>
      <section className="ws-section ws-band" aria-labelledby="home-title">
        <div className="ws-band-type" data-reveal><Wordmark /></div>
        <h1 className="ws-continuation" id="home-title" data-reveal>
          <span className="ws-visually-hidden">WOLVSTREET </span>{CONTINUATION}
        </h1>
        <ButtonLink to="/academy">Explore WOLVSTREET</ButtonLink>
      </section>
      <EnvironmentOverview />
    </>
  )
}
