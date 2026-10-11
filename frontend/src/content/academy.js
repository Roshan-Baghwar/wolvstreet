// Academy working copy, not approved public copy. Every statement is taken
// from the product architecture (v2.1 §3.2, §4, §7, §51), the Academy
// specification (§2, §3, §13, §17) and the UX specification (§14.1); none of
// it is activity, data or a claim about results.

export const INTRO = {
  primary: { href: '#academy-events', label: 'See upcoming events' },
  secondary: { href: '#academy-method', label: 'How Academy works' },
}

export const DOOR = {
  label: 'Participation · Open',
  title: 'Education without buying in first.',
  lead: 'Academy is WOLVSTREET’s open educational layer. Anyone can learn from it, judge how WOLVSTREET thinks, and decide independently whether deeper involvement is relevant.',
  facts: [
    ['Cost', 'Free. No fees, subscriptions or paid tiers'],
    ['Browsing', 'No account needed'],
    ['Registering', 'One WOLVSTREET account, used across the institution'],
    ['Delivery', 'Digital-first; occasionally in person'],
  ],
  formatsTitle: 'Academy is organised around events, not classes.',
  formats: [
    ['Open session', 'A short educational session, typically one to two hours and online.'],
    ['Workshop', 'One or occasionally two sessions, more hands-on than an open session.'],
    ['Weekend bootcamp', 'A focused two-day programme, online or occasionally in person.'],
    ['Intensive bootcamp', 'Five to seven days, significantly deeper than an ordinary session.'],
  ],
}

export const EVENTS = {
  label: 'Calendar',
  title: 'Upcoming events',
  note: 'Times are given in each event’s own timezone.',
  loading: 'Loading the Academy calendar.',
  empty: 'No upcoming Academy events are published at the moment. New events are listed here as soon as they are published.',
  error: 'The Academy calendar could not be loaded just now.',
  retry: 'Try again',
}

export const METHOD = {
  label: 'Method',
  title: 'Build capability, not dependency.',
  lead: 'Academy teaches process and risk. Nothing in Academy tells anyone which trade to take.',
  pillarsTitle: 'What Academy covers',
  pillars: [
    ['Market education', 'Market mechanics, instruments, liquidity, leverage.'],
    ['Risk', 'Position sizing, drawdown, portfolio risk, risk psychology.'],
    ['Research', 'Market structure, macro themes, case studies, historical analysis.'],
    ['Process', 'Journaling, review, strategy development, discipline.'],
    ['Professional development', 'Trader development, research skills, financial careers, professional workflows.'],
  ],
  boundaries: 'Academy is not a signal service, a brokerage, a funded-trader or payout programme, or investment advice. It does not sell certificates and promises no results.',
}

export const ONWARD = {
  label: 'Beyond Academy',
  line: 'Academy creates no obligation. Some participants remain in Academy; some later choose WOLVS Lab, a separate environment for structured, measured development.',
  link: { to: '/lab', label: 'About Lab' },
}

export const EVENT_PAGE = {
  back: 'All Academy events',
  loading: 'Loading the event.',
  error: 'This event could not be loaded just now.',
  retry: 'Try again',
  notFoundTitle: 'Event not found',
  notFound: 'This Academy event does not exist or is not public.',
  timezoneNote: 'All times are in the event’s timezone.',
  sessionsTitle: 'Sessions',
  aboutTitle: 'About this event',
  registrationTitle: 'Registration',
  // The action is an intent-bearing entry to the registration destination on
  // the application host (Issue #106 Slice D-b, I-2). It is offered only
  // while the backend says registration is open.
  accountNote: 'Registering uses your WOLVSTREET account. You can sign in or create one on the next step, then confirm your registration.',
  otherEvents: 'See other Academy events',
}
