import { instantLabel } from '../academy/eventDetail.js'
import { COVERAGE } from './adminEvents.js'
import { isZone } from './eventTime.js'

// The Academy event lifecycle in the admin console (Milestone B-2b, Issue
// #106): which actions the page offers, and what each confirmation says.
// The server decides (academy_events.publish_event / cancel_event /
// complete_event); what the page offers is an affordance from what it has
// loaded, never authority. Sessions that are still loading or failed to
// load are never read as "no sessions".

const hasScheduled = sessions => sessions.some(session => session.status === 'scheduled')

// What the event page offers, from the event and its one sessions read
// ({ status, data }):
//   { kind: 'read-only' }          cancelled or completed: nothing
//   { kind: 'checking' }           the sessions are loading
//   { kind: 'sessions-error' }     the sessions could not be loaded
//   { kind: 'draft', publish }     publish: { enabled, reason }
//   { kind: 'published', complete, cancel, scheduled }
export function lifecycleActions(event, sessions) {
  if (event.status === 'cancelled' || event.status === 'completed') return { kind: 'read-only' }
  if (sessions.status === 'loading') return { kind: 'checking' }
  if (sessions.status !== 'ready' || !Array.isArray(sessions.data)) return { kind: 'sessions-error' }
  const scheduled = sessions.data.filter(session => session.status === 'scheduled').length
  if (event.status === 'draft') {
    return {
      kind: 'draft',
      publish: hasScheduled(sessions.data) ? { enabled: true, reason: null } : { enabled: false, reason: 'Add at least one scheduled session to publish.' },
    }
  }
  return {
    kind: 'published',
    scheduled,
    cancel: { enabled: true, reason: null },
    complete: scheduled === 0 ? { enabled: true, reason: null } : { enabled: false, reason: 'Complete or cancel its scheduled sessions first.' },
  }
}

export const ACTION_STATES = {
  checking: 'Checking the event’s sessions…',
  'sessions-error': 'The sessions couldn’t be loaded, so this event’s actions aren’t available.',
  'read-only': {
    cancelled: 'This event is cancelled and read-only.',
    completed: 'This event is completed and read-only.',
  },
}

// How an instant of this event reads: in its zone, or labelled UTC when this
// browser does not know the zone (never the unknown zone's name).
export function eventTime(value, event) {
  return instantLabel(value, isZone(event.timezone) ? event.timezone : 'UTC')
}

const POLICY_STATE = {
  ready: 'Yes, at the moment',
  unavailable: 'No',
  loading: 'Checking…',
}

// The publish confirmation's checklist: the prerequisites of registration,
// stated from the event's own fields and a snapshot of the policy state
// (useParticipationPolicy status). It never says registration will open.
export function publishChecklist(event, policyStatus) {
  const opens = event.registration_opens_at ? `Opens ${eventTime(event.registration_opens_at, event)}` : 'Opens at publication'
  const closes = event.registration_closes_at ? `closes ${eventTime(event.registration_closes_at, event)}` : 'closes when the first session starts'
  return [
    ['Covered by the participation policy', event.participation_policy === COVERAGE ? 'Yes' : 'No'],
    ['Delivered online', event.delivery_mode === 'online' ? 'Yes' : 'No'],
    ['A participation-policy version is published', POLICY_STATE[policyStatus] ?? 'Couldn’t be checked'],
    ['Registration window', `${opens}; ${closes}`],
  ]
}

export const PUBLISH_STATEMENT = 'Publishing makes the event public. It does not by itself open registration, and it does not publish or change the participation policy. The policy state above can change independently.'

export function unknownZoneWarning(event) {
  return isZone(event.timezone) ? null : `Its timezone, ${event.timezone}, isn’t one this browser knows: the public page will show its times in UTC.`
}

export function cancelConsequences(scheduled) {
  const sessions = scheduled === 0 ? 'It has no scheduled session to cancel.'
    : `Its ${scheduled} scheduled ${scheduled === 1 ? 'session is' : 'sessions are'} cancelled with the same reason. Completed sessions keep their status.`
  return [
    'This can’t be undone.',
    sessions,
    'The reason is shown publicly on the event page.',
    'Registrations are not changed, and participants are not notified automatically.',
  ]
}

export const COMPLETE_CONSEQUENCES = [
  'This can’t be undone.',
  'The public page will show the event as having taken place.',
  'Participants are not notified.',
]

export const LIFECYCLE_DONE = {
  published: 'Event published.',
  cancelled: 'Event cancelled. Its scheduled sessions were cancelled; registrations are unchanged.',
  completed: 'Event marked completed.',
}

const VERB = { publish: 'published', cancel: 'cancelled', complete: 'completed' }

// A refusal or lost answer to a lifecycle action, by status and code only.
export function lifecycleRefusal(kind, action) {
  switch (kind) {
    case 'event-not-publishable': return { message: 'This event has no scheduled session any more, so it can’t be published. Nothing was changed.', reload: true }
    case 'event-transition': return { message: 'This event’s state has changed since the page loaded. Nothing was changed.', reload: true }
    case 'invalid-cancellation':
    case 'fields': return { message: 'Enter the reason for cancelling, up to 500 characters. Nothing was changed.', field: true }
    case 'origin-rejected': return { message: 'This change couldn’t be sent. Reload the page and try again. Nothing was changed.', reload: true }
    case 'unreachable': return { message: `The outcome is unknown: the event may or may not have been ${VERB[action]}. Reload to check.`, reload: true }
    default: return { message: 'The change was not accepted. Nothing was changed.', reload: true }
  }
}
