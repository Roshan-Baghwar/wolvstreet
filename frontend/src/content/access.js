// Public Access page copy derived from the product architecture (§30, §48.1)
// and the current implementation. It describes access as it is today:
// browsing is open; an existing WOLVSTREET identity can sign in on the
// application host; accounts are created only through an event's
// registration (no standalone signup, FQ-20, Issue #106). Whether an event
// can be registered for is stated on the event itself, so this copy makes no
// claim about it either way.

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
  identity: 'A person has one WOLVSTREET identity. Signing in establishes who you are; taking part in an environment is a separate relationship that each environment holds for itself, and what you can see follows from that relationship.',
  pathLabel: 'Academy participation',
  steps: [
    ['Public Academy', 'Read about the Academy and its programme of open sessions, workshops and bootcamps.', 'Open'],
    ['Choose an event', 'Browse published events and read the detail of each one.', 'Open'],
    ['Register', 'Register for an event, or for its waitlist when it is full, using a WOLVSTREET identity. Each event page says whether registration is open.', 'From the event page'],
    ['Participate', 'With authenticated participant access, see your registrations, your attendance and the event’s resources.', 'Not yet available'],
  ],
  note: 'Accounts are created only through an event’s registration: use Register on an event page while its registration is open. If you already have a WOLVSTREET identity, you can sign in.',
  signIn: { to: '/auth/sign-in', label: 'Sign in' },
}

// [id, name, current access model, contextual entry]
export const ENVIRONMENT_ACCESS = {
  label: 'Environment access',
  title: 'Each environment decides its own access.',
  lead: 'Access is reached through the environment you are taking part in, not through one general account. Only the Academy is open today.',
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
    'Participant access will open with Academy registration. Other environments will describe their own access when they are ready, and not before.',
  ],
  link: { to: '/academy', label: 'Browse the Academy' },
}
