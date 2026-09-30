> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Consent document operations

Consent templates and student-signed consents use immutable PDF evidence tied to an exact template version. Administrator verification records an internal review decision only; it is not cryptographic signature validation, notarization, legal advice, or an e-signature service.

## Threat model and acceptance policy

Client filenames, extensions, multipart MIME values, PDF magic bytes, and antivirus results are not trusted independently. The pipeline rejects renamed files, malformed or truncated PDFs, prefixed/appended polyglots, encrypted/password-protected PDFs, excessive pages or object graphs, JavaScript, document open/additional actions, launch actions, embedded files, file attachments, rich media, XFA, submission/import/external actions, and URI actions. Consent PDFs have no operational need for active hyperlinks, so URI actions are rejected rather than allowlisted. Exact submitted bytes are accepted or rejected; documents are never sanitized or rewritten.

`pypdf` performs a strict structural parse, catalogue/page validation, and bounded iterative graph inspection with cycle detection. Limits are configured through `MAX_CONSENT_UPLOAD_BYTES`, `MAX_CONSENT_PDF_PAGES`, `MAX_CONSENT_PDF_OBJECTS`, and `MAX_CONSENT_PDF_TRAVERSAL_DEPTH`. Ordinary static text, images, and signature fields remain supported. File-size, parser, graph, and ClamAV stream limits reduce resource-exhaustion risk; operators must still apply host/container CPU and memory limits around the API and scanner.

## Security states

Every stored template or signed-consent artifact has one server-controlled state:

- `QUARANTINED`: untrusted upload; unavailable to publish, verify, readiness, or download.
- `CLEAN`: structural validation and the configured mandatory malware scan succeeded.
- `REJECTED`: prohibited PDF structure/active content or malware was detected.
- `SCAN_ERROR`: malware scanning or promotion could not complete; fail closed.
- `LEGACY_UNSCANNED`: pre-migration evidence that has not completed reconciliation.
- `STRUCTURAL_ONLY`: parsing passed but malware screening was deliberately disabled in a non-production environment; this is not clean.
- `CHECKSUM_MISMATCH`: immutable stored bytes no longer match recorded SHA-256; this blocks use even if an earlier scan passed.

Transitions, bounded reason codes, timestamps, validator/scanner identity and versions, and signature database version where available are recorded by the backend. Append-only security events retain transitions and download allow/deny records without raw scanner output, document content, or filesystem paths.

## Quarantine, scanning, and promotion

New uploads stream to `CONSENT_QUARANTINE_ROOT` under a server-generated key. The root must be private, distinct from `CONSENT_STORAGE_ROOT`, and must never be statically served. Storage-key resolution rejects absolute paths, parent traversal, and paths resolving outside the configured root. Unique hard-link finalization prevents overwrite; temporary files are fsynced and removed on failure.

After the quarantine database state is durable, the backend validates the exact quarantined bytes and streams them to `clamd` using bounded `INSTREAM`. It never invokes a shell or passes a user-controlled filename to ClamAV. Connection/read timeouts are configured. Clean bytes are copied atomically into trusted storage, the database commits as `CLEAN`, and only then is the quarantine copy deleted. A failed database commit removes the newly promoted trusted copy and leaves the durable quarantined record reprocessable. Unsafe/error bytes remain isolated and blocked.

`CONSENT_MALWARE_SCANNER_MODE=clamav` is mandatory in staging and production, together with an explicit private `CLAMAV_HOST`. Scanner unavailability, timeout, malformed protocol responses, and errors never produce `CLEAN`. `structural_only` is permitted for development but produces the visibly blocked `STRUCTURAL_ONLY` state. The deterministic scanner is dependency-injected for tests and configuration rejects it outside `ENVIRONMENT=test`.

Rejected, infected, and scanner-error files are retained in private quarantine as incident evidence. There is no normal download or automated deletion endpoint. Until legal/security retention periods are approved, operators must preserve them, restrict access to the service account and designated incident responders, and document approved secure deletion separately. Never copy quarantine into normal trusted-document delivery. A future retention/purge policy and object-storage adapter remain operational decisions.

## Publication, verification, readiness, and delivery

A template can publish only when its artifact is `CLEAN` and SHA-256 still matches. A signed consent can be verified only under the same conditions. Academy and Lab readiness joins the consent to its clean artifact; quarantined, rejected, scanner-error, structural-only, legacy-unscanned, missing, and mismatched artifacts do not count. Lab still requires its two distinct Lab templates. Academy retains only the explicit historical URL-only `is_legacy_accepted` exception: it is displayed as legacy provenance and is never described as scanned. Uploaded legacy evidence does not receive that exception.

All delivery requires admin authentication, clean state, and a fresh checksum match. Responses use `application/pdf`, `Content-Disposition: attachment` with a server-generated filename, `X-Content-Type-Options: nosniff`, `Cache-Control: private, no-store, max-age=0`, and `Pragma: no-cache`. No inline preview exists. The frontend initiates an authenticated download and promptly revokes its temporary object URL. APIs never expose storage keys, paths, antivirus signatures, raw scanner output, or stack traces.

The unified admin catalogue and enrollment workspace display scanning/quarantined, clean, rejected, scanner-error, legacy-unscanned, structural-only, and checksum-mismatch states plus bounded reason text and latest check time. Publish, Verify, and Download are disabled unless clean. A rejected/failed signed upload may be superseded by a corrected submission without deleting history. There is no “mark clean” action.

## Existing-artifact reconciliation

The migration labels every existing local artifact `LEGACY_UNSCANNED`; it never assumes old evidence is clean. Back up the database and trusted consent root as one matched set, verify the backup, then report first:

```powershell
python -m app.scripts.reconcile_consent_artifact_security --limit 100
```

After reviewing counts and confirming the mandatory scanner is healthy, apply the same bounded batch:

```powershell
python -m app.scripts.reconcile_consent_artifact_security --limit 100 --apply
```

The authenticated `POST /api/v1/consents/security/reconcile` endpoint offers the same dry-run-by-default operation. Processing uses stable template-first/UUID ordering and is idempotent. It verifies existence and immutable SHA-256 before parsing/scanning. Missing, mismatched, malformed, infected, and scanner-failed evidence stays blocked. Unsafe legacy bytes are moved into quarantine after the database transition succeeds; exact bytes are never rewritten or replaced.

Continue in bounded batches until dry-run reports zero candidates. Investigate missing/mismatched evidence against the matched backup; do not generate replacement evidence or change its checksum. Periodic reporting and quarantine/storage monitoring are deployment responsibilities; this batch adds no scheduler or job queue.

## Backup, rollback, and incidents

Back up database state, trusted storage, and access-controlled quarantine metadata consistently. Restore database and trusted files together, then run dry-run reconciliation/checksum verification before reopening delivery. The migration downgrade refuses when consent/template/security history exists because the prior schema cannot represent security truth; empty downgrade/re-upgrade remains available for verification.

For malware or integrity incidents: block delivery, preserve security events and quarantine bytes, isolate scanner/API hosts if compromise is suspected, rotate service credentials when warranted, inspect access/download history, restore only from a verified matched backup, and obtain security/legal approval before deleting evidence. Never disclose scanner signatures or raw paths through the UI.

Remaining decisions are an approved rejected-file retention duration/deletion procedure, filesystem encryption and backup ownership, scanner capacity/monitoring thresholds, and a future encrypted object-storage adapter. OCR, sanitization, inline preview, public upload, e-sign integration, and RBAC redesign are outside this batch.
