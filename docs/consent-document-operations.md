# Consent document operations

Batch 3 retains wet-ink/signed-PDF upload. An administrator creates and publishes an immutable template version, the signed PDF is uploaded against that exact version, and an explicit administrator action verifies or rejects the pending submission. “Verified” records WOLVSTREET's internal review decision only; it does not assert cryptographic signature validation, government e-sign verification, notarization, legal validity, or enforceability.

Only one template version per document type is published at a time. Publishing a replacement retires the previous version without changing historical consent links. Published and retired template content is immutable; corrections require a new version.

New submissions are `pending_verification`. They may become `verified` or `rejected`; a rejected submission is never changed to verified. Uploading a correction creates a new record and artifact and marks the rejected record `superseded`. Existing pre-Batch-3 records are retained as explicitly `is_legacy_accepted` records so already accepted enrollments remain compatible. New activation decisions count only verified or legacy-accepted records for each of the three existing required document types.

## Consent-template administration

Authenticated administrators manage the catalogue at `/admin/consent-templates`. The page separates the three current Academy documents, the two current Lab documents, and historical-only Evaluation Terms. It shows publication readiness, every draft/published/retired version, and the lifecycle identities and timestamps already recorded by the backend. Evaluation Terms remains listable and downloadable evidence, but it cannot be created or published for new use and never substitutes for Programme Policies.

To introduce a version, an administrator selects an allowed current document type, supplies the supported title/version/effective-date metadata, and uploads a PDF of at most 10 MB. The software creates a draft only. Legal and business approval happens outside this software; neither draft creation nor publication represents or fabricates legal approval. After that external decision, the administrator reviews the confirmation and publishes the approved draft. The server verifies the stored checksum, serializes publication for the document type, retires the prior published version when present, and keeps one published version per type. A stale concurrent confirmation receives `template_publication_conflict` and must be refreshed.

New signed submissions bind to the template version that is published for the correct Academy or Lab document type when the upload begins. Publishing a replacement does not change or invalidate historical verified consents: each consent retains its exact template-version relationship. Retiring the only published required version immediately blocks new signed uploads for that type, but does not delete metadata, PDFs, consent artifacts, or audit history. Retired and historical templates remain visible.

Template downloads use the authenticated API for drafts, published versions, retired versions, and historical Evaluation Terms. The server rechecks SHA-256 integrity before streaming an attachment with private/no-store and nosniff headers. The UI derives a safe filename from response metadata, never exposes storage paths or keys, and revokes temporary object URLs after initiating the download. Missing or mismatched artifacts produce stable structured errors.

The administrator display currently identifies lifecycle actors by a shortened internal admin identifier because template responses do not include an authoritative display-name snapshot. Enriching this with immutable actor names is follow-up work; the UI does not fabricate them.

## Admin enrollment workspace lifecycle

The admin workspace loads the current published template for each required document type and supplies its identifier automatically. It names every missing Academy or Lab type and links to the unified consent-template page while preserving a safe return path to the enrollment. Legal/business reviewers finalize wording outside the software; an authorized administrator creates and publishes that file, and only then can the workspace accept a signed PDF. If no version is published, upload is disabled and the workspace says so; it never invents legal text.

Upload is submission, not verification. A new PDF is shown as pending and does not satisfy readiness or enable consent-gated payment actions. An administrator must explicitly verify or reject it. Rejection requires a reason; a corrected upload creates a new current submission while the rejected/superseded record remains in history. The workspace uses the authenticated template and artifact download endpoints and never renders a legacy URL as a trusted document link.

Enrollment activation is decided by one backend readiness guard. A successful payment can be recorded once while consent remains incomplete; in that case the enrollment stays pending, the payment carries an operational `consent_warning`, and readiness reports `paid_awaiting_consent`. Verification of the final missing requirement re-runs the guard and activates an otherwise eligible paid enrollment. Direct status changes, manual settlement, gateway webhooks, and consent verification cannot bypass this rule. The verification and its audit event commit before activation is evaluated, so an unrelated activation blocker cannot erase the review decision.

Deploy the backend and updated admin frontend together. An old frontend omits the required template-version identifier and is incompatible with hardened uploads. Before deployment, run legacy reconciliation in report-only mode, resolve missing/unreconciled artifacts, confirm compatible records are deliberately marked, and retain matched database/storage backups.

Template and signed files live beneath `CONSENT_STORAGE_ROOT` using server-generated keys. Uploads are streamed through a controlled temporary file, size- and PDF-signature-checked, SHA-256 hashed, and atomically linked to a unique final path. Metadata and audit rows commit together. On a database failure the request-created final file is removed. A process crash after file finalization but before commit can leave an orphan, which reconciliation reports.

Downloads are admin-authenticated, verify SHA-256 first, use safe filenames and private/no-store headers, and commit integrity/download audit events before exposing bytes. Missing files return 404; missing legacy checksums and mismatches return 409. Paths are never returned by APIs or stored in audit metadata.

## Legacy reconciliation

The migration never reads the filesystem and never fabricates hashes. It creates deterministic legacy template associations and unreconciled artifact metadata for rows that already have storage keys. Run report-only mode first:

```powershell
python -m app.scripts.reconcile_consent_storage
```

To record hashes for existing, readable legacy files:

```powershell
python -m app.scripts.reconcile_consent_storage --apply
```

The command is idempotent and never deletes files. It reports missing files, mismatches, and orphan files. Existing non-null hashes are never replaced. Keep database and consent storage backups as a matched set, restore both together, and run report-only reconciliation after restore.

Batch 7C remains required for deep PDF structural parsing, active-content policy, malware scanning/quarantine, and production fail-closed scanner configuration. Batch 7B only checks the existing PDF signature/MIME/size constraints and immutable SHA-256 integrity; it deliberately changed template delivery from inline rendering to attachment download. Storage remains behind a small local adapter so encrypted object storage can replace it later. A future e-sign provider should add a separate provider adapter and provider evidence model without weakening immutable artifacts, exact template-version links, authenticated access, or audit history. Finer-grained consent permissions are also deferred; this batch uses the existing admin boundary.
