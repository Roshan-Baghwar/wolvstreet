import { TextLink } from '../components/actions/Actions'
import PageIntro from '../components/page/PageIntro'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

export default function NotFound() {
  useDocumentTitle('Not found')
  return (
    <PageIntro label="404" title="Not found" line="This page does not exist.">
      <TextLink to="/">Return to WOLVSTREET</TextLink>
    </PageIntro>
  )
}
