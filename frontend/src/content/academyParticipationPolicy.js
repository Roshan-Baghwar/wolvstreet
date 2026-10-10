// The Academy participation-policy wording, keyed by the exact version the
// backend publishes (OQ-4, Academy spec §9.9.3). The backend's
// ACADEMY_PARTICIPATION_POLICY_VERSION decides which version is accepted;
// this module only says what each known version reads.
//
// Rules (§9.9.3):
// - Lookup is by exact key. No prefix matching, no fallback: a version that is
//   not a key here is unknown, and an unknown version shows no wording, no
//   acknowledgement and sends nothing (it fails closed).
// - A published (non-draft) version's text is immutable once merged, and a
//   version identifier is never reused for different text. Old versions stay
//   here so past evidence can be interpreted. There is no published version
//   yet: the wording awaits legal review.
// - DRAFT_POLICY_VERSION is the one supported draft identifier. A draft
//   identifier is mutable (§9.9.3 draft mode, point 1), so it tracks the §9.9.9
//   development draft as that changes. It exists only in development builds:
//   behind import.meta.env.DEV, which a production build replaces with false,
//   so the draft text never reaches a production bundle
//   (scripts/check-production-bundle.mjs verifies it). The backend
//   independently refuses a draft- version outside development and test.

export const DRAFT_POLICY_VERSION = 'draft-academy-participation'

const versions = {}

if (import.meta.env?.DEV) {
  versions[DRAFT_POLICY_VERSION] = Object.freeze({
    draft: true,
    notice: 'Unreviewed development draft — not approved policy. Not legally reviewed and not published.',
    title: 'Before you register',
    // Academy spec §9.9.9, sentences S1–S10, grouped as there.
    paragraphs: Object.freeze([
      'This applies to this free, online WOLVS Academy event. Taking part requires no purchase, payment or deposit.',
      'The event is educational. It doesn’t give trade signals or recommendations, or instructions to make any trade. WOLVSTREET doesn’t manage, execute or facilitate trades or accounts for participants through the event.',
      'You decide independently whether to trade and what actions to take. WOLVSTREET does not make those personal trading decisions for you.',
      'Trading involves risk, and leveraged or derivative products can result in losses. Taking part in this educational event does not establish that trading is suitable for you.',
      'No returns, income, trading success or other financial outcome is promised. Attending doesn’t give a certificate, credential or eligibility for any other WOLVSTREET programme.',
      'Please engage respectfully. Don’t harass or disrupt others, and don’t use the event or your access to it to solicit, spam or promote unrelated products or services. WOLVSTREET may cancel your registration or remove your access for material disruption, harassment, solicitation or spam, or another material breach of these expectations.',
      'Events and sessions may be rescheduled or cancelled.',
    ]),
    checkboxLabel: 'I have read and acknowledge the participation expectations and risk information above.',
  })
}

export const PARTICIPATION_POLICY_VERSIONS = Object.freeze(versions)

// The wording for exactly `version`, or null when it is not a known version.
export function participationPolicyContent(version, known = PARTICIPATION_POLICY_VERSIONS) {
  return typeof version === 'string' && Object.hasOwn(known, version) ? known[version] : null
}
