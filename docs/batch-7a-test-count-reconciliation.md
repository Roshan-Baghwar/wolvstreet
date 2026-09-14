# Batch 7A backend test-count reconciliation

This appendix records the mandatory Batch 7B preflight comparison. The
pre-Batch-7A merge commit `3e058c23615a2b15795eea4fba65e10cff775f9d`
collects 375 pytest node IDs. The Batch-7A merge state at
`8af652fc6a63ebc507f3fc6161f68b3e698779be` collects 347. Comparing the
actual collected IDs found 47 removed IDs and 19 added IDs: a net reduction
of 28.

The reduction is intentional. Batch 7A closed the generic payment and
subscription write paths that previously implemented an unsupported product
lifecycle. It replaced positive tests of those paths with controlled rejection,
historical-read-only, and purpose-aware lifecycle tests. No collection errors,
renames outside the two edited legacy suites, or unrelated parameter changes
were found.

## Exact node mapping

| Previous test node(s) | Count | Reason removed or changed | Replacement coverage / current test node(s) |
| --- | ---: | --- | --- |
| `test_release_repairs.py::test_manual_pending_reused_and_paid_obligation_closed` | 1 | Exercised the now-closed generic Academy payment endpoint. | `test_release_repairs.py::test_generic_academy_finance_is_closed_and_history_remains_readable`; `test_product_write_lockdown.py::test_academy_generic_payment_and_link_require_billing_order[*]`; purpose-aware settlement remains in `test_academy_billing.py::test_manual_settlement_advances_academy_once_without_lab_period`. |
| `test_release_repairs.py::test_failed_payment_history_allows_new_attempt[failed]`, `[refunded]` | 2 | Parameter cases belonged to generic Academy payment-attempt creation. | Generic creation rejection is covered for every enrollment status by `test_academy_generic_payment_and_link_require_billing_order[*]`; purpose-aware terminal/mismatch behavior remains in `test_academy_billing.py::test_mismatch_and_terminal_order_are_rejected`. |
| `test_release_repairs.py::test_gateway_reuse_and_manual_interlock` | 1 | Tested generic link/manual interlock rather than a BillingOrder. | Academy order idempotency: `test_academy_billing.py::test_order_is_server_classified_and_idempotent`; Lab link reuse: `test_lab_membership_billing.py::test_payment_link_uses_trusted_order_metadata_and_is_reused`. |
| `test_release_repairs.py::test_incomplete_gateway_response_keeps_recoverable_id` | 1 | Tested the retired generic Academy gateway path. | Purpose-aware provider recovery remains in `test_lab_membership_billing.py::test_gateway_failure_leaves_recoverable_pending_order`; generic writes are rejected by `test_academy_generic_payment_and_link_require_billing_order[*]`. |
| `test_release_repairs.py::test_manual_pending_blocks_gateway_until_failed` | 1 | Tested generic payment mutation that Batch 7A forbids. | BillingOrder settlement/link state is covered by the Academy and Lab billing suites; generic rejection is covered by `test_academy_generic_payment_and_link_require_billing_order[*]`. |
| `test_release_repairs.py::test_unknown_gateway_outcome_blocks_retry` | 1 | Tested the retired generic gateway endpoint. | Recoverable provider failure remains in `test_lab_membership_billing.py::test_gateway_failure_leaves_recoverable_pending_order`; no generic retry can now be initiated. |
| `test_release_repairs.py::test_local_gateway_configuration_failure_allows_recovery` | 1 | Tested the retired generic gateway endpoint. | Purpose-aware recovery remains in `test_lab_membership_billing.py::test_gateway_failure_leaves_recoverable_pending_order`. |
| `test_release_repairs.py::test_confirmed_unusable_gateway_allows_recovery[expired]`, `[cancelled]` | 2 | Removed parameter cases belonged to generic gateway links. | Lab link reuse/failure and BillingOrder terminal-state coverage remain in `test_payment_link_uses_trusted_order_metadata_and_is_reused`, `test_gateway_failure_leaves_recoverable_pending_order`, and `test_mismatch_and_terminal_order_are_rejected`. |
| `test_release_repairs.py::test_gateway_paid_blocks_second_payment_and_preserves_warning` | 1 | Tested settlement through the retired generic Academy path. | Exactly-once purpose-aware settlement remains in `test_academy_billing.py::test_manual_settlement_advances_academy_once_without_lab_period` and `test_lab_membership_billing.py::test_valid_webhook_is_idempotent_and_advances_once`. |
| `test_subscriptions.py::test_first_consent_succeeds_and_duplicate_is_rejected`; `test_same_consent_type_succeeds_for_different_enrollments`; `test_all_current_consent_types_succeed_for_same_enrollment` | 3 | These used the obsolete URL/unversioned consent compatibility flow embedded in the old subscription suite. | Versioned upload, uniqueness, type isolation, and readiness remain in `test_consent_documents.py` (`test_successful_upload_stores_metadata_and_exact_bytes`, `test_duplicate_upload_returns_conflict_without_orphan`, `test_programme_policies_replaces_evaluation_terms_for_new_operations`, `test_readiness_projection_is_status_aware_and_exposes_no_storage_keys`) and the Lab consent tests. |
| `test_subscriptions.py::test_terminal_enrollment_rejects_manual_payment[completed]`, `[withdrawn]`; `test_terminal_enrollment_rejects_payment_link[completed]`, `[withdrawn]` | 4 | Four parameter nodes were replaced because generic Academy payment/link creation is forbidden for every status, not only terminal statuses. | `test_product_write_lockdown.py::test_academy_generic_payment_and_link_require_billing_order[pending]`, `[active]`, `[completed]`, `[withdrawn]` checks both operations for all four states. |
| `test_subscriptions.py::test_payment_requires_all_consents_then_activates_enrollment`; `test_paid_payment_cannot_be_paid_again_or_changed`; `test_failed_enrollment_payment_link_keeps_pending_audit_record` | 3 | Generic payment-driven activation was superseded by BillingOrder-owned Academy/Lab activation. | `test_academy_billing.py::test_order_requires_verified_current_academy_consent`, `test_manual_settlement_advances_academy_once_without_lab_period`, `test_mismatch_and_terminal_order_are_rejected`; Lab equivalents remain in `test_lab_membership_billing.py`. |
| `test_subscriptions.py::test_create_subscription_for_monthly_product`; `test_create_subscription_rejects_one_time_product`; `test_create_subscription_rejects_duplicate`; `test_create_subscription_for_missing_enrollment` | 4 | Generic subscription creation was closed. Academy course terms and Lab membership periods now own supported lifecycle creation. | `test_subscriptions.py::test_historical_subscription_is_readable_but_all_generic_writes_are_closed[academy|lab|wolvs_floor]`; `test_missing_subscription_and_enrollment_still_return_not_found`; supported creation/duplication is covered in Academy lifecycle and Lab membership suites. |
| `test_subscriptions.py::test_get_existing_subscription`; `test_get_subscription_for_enrollment_without_subscription`; `test_get_subscription_for_missing_enrollment`; `test_update_subscription_status`; `test_update_missing_subscription_status` | 5 | Consolidated and changed from generic mutation semantics to compatibility reads plus write rejection. | `test_historical_subscription_is_readable_but_all_generic_writes_are_closed[academy]`, `[lab]`, `[wolvs_floor]` and `test_missing_subscription_and_enrollment_still_return_not_found`. |
| `test_subscriptions.py::test_add_one_month_normal_date`; `test_add_one_month_january_31`; `test_add_one_month_leap_year`; `test_add_one_month_december_31` | 4 | Renamed and parameterized without losing cases. | `test_subscriptions.py::test_legacy_calendar_month_math_remains_stable[value0-expected0]` through `[value3-expected3]`. |
| `test_subscriptions.py::test_successful_recurring_payment_advances_subscription`; `test_successful_one_time_payment_does_not_advance_subscription`; `test_past_due_subscription_becomes_active_after_successful_payment`; `test_cancelled_subscription_is_not_reactivated_by_payment` | 4 | Generic payment-to-subscription advancement is no longer an allowed write path. | `test_subscriptions.py::test_legacy_advancement_helper_never_advances_floor_history`; purpose-aware Academy and Lab activation/renewal/terminal-state tests cover supported advancement. |
| `test_subscriptions.py::test_generate_subscription_payment_link`; `test_generate_payment_link_for_missing_subscription`; `test_generate_payment_link_handles_razorpay_failure` | 3 | Generic subscription payment-link generation was closed. | Historical read/write rejection and missing IDs remain in `test_historical_subscription_is_readable_but_all_generic_writes_are_closed[*]` and `test_missing_subscription_and_enrollment_still_return_not_found`; supported links remain in the Academy/Lab billing suites. |
| `test_subscriptions.py::test_payment_link_webhook_advances_subscription_once`; `test_duplicate_payment_link_webhook_does_not_advance_twice` | 2 | Generic subscription advancement was replaced by BillingOrder settlement. | `test_lab_membership_billing.py::test_valid_webhook_is_idempotent_and_advances_once`; Academy settlement idempotency remains in the Academy billing suite. |
| `test_subscriptions.py::test_webhook_amount_mismatch_rejected`; `test_webhook_currency_mismatch_rejected` | 2 | Removed duplicate generic-subscription fixtures, not mismatch coverage. | `test_production_readiness.py::test_webhook_rejects_mismatches_without_mutation[amount|currency|link|manual|float|payment]` and `test_lab_membership_billing.py::test_webhook_rejects_signature_amount_currency_and_order_reference`. |
| `test_subscriptions.py::test_webhook_invalid_signature_rejected` | 1 | Removed duplicate generic-subscription fixture. | `test_lab_membership_billing.py::test_webhook_rejects_signature_amount_currency_and_order_reference` and `test_legacy_archive.py::test_legacy_webhook_invalid_signature_is_rejected`. |
| `test_subscriptions.py::test_webhook_unknown_event_ignored` | 1 | Its generic subscription fixture was obsolete, but the signed unknown-event assertion was independent webhook coverage and had no exact replacement. | Restored before Batch 7B as `test_production_readiness.py::test_signed_unknown_webhook_event_is_ignored`, without recreating any enrollment, payment, or subscription lifecycle. |

## Added node accounting

Batch 7A added nine nodes in `test_product_write_lockdown.py`, one consolidated
node in `test_release_repairs.py`, and nine nodes in `test_subscriptions.py`.
The latter include four calendar-month parameter cases, three product-type
historical compatibility cases, one missing-resource case, and one legacy Floor
advancement guard. Total additions: 19.

The only modified test nodes outside those replacement files retained their
identities: `test_consent_documents.py` and `test_production_readiness.py` were
adjusted to expect the new controlled policy response. No Academy, Lab,
consent, appointment, payment, webhook, Finance, Dashboard, migration, archive,
or other unrelated test node disappeared. The one genuinely unrelated webhook
assertion was restored as a focused test, bringing the post-reconciliation
collection to 348 without reasserting any forbidden generic lifecycle behavior.
