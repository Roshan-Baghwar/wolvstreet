import { instantLabel } from '../academy/eventDetail.js'
import { adminFailure } from './adminEvents.js'

// ADMIN identity lifecycle in the console (G-3B, Issue #142): what an
// identity shows, which action the page offers, and what each outcome says.
// The server decides (app/services/identity.py): what the page offers is an
// affordance from what it has loaded and the signed-in user, never
// authority. Only the fields named here are ever shown: never a credential,
// session, token or consent record, whatever an answer carries.

const STATUS = {
  pending_verification: 'Pending verification',
  active: 'Active',
  suspended: 'Suspended',
  deactivated: 'Deactivated',
}
const ROLE = { admin: 'Admin', staff: 'Staff', mentor: 'Mentor' }

export const identityStatusName = status => STATUS[status] ?? status
export const roleNames = roles => (Array.isArray(roles) && roles.length ? roles.map(role => ROLE[role] ?? role).join(', ') : 'None')

// Instants in UTC, named as such: an identity has no timezone of its own.
const when = value => instantLabel(value, 'UTC') || '—'

export function identityFacts(identity) {
  return [
    ['Name', identity.full_name],
    ['Email', identity.email],
    ['Status', identityStatusName(identity.status)],
    ['Roles', roleNames(identity.roles)],
    ['Email verified', identity.email_verified_at ? when(identity.email_verified_at) : 'Not verified'],
    ['Created', when(identity.created_at)],
    ['Last updated', when(identity.updated_at)],
  ]
}

// What the page offers for `identity` to the signed-in `me`:
//   { kind: 'suspend' } | { kind: 'restore' }
//   { kind: 'none', note }   self, an ADMIN, or a state with no action here
// Self and ADMIN come first: they are never offered, whatever the status.
export function identityActions(identity, me) {
  if (me?.id && identity.id === me.id) return { kind: 'none', note: 'This is your own account. Its status can’t be changed here.' }
  if (Array.isArray(identity.roles) && identity.roles.includes('admin')) {
    return { kind: 'none', note: 'This account holds the admin role. Its status can’t be changed here.' }
  }
  if (identity.status === 'active') return { kind: 'suspend' }
  if (identity.status === 'suspended') return { kind: 'restore' }
  if (identity.status === 'pending_verification') return { kind: 'none', note: 'This identity hasn’t verified its email address. There is no action for it here.' }
  return { kind: 'none', note: 'This identity is deactivated. There is no action for it here.' }
}

export const CONFIRM = {
  suspend: {
    title: 'Suspend this identity?',
    button: 'Suspend identity',
    consequences: [
      'They are signed out everywhere at once: every session of this identity ends.',
      'Every outstanding password-reset link for this identity stops working.',
      'They can’t sign in until the identity is restored.',
      'Roles, consent and Academy registrations are not changed, and they are not notified.',
    ],
  },
  restore: {
    title: 'Restore this identity?',
    button: 'Restore identity',
    consequences: [
      'They can sign in again with their existing password.',
      'Sessions ended by the suspension stay ended, and old reset links stay invalid: they must sign in again.',
      'Roles, consent and Academy registrations are not changed, and they are not notified.',
    ],
  },
}

export const ACTION_DONE = {
  suspend: 'Identity suspended. Every session it had has ended.',
  restore: 'Identity restored. They must sign in again.',
}

// A failed call by status and code only, never by message. The admin
// console's shared kinds (session-ended, forbidden, origin-rejected,
// unreachable, failed) come from adminFailure.
export function identityFailure(error) {
  const { status, code } = error ?? {}
  if (status === 404 && code === 'identity_not_found') return 'not-found'
  if (status === 409 && code === 'identity_invalid_transition') return 'stale'
  if (status === 409 && code === 'identity_self_target') return 'self'
  if (status === 409 && code === 'identity_admin_target') return 'admin'
  if (status === 422) return 'invalid'
  return adminFailure(error)
}

export const LOOKUP_MESSAGES = {
  empty: 'Enter the identity’s full email address.',
  invalid: 'Enter the identity’s full email address, up to 320 characters.',
  'not-found': 'No identity has exactly this email address.',
  gone: 'This identity can no longer be found. Nothing was changed. Look it up again by its email address.',
  'origin-rejected': 'The lookup couldn’t be sent. Reload the page and try again.',
  unreachable: 'WOLVSTREET could not be reached. Nothing was changed. Try again.',
  failed: 'The lookup could not be completed. Nothing was changed. Try again.',
}

const VERB = { suspend: 'suspended', restore: 'restored' }

// What an action's refusal or lost answer says, and what follows:
//   refresh  the identity is read again at once (409: its state decides)
//   unknown  the outcome is unknown: no action is offered until a deliberate reload
//   gone     the identity no longer exists: the loaded one is cleared, never left with an action
export function actionRefusal(kind, action) {
  switch (kind) {
    case 'stale': return { message: `This identity’s status had changed, so it wasn’t ${VERB[action]}. Nothing was changed. Its current state is shown.`, refresh: true }
    case 'self': return { message: 'You can’t change your own account’s status. Nothing was changed.', refresh: true }
    case 'admin': return { message: 'This action isn’t available for an administrator’s account. Nothing was changed. Its current state is shown.', refresh: true }
    case 'unreachable': return { message: `The outcome is unknown: the identity may or may not have been ${VERB[action]}. Nothing will be sent again by itself. Reload the identity to check.`, unknown: true }
    case 'origin-rejected': return { message: 'This change couldn’t be sent. Nothing was changed. Reload the identity and try again.', unknown: false }
    case 'not-found': return { message: LOOKUP_MESSAGES.gone, gone: true }
    default: return { message: 'The change was not accepted. Nothing was changed. Reload the identity to check its state.', unknown: false }
  }
}
