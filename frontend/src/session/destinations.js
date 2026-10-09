import { intentDestination, returnIntent } from '../intent/returnIntent.js'

// The Layer 1 home: where sign-in leads unless a return intent (D-18) has a
// destination.
export const HOME_PATH = '/account'

// After sign-in, or for a visitor already signed in: a valid intent's mapped
// destination, else the Layer 1 home. The intent is not consumed here; its
// destination consumes it when it renders. A kind with no destination yet
// (academy.event.register, Issue #98 R2) leads home and keeps the intent for
// the flow that will use it.
export function signedInDestination(store = returnIntent) {
  return intentDestination(store.read()) ?? HOME_PATH
}
