import { TextLink } from '../components/actions/Actions'
import PageIntro, { Facts } from '../components/page/PageIntro'
import { ENVIRONMENTS } from '../content/site'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

// One route per environment. This is the C3 environment plane only; each
// environment's own page is a later task.
export default function EnvironmentPage({ id }) {
  const index = ENVIRONMENTS.findIndex(item => item.id === id)
  const item = ENVIRONMENTS[index]
  useDocumentTitle(item.name)
  // Only the public environments are numbered; Desk is the organisation, not a fifth.
  const place = item.internal ? 'Organisation' : String(index + 1).padStart(2, '0')
  return (
    <PageIntro
      label={`${place} · ${item.verb}`}
      title={item.name}
      status={item.status}
      line={item.line}
      onInk={item.internal}
    >
      <Facts items={item.facts} />
      <TextLink to="/">All environments</TextLink>
    </PageIntro>
  )
}
