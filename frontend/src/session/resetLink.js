import { verificationToken } from './lifecycleErrors.js'

// The reset page's one copy of the link's token (Issue #138, G-2B), owned by
// the /auth/reset route as the verification page owns its token
// (verificationLink.js): the form only receives it. The link format is the
// same (`#token=…`, base64url, at most 128 characters), so the same parser
// reads it, from the fragment only. A reset drops the token, and so does the
// server's refusal of it (`refused`): nothing keeps a token that is used or
// unusable while the page stays open. A policy refusal, a wait or a lost
// answer keeps it.
//
// A link opened while the page is already showing is a fragment-only
// navigation: it is `opened`, replaces the state and starts a new `link`,
// which the page uses to give the form a fresh start.
//
//   { token: string | null, reset: boolean, refused: boolean, link: number }

export function initialReset(hash) {
  return { token: verificationToken(hash), reset: false, refused: false, link: 0 }
}

export function resetReducer(state, action) {
  switch (action?.type) {
    case 'reset': return { ...state, token: null, reset: true, refused: false }
    case 'refused': return { ...state, token: null, reset: false, refused: true }
    case 'opened': return { token: verificationToken(action.hash), reset: false, refused: false, link: state.link + 1 }
    default: return state
  }
}
