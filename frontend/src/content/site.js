// Site structure and working copy for the C3 foundation. Copy is working copy,
// not approved public copy; nothing here is real activity or data.

export const STATEMENT = 'WOLVSTREET is building a modern organization around global financial markets, technology and human performance.'
// The definition continues the wordmark: WOLVSTREET → "is building …".
export const CONTINUATION = 'is building a modern organization around global financial markets, technology and human performance.'
export const FOOTER_NOTE = 'WOLVSTREET does not provide trading signals, investment advice or managed accounts.'

// WOLVSTREET | Academy Lab Floor Mind | Desk About | Access
export const PRIMARY_NAVIGATION = [
  { id: 'environments', links: [['/academy', 'Academy'], ['/lab', 'Lab'], ['/floor', 'Floor'], ['/mind', 'Mind']] },
  { id: 'organisation', links: [['/desk', 'Desk'], ['/about', 'About']] },
]

// Quiet single entry point. There is no global Sign Up or Log In.
export const ACCESS = { to: '/access', label: 'Access' }

// The footer repeats the same structure; there are no legal pages yet, so none are linked.
export const FOOTER_NAVIGATION = [
  { id: 'participation', label: 'Participation', links: PRIMARY_NAVIGATION[0].links },
  { id: 'organisation', label: 'Organisation', links: PRIMARY_NAVIGATION[1].links },
  { id: 'participants', label: 'Participants', links: [[ACCESS.to, ACCESS.label]] },
]

// One institution, five environments. `pair` is the letter pair of the
// wordmark each environment sits under: WO · LV · ST · RE · ET.
export const ENVIRONMENTS = Object.freeze([
  {
    id: 'academy', pair: 'WO', name: 'Academy', verb: 'Learn', status: 'Open',
    line: 'Open education in how markets, risk and decisions actually work.',
    facts: [['Format', 'Open sessions, workshops, bootcamps'], ['Access', 'Free · browse without an account'], ['Delivery', 'Digital-first']],
  },
  {
    id: 'lab', pair: 'LV', name: 'Lab', verb: 'Develop', status: 'In development',
    line: 'Structured, measured development of professional capability.',
    facts: [['Method', 'Learn · Practise · Apply · Review · Demonstrate'], ['Measures', 'Development, not consumption'], ['Admission', 'By enquiry']],
  },
  {
    id: 'floor', pair: 'ST', name: 'Floor', verb: 'Practice', status: 'Planned',
    line: 'A professional environment for serious, sustained practice.',
    facts: [['Environment', 'Physical and virtual'], ['Purpose', 'Immersion, not instruction'], ['Status', 'In planning']],
  },
  {
    id: 'mind', pair: 'RE', name: 'Mind', verb: 'Sustain', status: 'Planned',
    line: 'Human performance and well-being, across every stage.',
    facts: [['Scope', 'Performance, resilience, well-being'], ['Relationship', 'Supports every environment'], ['Status', 'In planning']],
  },
  {
    id: 'desk', pair: 'ET', name: 'Desk', verb: 'Operate', status: 'Internal', internal: true,
    line: 'WOLVSTREET’s own market operation. Not a product.',
    facts: [['Nature', 'Internal proprietary operation'], ['Public role', 'Conduct, research, careers'], ['Offered to clients', 'No']],
  },
].map(item => Object.freeze({ ...item, path: `/${item.id}` })))
