// Public Access page copy derived from the product architecture (§30, §48.1)
// and the current implementation. It describes access as it is today:
// browsing is open; anyone can create one WOLVSTREET ID and sign in with it on
// the application host (FQ-20 reversed, Issue #106); an ID establishes
// identity only, and each environment decides who takes part. It introduces
// WOLVSTREET and its environments and never narrates rollout or availability
// (Roshan, Issue #106): whether an event can be registered for is stated on
// the event itself, and personal availability belongs to the signed-in home.

import { ENVIRONMENTS } from './site.js'

export const INTRO = {
  label: 'WOLVSTREET',
  title: 'Access',
  status: 'Contextual access',
  line: 'Access to WOLVSTREET is contextual to the environment you are participating in.',
}

export const PUBLIC = {
  label: 'Public',
  title: 'The public site is open.',
  lead: 'No account is needed to read about WOLVSTREET or to browse the Academy. Everything below is open to anyone.',
  items: [
    ['/about', 'The organisation', 'How WOLVSTREET is organised, how capability is developed and how it operates.'],
    ['/academy', 'The Academy', 'Open education in how markets, risk and decisions work, and its published events.'],
    ['/', 'The environments', 'Academy, Lab, Floor and Mind, each described as it is today.'],
  ],
}

export const PARTICIPANT = {
  label: 'Participant access',
  title: 'Participation is authenticated.',
  lead: 'Taking part, rather than reading, is done with your WOLVSTREET ID. The Academy’s event journey shows how it works.',
  identity: 'A person has one WOLVSTREET ID. Signing in establishes who you are; taking part in an environment is a separate relationship that each environment holds for itself, and what you can see follows from that relationship.',
  pathLabel: 'Academy participation',
  // The journey, in order; a neutral explanation, not a status ledger.
  steps: [
    ['Discover', 'Read about the Academy and its programme of open sessions, workshops and bootcamps.'],
    ['Choose an event', 'Browse published events and read the detail of each one.'],
    ['Register', 'Register for an event, or for its waitlist when it is full, using your WOLVSTREET ID. Each event page says whether it is taking registrations.'],
    ['Take part', 'Attend the event as a registered participant. What you can see follows from your registration.'],
  ],
  note: 'You can create a WOLVSTREET ID at any time, or while registering for an event. Creating an ID registers you for nothing: you choose what to take part in.',
  signIn: { to: '/auth/sign-in', label: 'Sign in' },
  create: { to: '/auth/register', label: 'Create WOLVSTREET ID' },
}

export const ENVIRONMENT_ACCESS = {
  label: 'Environment access',
  title: 'Each environment decides its own access.',
  lead: 'One WOLVSTREET ID works across all four environments; each decides for itself who takes part and how.',
  // [id, name, description, purpose]: the descriptions and verbs are the
  // public site's own (site.js); no rollout or availability state (Issue #106).
  rows: [
    ...ENVIRONMENTS.filter(item => !item.internal).map(item => [item.id, item.name, item.line, item.verb]),
    ['desk', 'Desk', 'Internal · restricted.', 'No public access'],
  ],
}

export const INTERNAL = {
  label: 'Internal access',
  title: 'Desk is internal.',
  body: [
    'Desk is WOLVSTREET’s own operation. It is not a product and not a place to take part: it has no participants, no clients and no public sign-in.',
    'Access to Desk is restricted to WOLVSTREET. Public information about it is limited to conduct, principles and careers.',
  ],
  facts: [['Nature', 'Internal operation'], ['Public participation', 'None'], ['Access', 'Restricted to WOLVSTREET']],
  link: { to: '/desk', label: 'About Desk' },
}

export const PRINCIPLE = {
  label: 'Principle',
  title: 'One identity. Each environment, its own rules.',
  principle: 'Identity is not participation.',
  body: [
    'One WOLVSTREET ID spans the ecosystem. It establishes who you are, wherever you are in WOLVSTREET.',
    'Each environment owns its participation rules: who can take part, how, and what taking part gives access to. Your ID never grants participation by itself.',
  ],
  link: { to: '/academy', label: 'Browse the Academy' },
}

// The application host's Access screen (/auth/sign-in, /auth/register; Issue
// #106): its threshold statement. It introduces the four environments with
// their descriptions from ENVIRONMENTS in site.js, the public site's own
// source, and never their rollout or availability state (Roshan, Issue #106):
// whether something can be joined is stated where it can be joined, such as
// an event's page, and later on the signed-in dashboard.
export const ACCESS_SCREEN = {
  label: 'WOLVSTREET Access',
  statement: 'One identity across the WOLVSTREET ecosystem.',
  ledgerLabel: 'Where your ID works',
  note: 'Your WOLVSTREET ID establishes who you are. Each environment has its own way to take part.',
}
