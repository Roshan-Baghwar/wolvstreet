import { TextLink } from '../components/actions/Actions'
import PageIntro from '../components/page/PageIntro'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

export default function About() {
  useDocumentTitle('About')
  return (
    <PageIntro label="WOLVSTREET" title="About" line="A modern organization around global financial markets, technology and human performance.">
      <TextLink to="/academy">Begin with the Academy</TextLink>
    </PageIntro>
  )
}
