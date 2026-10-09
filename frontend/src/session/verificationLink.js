import { verificationToken } from './lifecycleErrors.js'

// The verification page's one copy of the link's token (Issue #98 slice B,
// PR #101 review). It has a single owner, the /auth/verify route, through
// this reducer; the form only receives it. A successful verification drops
// it, so nothing keeps a used token while the page stays open.
//
//   { token: string | null, verified: boolean }

export function initialVerification(hash) {
  return { token: verificationToken(hash), verified: false }
}

export function verificationReducer(state, action) {
  switch (action?.type) {
    case 'verified': return { token: null, verified: true }
    default: return state
  }
}
