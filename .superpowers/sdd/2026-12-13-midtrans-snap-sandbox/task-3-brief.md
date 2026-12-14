# Task 3 Brief — Verified Notifications and Reconciliation

## Authority

- Plan: `docs/superpowers/plans/2026-12-13-midtrans-snap-sandbox.md`, Task 3.
- Approved design: `docs/superpowers/specs/2026-12-13-midtrans-notification-design.md`.
- Payment 1 and Payment 2 are complete; use the existing `Pembayaran`, `ReservasiStok`, and Sandbox adapter.

## Goal

Accept authentic Midtrans notifications and reconcile pending payments on demand, while changing stock only once after provider status is confirmed.

## Files

- Create `backend/app/routers/pembayaran.py`.
- Modify `backend/app/main.py`, `backend/app/services/pembayaran_midtrans.py`, `backend/app/services/transaksi.py`, `backend/app/services/reservasi.py`, and `backend/app/routers/transaksi.py`.
- Create `backend/tests/test_midtrans_notifications.py`.
- Do not add a periodic worker or database migration unless a demonstrated requirement makes one necessary.

## Contract

- Public `POST /api/pembayaran/midtrans/notifikasi` validates Midtrans `signature_key` using SHA-512 of the exact string concatenation `order_id + status_code + gross_amount + ServerKey`; compare signatures in constant time.
- A notification counts as success only when `status_code == "200"`, `transaction_status` is `settlement` or `capture`, and `fraud_status` is absent or `accept`. Since `transaction_status` and `fraud_status` are not in the signature, confirm every success notification with the provider status API before changing stock; retain the hold if provider status is not successful or cannot be verified.
- Before applying status, match the exact stored `order_id` and rupiah amount. Provider status responses must carry parsed `order_id` and `gross_amount` metadata for the same checks.
- `terapkan_status_midtrans(db, order_id, status, provider_verified=False)` changes the payment, transaction, stock, and hold atomically under payment/product-row locks. Duplicate transitions are safe. Only confirmed success decreases stock once; only provider-confirmed failure/expiry releases the hold. If a signed success races with a terminal payment update, re-query Midtrans before applying it.
- Authenticated `GET /api/pembayaran/{transaksi_id}/status` is limited to the transaction owner or admin; another cashier gets 404.
- The status response is `{id, status, payment_status}`, matching checkout's existing response field names.
- On-demand reconciliation runs on status requests, matching idempotent retries, and before a new transaction's stock validation, for pending payments with uncertain Snap session state or expired payment time. Provider errors, mismatched metadata, and pending results retain the hold. Status/notification requests surface provider verification failures as 503; new-transaction preflight logs and continues to normal stock checks.
- Browser redirects are never payment proof. Never expose provider credentials or raw provider errors.

## Required tests

`test_invalid_signature_does_not_change_payment`, `test_non_ascii_signature_is_rejected_without_server_error`, `test_malformed_notification_is_rejected`, `test_unknown_order_is_rejected`, `test_notification_order_and_amount_must_match`, `test_success_status_requires_status_code_200`, `test_success_status_requires_accepted_fraud_status_when_present`, `test_capture_without_fraud_status_is_successful`, `test_success_notification_is_verified_with_provider_status`, `test_provider_status_mismatch_keeps_hold`, `test_status_endpoint_requires_owner_or_admin`, `test_success_notification_decrements_stock_once`, `test_duplicate_success_notification_is_idempotent`, `test_late_failure_does_not_overwrite_settlement`, `test_success_notification_rechecks_if_payment_turns_terminal_before_lock`, `test_expired_or_uncertain_hold_releases_only_after_provider_confirmation`, `test_new_transaction_reconciles_expired_hold_before_stock_check`, and `test_idempotent_checkout_retry_reconciles_uncertain_payment`.

Run focused tests:

```powershell
python -m pytest -q tests/test_midtrans_notifications.py tests/test_midtrans_provider.py
```

Run the full backend suite before completion:

```powershell
python -m pytest -q
```
