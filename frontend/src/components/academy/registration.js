// The Academy event-registration destination's decisions (Issue #106
// Slice D-b; Academy spec §9.4–§9.9), kept apart from the page so they can be
// tested directly. The backend decides every registration; these only choose
// what the page shows and never invent a state the API did not give.

const CONFIRMABLE_CAPACITY = new Set(['unlimited', 'available', 'waitlist'])

// R-7a: a confirmation (and so a submit control) exists only when the LIVE
// event is open and has a place or a waitlist. A full event without a
// waitlist offers nothing to submit.
export function canConfirm(event) {
  return event?.status === 'published' && event.registration_open === true && CONFIRMABLE_CAPACITY.has(event.capacity_state)
}

// The submit control's label for the live event.
export function confirmLabel(event) {
  return event?.capacity_state === 'waitlist' ? 'Join waitlist' : 'Confirm registration'
}

// The caller's registration for `eventId` from GET /academy/me/registrations:
// { kind: 'active', registration } for a CONFIRMED or WAITLISTED one,
// { kind: 'cancelled', registration } for a cancelled one that can be
// re-activated, else { kind: 'none' }.
export function existingRegistration(mine, eventId) {
  const groups = mine && typeof mine === 'object' ? mine : {}
  const all = ['upcoming', 'past', 'cancelled'].flatMap(name => (Array.isArray(groups[name]) ? groups[name] : []))
  const own = all.filter(item => item?.event_id === eventId)
  const active = own.find(item => item.status === 'confirmed' || item.status === 'waitlisted')
  if (active) return { kind: 'active', registration: active }
  const cancelled = own.find(item => item.status === 'cancelled')
  return cancelled ? { kind: 'cancelled', registration: cancelled } : { kind: 'none' }
}

export const REGISTRATION_COPY = Object.freeze({
  mismatch: 'The participation information has changed. Please review it again.',
  unavailable: 'Registration isn’t available right now.',
  changed: 'Registration for this event has changed. Its current state is shown below.',
  full: 'This event is now full.',
  restricted: 'Your Academy participation is currently restricted. Contact us.',
  sessionEnded: 'Your session has ended. Nothing was registered. Sign in to continue.',
  failed: 'Your registration could not be completed. Nothing has changed. Try again.',
})

// O-3 to O-10: what a refused registration means, from status and code only
// (never the message). `kind` decides the page's next state:
//   mismatch      rediscover the policy, show it again unticked, never resubmit
//   unavailable   no published policy: no form
//   changed       re-read the event and show its current state
//   full          re-read the event; a waitlist only if it now has one
//   not-found     re-read the event (it is no longer public)
//   restricted    the participant cannot register: no form
//   session-ended the session is gone: sign in again
//   failed        retryable; the acknowledgement stays as it was
export function registrationRefusal(error) {
  const { status, code } = error ?? {}
  if (status === 409 && code === 'academy_policy_version_mismatch') return { kind: 'mismatch', message: REGISTRATION_COPY.mismatch }
  if (status === 503 && code === 'academy_registration_unavailable') return { kind: 'unavailable', message: REGISTRATION_COPY.unavailable }
  if (status === 409 && ['academy_event_not_registrable', 'academy_registration_closed', 'academy_registration_not_open'].includes(code)) {
    return { kind: 'changed', message: REGISTRATION_COPY.changed }
  }
  if (status === 409 && code === 'academy_event_full') return { kind: 'full', message: REGISTRATION_COPY.full }
  if (status === 404 && code === 'academy_event_not_found') return { kind: 'not-found', message: REGISTRATION_COPY.changed }
  if (status === 409 && (code === 'academy_participant_suspended' || code === 'academy_inactive_user')) {
    return { kind: 'restricted', message: REGISTRATION_COPY.restricted }
  }
  if (status === 401) return { kind: 'session-ended', message: REGISTRATION_COPY.sessionEnded }
  return { kind: 'failed', message: REGISTRATION_COPY.failed }
}

// O-1, O-2, R-5: the words for a registration the API returned.
export function registrationResult(registration) {
  if (registration?.status === 'waitlisted') {
    return { kind: 'waitlisted', title: 'You’re on the waitlist', line: 'All places are taken. Places are confirmed in order from the waitlist.' }
  }
  if (registration?.status === 'confirmed') {
    return { kind: 'confirmed', title: 'You’re registered', line: 'Your place is confirmed. Registration is free.' }
  }
  return null
}
