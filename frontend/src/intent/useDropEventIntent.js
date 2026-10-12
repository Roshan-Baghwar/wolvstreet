import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import { parseIntentEntry, returnIntent } from './returnIntent'

// Drops the held academy.event.register intent for `slug` once `when` holds:
// the event cannot be registered for, so the intent must not resume to it
// later (F-1, Issue #106). Another event's intent is left alone. Not while an
// entry's parameters are still in the address: AppLayout's entry hook has not
// written the intent yet, and runs again once it has removed them.
export function useDropEventIntent(slug, when, store = returnIntent) {
  const { search } = useLocation()
  useEffect(() => {
    if (!when || parseIntentEntry(search).present) return
    const intent = store.read()
    if (intent?.kind === 'academy.event.register' && intent.params.slug === slug) store.cancel()
  }, [when, search, slug, store])
}
