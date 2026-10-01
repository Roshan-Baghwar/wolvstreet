// About page working copy, not approved public copy. Every statement is taken
// from the product architecture (v2.1), the vision and the Desk vision; none
// of it is activity, data or a claim about results.
import { FOOTER_NOTE, STATEMENT } from './site'

export const INTRO = { label: 'WOLVSTREET', title: 'About', line: STATEMENT }

export const STATEMENT_SECTION = {
  label: 'Statement',
  title: 'Markets, technology and people, developed with discipline.',
  body: [
    'Financial markets are where decisions are made under uncertainty. Technology is how those decisions are researched, measured and reviewed. Human performance is what makes them repeatable: the judgement, discipline and resilience of the people making them.',
    'WOLVSTREET brings the three together. It treats professional capability as something developed in stages, through disciplined practice and honest review, and not as something that can be predicted, sold or promised.',
    FOOTER_NOTE,
  ],
}

export const STRUCTURE = {
  label: 'How WOLVSTREET is organised',
  title: 'Participation and organisation.',
  participation: {
    id: 'participation',
    label: 'Participation · Public',
    lead: 'Four environments that people can take part in, in order of increasing depth. Entered by choice, not by pressure.',
    ids: ['academy', 'lab', 'floor', 'mind'],
  },
  organisation: {
    id: 'organisation',
    label: 'Organisation · Internal',
    lead: 'WOLVSTREET’s own operation. It is not offered to anyone and is not a fifth environment.',
    ids: ['desk'],
  },
  note: 'Academy, Lab and Floor are a progression. Mind supports every stage. Desk is separate from all four.',
}

export const CAPABILITY = {
  label: 'Capability model',
  title: 'Build capability, not dependency.',
  lead: 'WOLVSTREET develops people’s own judgement. The aim is someone who can evaluate their own decisions without WOLVSTREET.',
  steps: [
    ['Learn', 'Acquire the knowledge: how markets, risk and decisions work.'],
    ['Understand', 'Explain why something works, and where it does not.'],
    ['Practice', 'Repeat it deliberately, in a controlled setting.'],
    ['Apply', 'Use it inside a professional environment, under rules.'],
    ['Review', 'Examine the process and the decision, not only the outcome.'],
    ['Demonstrate', 'Show the capability with evidence, not assertion.'],
  ],
  principlesLabel: 'Principles',
  principles: [
    ['Process over prediction', 'A good decision can lose money and a bad one can make money. The quality of the process is what is measured.'],
    ['Risk awareness before exposure', 'Limits and controls are designed before capital is at risk, not discovered after a loss.'],
    ['Evidence and review', 'Ideas are hypotheses. They are tested, reviewed and discarded when the evidence says so.'],
    ['Disciplined development', 'Development is structured and measured, not consumed.'],
    ['Long-term professional development', 'Capability is built over years, not in a weekend.'],
  ],
}

export const OPERATES = {
  label: 'Operation',
  title: 'How WOLVSTREET operates.',
  principle: 'Capital is sacred. Rules come before emotions.',
  items: [
    ['Markets', 'Global financial markets are the subject: how they work, how risk behaves and how decisions are made inside them. WOLVSTREET studies and teaches them. It does not publish signals or predictions.'],
    ['Technology', 'WOLVSTREET builds its own platform so that development can be recorded and reviewed. It is built in stages, and only the Academy is public today.'],
    ['Human performance', 'Judgement suffers under pressure and fatigue. Mind exists to sustain the people doing the work, across every stage. It is planned and not yet offered.'],
    ['Conduct and discipline', 'Rules are written before they are needed. WOLVSTREET does not promise outcomes, income or returns to anyone.'],
  ],
}

export const CURRENT = {
  label: 'Current state',
  title: 'Being built deliberately.',
  lead: 'WOLVSTREET is being built deliberately. Its public participation layer and its internal capabilities are developing over time, and are described here as they are today, not as they are intended to become.',
  rows: [
    ['academy', 'Academy', 'Publicly active'],
    ['lab', 'Lab', 'In development'],
    ['floor', 'Floor', 'Planned · concept stage'],
    ['mind', 'Mind', 'Planned · concept defined'],
    ['desk', 'Desk', 'Planned · internal'],
  ],
  link: { to: '/academy', label: 'Begin with the Academy' },
}
