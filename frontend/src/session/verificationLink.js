import { verificationToken } from './lifecycleErrors.js'

// The verification page's one copy of the link's token (Issue #98 slice B,
// PR #101 review). It has a single owner, the /auth/verify route, through
// this reducer; the form only receives it. A successful verification drops
// it, so nothing keeps a used token while the page stays open.
//
// A link opened while the page is already showing is a fragment-only
// navigation: the document is not reloaded and the route stays mounted
// (smoke-test finding F1, Slice D0). Each such link is `opened`: it replaces
// the state, a token or none, and starts a new `link`, which the page uses to
// give the form a fresh start (no earlier error, password or success).
//
//   { token: string | null, verified: boolean, link: number }

export function initialVerification(hash) {
  return { token: verificationToken(hash), verified: false, link: 0 }
}

export function verificationReducer(state, action) {
  switch (action?.type) {
    case 'verified': return { ...state, token: null, verified: true }
    case 'opened': return { token: verificationToken(action.hash), verified: false, link: state.link + 1 }
    default: return state
  }
}
