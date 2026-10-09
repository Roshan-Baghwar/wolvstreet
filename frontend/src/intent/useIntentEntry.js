import { useEffect } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { parseIntentEntry, returnIntent, stripIntentEntry } from './returnIntent'

// Entry to the application host with `?intent=…` (D-18): a valid intent is
// remembered, then the intent parameters leave the address bar either way,
// so a reload or a shared link cannot enter it again. Any other address,
// including the verification link, changes nothing. Mounted by AppLayout only:
// the public site never writes an intent.
export function useIntentEntry(store = returnIntent) {
  const { pathname, search, hash } = useLocation()
  const navigate = useNavigate()
  useEffect(() => {
    if (!parseIntentEntry(search).present) return
    store.enter(search)
    navigate({ pathname, search: stripIntentEntry(search), hash }, { replace: true })
  }, [pathname, search, hash, navigate, store])
}
