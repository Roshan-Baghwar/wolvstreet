// Homepage working copy, not approved public copy. Every statement is taken
// from the product architecture (v2.1), the vision and the Desk vision; none
// of it is activity, data or a claim about results.

export const OPENING = {
  primary: { href: '#academy-events', label: 'See upcoming events' },
  secondary: { href: '#structure', label: 'How WOLVSTREET is organised' },
}

// Environments are listed from content/site.js; this only groups them.
export const STRUCTURE = {
  label: 'How WOLVSTREET is organised',
  title: 'Four public environments. One internal operation.',
  groups: [
    { id: 'participation', label: 'Participation · Public', ids: ['academy', 'lab', 'floor', 'mind'] },
    { id: 'organisation', label: 'Organisation · Internal', ids: ['desk'] },
  ],
  note: 'Academy, Lab and Floor are a progression of increasing depth, entered by choice rather than by pressure. Mind supports every stage. Desk is WOLVSTREET’s own operation and is not offered to anyone.',
}

export const ACADEMY_DOOR = {
  label: 'WOLVS Academy · Learn',
  title: 'The open door.',
  lead: 'Education should not require anyone to buy into WOLVSTREET first. Learn in the open, judge how WOLVSTREET thinks, and decide independently whether deeper involvement is relevant.',
  facts: [['Access', 'Free · browse without an account'], ['Delivery', 'Digital-first'], ['Format', 'Open sessions, workshops, bootcamps']],
  link: { to: '/academy', label: 'Visit the Academy' },
  listTitle: 'Upcoming events',
  loading: 'Loading the Academy calendar.',
  empty: 'No upcoming Academy events are published at the moment.',
  error: 'The Academy calendar could not be loaded just now.',
  retry: 'Try again',
}

export const PRINCIPLES = {
  label: 'Method',
  title: 'Build capability, not dependency.',
  lead: 'WOLVSTREET teaches people how to think about markets and financial decisions, rather than making them dependent on it for signals or predictions.',
  items: [
    ['Capability over dependency', 'WOLVSTREET develops people’s own judgement. It does not tell anyone what trade to take.'],
    ['Process over prediction', 'A good decision can lose money and a bad one can make money. The quality of the decision and the process is what is measured.'],
    ['Risk first', 'Limits and controls are designed before capital is at risk, not discovered after a loss.'],
    ['Evidence over conviction', 'Market ideas are hypotheses. They are tested, measured, challenged and discarded when the evidence says so.'],
    ['Measured development', 'Knowledge, practice, application, measurement, feedback. Development is measured, not consumed.'],
    ['Independence over time', 'The aim is a person who can evaluate their own decisions without WOLVSTREET.'],
  ],
}

export const DESK = {
  label: 'Organisation · WOLVSTREET Desk',
  title: 'How WOLVSTREET operates.',
  principle: 'Capital is sacred. Rules come before emotions.',
  body: [
    'WOLVSTREET Desk is intended as WOLVSTREET’s internal proprietary research and systematic trading operation. It is intended to use only WOLVSTREET’s own capital.',
    'Desk is not a product. It has no customers, accepts no external capital, and offers no accounts, signals or allocations. Its strategies, positions and views are never shared with anyone who takes part in Academy, Lab, Floor or Mind.',
  ],
  facts: [['Nature', 'Internal proprietary operation'], ['Capital', 'WOLVSTREET’s own only'], ['Offered to the public', 'No'], ['Status', 'Planned · research standards and risk controls come before any capital']],
  links: [{ to: '/desk', label: 'WOLVSTREET Desk' }, { to: '/about', label: 'About WOLVSTREET' }],
}
