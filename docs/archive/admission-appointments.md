> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Admission appointments

Admission appointments are admin-managed scheduling records for existing public
enquiries. Each appointment belongs to a `Lead`; creating or completing one does
not create a student, enrollment, payment, consent, or admission outcome.

Appointments begin as `scheduled` and may become `completed`, `cancelled`,
`no_show`, or `rescheduled`. Terminal states cannot be reopened. Rescheduling is
append-only: the original is marked `rescheduled`, a new `scheduled` row is
created in the same transaction, and the new row points to the original through
`rescheduled_from_id`. Database indexes prevent a lead from having more than one
active scheduled appointment and prevent multiple direct replacements.

Clients must submit `scheduled_at` with an explicit UTC offset and a valid IANA
display timezone such as `Asia/Kolkata`. The instant is normalized to the
backend's timezone-naive UTC persistence format. API responses attach the UTC
offset again; future clients should convert that instant using the separately
stored display timezone.

All appointment endpoints require an authenticated admin. Responses may contain
internal notes and must not be exposed through public lead APIs. This first
version deliberately excludes public self-booking, availability calendars,
notifications, meeting-link generation, student conversion, enrollment, and
payment collection. Scheduling leaves the lead status unchanged because the
existing `visit_scheduled` state does not accurately describe phone and video
appointments.
