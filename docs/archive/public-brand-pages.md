> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Public brand pages milestone — 6 September 2026

## Implementation

Added `/about`, `/contact`, `/faq`, `/terms-and-conditions`, `/privacy-policy`, `/refund-policy`, and `/risk-disclosure` under the existing public layout. Home, Academy, Floor, login, and protected Admin routes remain in place. Header navigation and four footer groups share centralized configuration and per-route metadata.

New components/content: About and PageIntro, Contact, FAQ, faqContent, LegalPage, legalContent, publicConfig, PublicPages.css. PublicLayout, EnquiryForm, and PublicMotion.css were updated. Contact reuses the lead API with `interested_in: null` for general enquiries and the existing `academy` / `wolvs_floor` values. Name, email, and phone remain required; message is optional. No unsupported city field, new endpoint, database change, or dependency was introduced. Field errors are associated using aria-describedby and the first invalid field receives focus. API failures preserve the form for retry; a ref prevents duplicate in-flight submission.

Public body text is 17px, supporting text and controls generally 16px, leads 19px, field labels and practical notes 15px, and eyebrows 12px at a 16px root size. Legal copy has an 850px maximum container and generous line height. Existing product card, stage, and experience paragraphs now follow the public body token. Styles remain under public component classes.

The rectangular header uses a 65% dark surface with backdrop filtering and an approximately 86% scrolled surface, with opaque fallbacks. Its fixed layout slot prevents scroll-state layout shifts. Navigation collapses at 1100px. CTA labels, arrows, and pressed states no longer transform; border/background/text colours provide feedback. Navigation underline, card depth, accordion indicators, and entrance animations remain. Reduced-motion overrides remain scoped to the public site.

Inputs, select, and textarea use a constant two-pixel border, accent focus border, and no outer focus outline. Error borders use a distinct warm colour and accompanying text. Autofill styling preserves dark fill, readable text, and the caret without an outer box. Keyboard outlines remain on links and buttons.

## Business and legal assumptions

`frontend/src/pages/public/publicConfig.js` is the single source for the provisional contact email, intended domain, jurisdiction, absent phone/address, current status, and policy date. Repository search confirmed the provisional email and Jharkhand value occur only there in public source. The domain has not been purchased or mailbox verified. No phone, street address, incorporation, licence, registration number, or named office is invented.

All four legal documents are working drafts requiring qualified Indian legal review before public deployment. The drafts preserve mandatory consumer remedies and do not claim regulatory approval or guaranteed enforceability. Jharkhand jurisdiction is expressly subject to mandatory rights. Adult eligibility and contracting-party disclosures need business/legal confirmation before paid enrolment. Privacy content was checked against lead/student fields, enrolments, attendance, payment references, evaluations/rewards, consent-document metadata, and staff-token local storage. No public analytics integration was found. Retention periods, provider inventories, international transfers if applicable, statutory request handling, and security statements must be reconciled with actual production operations.

Review starting points: [Consumer Protection Act 2019, India Code](https://www.indiacode.nic.in/handle/123456789/21423?view_type=browse) and [MeitY data-protection rules and enforcement materials](https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa?pageTitle=Digit). These references do not establish compliance; counsel must check applicable provisions and commencement dates.

## Verification

- Production build: `npm run build` in frontend with process-local `VITE_API_BASE_URL=https://api.example.invalid/api/v1` passed. This is a non-live build fixture, not a production API configuration.
- `npm run lint` passed.
- `node --test tests/*.test.mjs`: all seven tests passed. Coverage includes general nullable lead interest, both product interests, API validation/network failures, shared navigation/route/metadata consistency, and existing auth/attendance tests.
- `git diff --check` passed; Git reported only expected Windows line-ending notices.
- Browser: all ten public routes loaded at 390, 768, and 1440px without document horizontal overflow. Direct navigation plus refresh passed for all ten at mobile width. Mobile main headings/paragraphs/status labels had no measured internal clipping.
- Mobile About and desktop FAQ screenshots reviewed. Mobile navigation opens, routes to About, and closes after navigation. FAQ expands using Enter and exposes aria-expanded/controlled regions. Current-route underline is present.
- Empty Contact submission focused the first invalid input; three required-field messages were associated with their inputs. Focused valid and invalid inputs had no outer outline. CTA and arrow computed transforms were none. No live lead was inserted during this verification; API transport is covered by mocked tests.
- Temporary 32px root-font harness checked Contact, About, FAQ, and Privacy at tablet width without document overflow, then was removed. This tests rem-based text enlargement, not native browser text-only zoom.
- `/admin` redirected to `/login`; the login rendered without `.pub-site`. No Admin source or global style was changed in this milestone. Authenticated dashboard interaction requires an available test session and was not re-run.
- Browser error log was empty in the final check.
- Tool limitations: native saved autofill, OS reduced-motion preference, native 200% text zoom, held pointer-active, and every loading/disabled visual state were not exercised end-to-end in this pass. Their CSS was reviewed; reduced-motion rules disable public animation/transition and CTA transforms are absent across states. These remain manual device checks before launch.

## Before deployment

- [ ] Purchase/verify wolvstreet.com and DNS.
- [ ] Provision and test contact@wolvstreet.com, then update provisional wording.
- [ ] Add genuine phone/address only when supplied and approved.
- [ ] Identify the actual contracting party; update legal identity when registered.
- [ ] Obtain Indian legal review of Terms and Conditions.
- [ ] Obtain Indian legal review of Privacy Policy and actual data operations.
- [ ] Obtain Indian legal review of Refund Policy.
- [ ] Obtain Indian legal review of Risk Disclosure and product claims.
- [ ] Confirm course/evaluation fees, taxes, invoicing, and enrolment disclosures.
- [ ] Confirm refund/cancellation handling, response ownership, and payment-provider rules.
- [ ] Configure the real HTTPS production API URL and CORS.
- [ ] Configure SPA fallback for every public and protected deep link.
- [ ] Verify one real lead submission and follow-up handling with approved test data.
- [ ] Confirm actual hosting, logging, storage, provider, retention, and privacy-request operations.
- [ ] Assess analytics/cookie requirements before adding tracking.
- [ ] Confirm effective dates, product availability, and every public claim.
- [ ] Complete native zoom, reduced-motion, autofill, and authenticated Admin device checks.

This report records implementation verification before finalization. The milestone is being finalized as one commit on dev. Commit, push, and CI outcomes are reported separately after execution. No merge or deployment is part of this milestone.
