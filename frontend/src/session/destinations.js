import { intentDestination, returnIntent } from '../intent/returnIntent.js'

// The Layer 1 home: where sign-in leads unless a return intent (D-18) has a
// destination.
export const HOME_PATH = '/account'

// After sign-in, or for a visitor already signed in: a valid intent's mapped
// destination, else the Layer 1 home. The intent is not consumed here; its
// destination consumes it when it renders its confirmation (Issue #106
// Slice D-b, I-3).
export function signedInDestination(store = returnIntent) {
  return intentDestination(store.read()) ?? HOME_PATH
}
