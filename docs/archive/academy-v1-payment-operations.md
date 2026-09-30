> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Academy V1 course-payment recovery

An ordinary Academy course payment is separate from an evaluation fee. The
enrollment row serializes collection attempts on PostgreSQL. A Paid course row
closes the obligation; neither another manual payment nor another usable gateway
link may be created. Another ordinary row cannot become Paid. Repeating Paid on
the same manual row retains its existing 409 behavior; a duplicate verified
gateway webhook remains a successful `already_processed` response.

Manual creation reuses an existing Pending manual row. Record it Paid only after
receipt, or use **Mark Failed** only when nothing was collected. Failed/Refunded
attempts stay in history and permit a new attempt. A Pending manual row blocks a
new gateway link until resolved.

For a Pending gateway row, **Retrieve Existing Link** fetches the saved
`gateway_order_id` from Razorpay. The URL comes from Razorpay's response; it is
not guessed or stored in React as the sole recovery mechanism. A known link ID is
preserved even if the original response omitted its URL. A usable existing link
is returned without creating another row or link. Confirmed expired/cancelled
links become Failed, preserving history; refresh and create a new attempt.

A failure before dispatch because local credentials are missing becomes Failed
and can be retried after configuration is fixed. A timeout or ambiguous gateway
failure remains Pending: the request may have reached Razorpay. The payment UUID
is displayed for reconciliation. It blocks both another gateway attempt and
manual collection; generic manual PATCH cannot close or fake a gateway result.
An operator must locate the request using `notes.payment_id` in Razorpay/logs.
If a link exists, recover its verified link ID in the existing row through a
controlled database correction, then retrieve it normally. If the operator
proves no payment was received and no usable link exists, a controlled correction
can mark that row Failed. Such exceptional corrections must lock the enrollment,
recheck other Paid/Pending rows and retain the audit row/reference. There is no
automatic timeout retry or new administrative reconciliation workflow in V1.

If another already-issued historical link reports payment after this obligation
is Paid, the webhook returns a conflict. Resolve the actual gateway receipt
operationally; do not mark a second ordinary course row Paid or delete history.

**Refresh Payments** fetches enrollment and payment state, clears any displayed
link, and hides collection controls when a Paid row exists. It does not poll or
pull settlement status directly from Razorpay: verified gateway activity arrives
through the existing webhook. A successful payment received before required
consents displays a warning even if enrollment is Active.

# Frontend API configuration

Copy `frontend/.env.example` to `frontend/.env` for local customization. Set
`VITE_API_BASE_URL` to the complete backend API prefix, including `/api/v1`.
Without it, development falls back to `http://localhost:8000/api/v1`.
Vite injects this value at build time, so supply the deployed backend URL before
`npm run build` and rebuild when it changes. Configure backend CORS to allow the
frontend origin. This value is public configuration, never a secret. No production
domain is assumed by this repository.
