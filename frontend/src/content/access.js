// Public Access page copy derived from the product architecture (§30, §48.1)
// and the current implementation. It describes access as it is today:
// browsing is open; anyone can create one WOLVSTREET ID and sign in with it on
// the application host (FQ-20 reversed, Issue #106); an ID establishes
// identity only, and each environment decides who takes part. Whether an
// event can be registered for is stated on the event itself, so this copy
// makes no claim about it either way.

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
  lead: 'Taking part, rather than reading, requires authenticated access. The Academy is the first environment where this applies.',
  identity: 'A person has one WOLVSTREET ID. Signing in establishes who you are; taking part in an environment is a separate relationship that each environment holds for itself, and what you can see follows from that relationship.',
  pathLabel: 'Academy participation',
  steps: [
    ['Public Academy', 'Read about the Academy and its programme of open sessions, workshops and bootcamps.', 'Open'],
    ['Choose an event', 'Browse published events and read the detail of each one.', 'Open'],
    ['Register', 'Register for an event, or for its waitlist when it is full, using your WOLVSTREET ID. Each event page says whether registration is open.', 'From the event page'],
    ['Participate', 'With authenticated participant access, see your registrations, your attendance and the event’s resources.', 'Not yet available'],
  ],
  note: 'You can create a WOLVSTREET ID at any time, or while registering for an event. Creating an ID registers you for nothing: you choose what to take part in.',
  signIn: { to: '/auth/sign-in', label: 'Sign in' },
  create: { to: '/auth/register', label: 'Create WOLVSTREET ID' },
}

// [id, name, current access model, contextual entry]
export const ENVIRONMENT_ACCESS = {
  label: 'Environment access',
  title: 'Each environment decides its own access.',
  lead: 'One WOLVSTREET ID works everywhere, but taking part is decided by each environment for itself. Only the Academy can be explored today; each Academy event says whether it is taking registrations.',
  rows: [
    ['academy', 'Academy', 'Public discovery; participant access when operational.', 'Register for an event'],
    ['lab', 'Lab', 'In development.', 'Not yet open'],
    ['floor', 'Floor', 'Planned.', 'Not yet open'],
    ['mind', 'Mind', 'Planned.', 'Not yet open'],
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

export const CURRENT = {
  label: 'Current state',
  title: 'Introduced in stages.',
  principle: 'Access follows capability. We do not expose systems before they are ready.',
  body: [
    'Access to WOLVSTREET is being introduced in stages. The public site exposes only what is operational today: open browsing, the Academy and its published events.',
    'Participant access begins with Academy registration. Other environments will describe their own access when they are ready, and not before.',
  ],
  link: { to: '/academy', label: 'Browse the Academy' },
}

// The application host's Access screen (/auth/sign-in, /auth/register; Issue
// #106): its threshold statement. The environments it lists, with their
// descriptions, come from ENVIRONMENTS in site.js, the public site's own
// source. Their status there says what is operational; here, beside sign-in,
// "Open" would read as "registration is open", which is decided per event
// (and stays closed while no participation policy is published). So the
// Academy is stated as explorable, never as open.
export const ACCESS_SCREEN = {
  label: 'WOLVSTREET Access',
  statement: 'One identity across the WOLVSTREET ecosystem.',
  ledgerLabel: 'Where your ID works',
  status: { academy: 'Publicly explorable' },
  note: 'Your WOLVSTREET ID establishes who you are. Each environment has its own way to take part.',
}
