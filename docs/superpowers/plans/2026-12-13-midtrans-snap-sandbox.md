# Midtrans Snap Sandbox and Refund Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace simulated QRIS checkout with a real Midtrans Snap Sandbox lifecycle, including verified notifications, stock reservations, and traceable full refunds.

**Architecture:** FastAPI creates Snap transactions with the Sandbox server key and returns a hosted checkout URL. A public notification endpoint verifies Midtrans authenticity and applies idempotent payment transitions; the browser return page reads the application status, never trusting client callbacks as proof of payment.

**Tech Stack:** FastAPI, SQLAlchemy/Alembic, `midtransclient` Python SDK, React/Vite, pytest, Midtrans Snap Sandbox.

**Spec:** [../specs/2026-12-13-kasirvision-roadmap-design.md](../specs/2026-12-13-kasirvision-roadmap-design.md)

**Provider references:** [Snap Integration Guide](https://docs.midtrans.com/docs/snap-snap-integration-guide), [Notifications/Webhooks](https://docs.midtrans.com/docs/https-notification-webhooks), [Refund eligibility](https://docs.midtrans.com/docs/how-can-i-refund-transaction).

## Global Constraints

- Only use Midtrans Sandbox credentials and URLs in the demo; never expose the Server Key to React or commit keys.
- Cash payments remain available and complete immediately after validation.
- `Snap` redirect/web page is the selected interface; payment success is decided only by verified provider status/notification.
- Hold stock while a valid Snap payment is pending; release on verified failure/expiry/cancel or expiry after confirming provider status.
- Duplicate webhooks/refund requests must not duplicate stock changes, sale records, or refunds.
- Refund only the full amount in this phase; only provider-supported settled methods use provider refund. Other methods require a manually recorded merchant refund.
- The currently documented provider-refund methods are card, e-wallet, QRIS, ShopeePay, and Akulaku; confirm current eligibility and settled/payable status before requesting a refund.
- Restore sellable inventory only after staff confirms returned goods are physically present and saleable; otherwise record waste.

## Review Focus

- Incorrect amount/order ID in a notification — reject it and leave payment/stock unchanged.
- Invalid signature or unknown order ID — reject without leaking payment/customer data.
- Duplicate/late notification after expiry or refund — state transition remains idempotent and does not decrement/restore stock twice.
- User returns from Snap before webhook arrives — UI shows pending and polls server status, never “success” prematurely.
- Payment type not eligible for provider refund — show manual-refund-required, never mark provider refund complete.

---

### Task 1: Payment/refund persistence and transaction state machine

**Files:**
- Modify: `backend/app/models/entities.py`
- Create: `backend/migrations/versions/0004_payment_refunds.py`
- Modify: `backend/app/schemas/__init__.py`
- Modify: `backend/app/services/transaksi.py`
- Modify: `backend/app/routers/transaksi.py`
- Modify: `backend/app/services/laporan.py`
- Create: `backend/tests/test_payment_state.py`

**Interfaces:**
- Consumes: Alembic upgrade from the migration-foundation plan.
- Produces: `Transaksi.status` states `menunggu_pembayaran|selesai|batal`; `Pembayaran.status` states `menunggu|berhasil|gagal|kedaluwarsa`; separate `Refund.status` states `menunggu|berhasil|manual_perlu_diproses|manual_berhasil|gagal`; `POST /api/transaksi` accepts `metode_bayar` `tunai|midtrans_snap`.

- [ ] **Step 1: Write failing tests** `test_snap_order_does_not_reduce_stock_while_pending`, `test_cash_order_still_completes_and_reduces_stock`, and `test_expired_reservation_checks_provider_before_release`.
- [ ] **Step 2: Run `python -m pytest -q tests/test_payment_state.py` from `backend`;** confirm current non-cash path immediately completes and has no payment record.
- [ ] **Step 3: Add `Pembayaran` and `Refund` entities and migration `0004_payment_refunds`** with unique provider order/refund IDs, amount, state, expiry, provider payment type, and timestamps.
- [ ] **Step 4: Add payment-owned stock reservation expiry** linked to the transaction, separate from the current five-minute abandoned-cart expiry; retain stock until provider terminal status or configured payment expiry is verified.
- [ ] **Step 5: Refactor transaction creation** so cash completes as today, while Snap creates a `menunggu_pembayaran` order and keeps the existing idempotency key/reservation without reducing stock.
- [ ] **Step 6: Update transaction serialization/list filters and reports** to exclude pending/failed/refunded amounts from completed sales while preserving historical `qris_simulasi` records.
- [ ] **Step 7: Run the state tests** and existing `python -m pytest -q`; confirm cash behavior and historical transaction reads remain valid.

### Task 2: Snap Sandbox provider adapter and checkout creation

**Files:**
- Modify: `backend/requirements.txt`
- Modify: `backend/app/config.py`
- Create: `backend/app/services/pembayaran_midtrans.py`
- Modify: `backend/app/routers/transaksi.py`
- Modify: `backend/app/schemas/__init__.py`
- Modify: `backend/app/models/entities.py`
- Create: `backend/migrations/versions/0005_midtrans_snap_session.py`
- Modify: `docker-compose.yml`
- Modify: `.env.example`
- Modify: `README.md`
- Create: `backend/tests/test_midtrans_provider.py`

**Interfaces:**
- Consumes: pending payment record from Task 1.
- Produces: `buat_snap(order_id: str, gross_amount: int, item_details: list[dict]) -> SnapSession` where `SnapSession` contains `token: str` and `redirect_url: str`; `ambil_status(order_id: str) -> ProviderStatus` where `ProviderStatus` contains normalized transaction state and payment type; and `minta_refund(order_id: str, amount: int, reason: str, refund_key: str) -> ProviderRefund` where the result identifies the provider refund and its current state. Persist the Snap token, redirect URL, and session-creation state on `Pembayaran` so idempotent retries reuse the original provider session and uncertain provider outcomes are reconciled rather than retried.

- [ ] **Step 1: Write failing adapter tests** for Sandbox URL selection, live-mode rejection, integer gross amount/order ID, network/provider error propagation, and missing Server Key.
- [ ] **Step 2: Run `python -m pytest -q tests/test_midtrans_provider.py` from `backend`;** confirm the provider adapter is missing.
- [ ] **Step 3: Add the official `midtransclient` dependency, `KV_MIDTRANS_SERVER_KEY`, `KV_MIDTRANS_CLIENT_KEY`, and `KV_MIDTRANS_IS_PRODUCTION` settings; forward Sandbox settings only to the backend container and document empty local `.env` placeholders.** Force `IS_PRODUCTION=0` for this plan's deployment configuration.
- [ ] **Step 4: Implement the provider adapter** with Sandbox configuration, reject startup when `KV_MIDTRANS_IS_PRODUCTION=1`, and map provider responses to internal typed values; add `POST /api/transaksi` response fields `payment_status` and `redirect_url` for Snap orders.
- [ ] **Step 5: Add migration `0005_midtrans_snap_session` and persist Snap token/redirect URL** so a retried idempotency key returns its original session without a second provider checkout.
- [ ] **Step 6: Run provider tests with mocked SDK responses**; assert no real network call and no secret in API responses/logs.

### Task 3: Verified notifications, status return, and reservation lifecycle

**Files:**
- Create: `backend/app/routers/pembayaran.py`
- Modify: `backend/app/main.py`
- Modify: `backend/app/services/pembayaran_midtrans.py`
- Modify: `backend/app/services/transaksi.py`
- Modify: `backend/app/services/reservasi.py`
- Modify: `backend/app/routers/transaksi.py`
- Create: `backend/tests/test_midtrans_notifications.py`

**Interfaces:**
- Design: [2026-12-13-midtrans-notification-design.md](../specs/2026-12-13-midtrans-notification-design.md).
- Consumes: `ProviderStatus` from Task 2; extend it with verified `order_id: str | None` and `gross_amount: Decimal | None` parsed from Midtrans responses.
- Produces: public `POST /api/pembayaran/midtrans/notifikasi`; authenticated owner/admin `GET /api/pembayaran/{transaksi_id}/status` returning `{id, status, payment_status}`; `terapkan_status_midtrans(db: Session, order_id: str, status: ProviderStatus, provider_verified: bool = False) -> Pembayaran`; and on-demand reconciliation for a requested payment, an uncertain/expired idempotent retry, or pending payments whose Snap session is uncertain or payment expiry has passed before a new transaction is created.

- [x] **Step 1: Add failing tests** for `test_invalid_signature_does_not_change_payment`, `test_non_ascii_signature_is_rejected_without_server_error`, `test_malformed_notification_is_rejected`, `test_unknown_order_is_rejected`, `test_notification_order_and_amount_must_match`, `test_success_status_requires_status_code_200`, `test_success_status_requires_accepted_fraud_status_when_present`, `test_capture_without_fraud_status_is_successful`, `test_success_notification_is_verified_with_provider_status`, `test_provider_status_mismatch_keeps_hold`, `test_status_endpoint_requires_owner_or_admin`, `test_success_notification_decrements_stock_once`, `test_duplicate_success_notification_is_idempotent`, `test_late_failure_does_not_overwrite_settlement`, `test_success_notification_rechecks_if_payment_turns_terminal_before_lock`, `test_expired_or_uncertain_hold_releases_only_after_provider_confirmation`, `test_new_transaction_reconciles_expired_hold_before_stock_check`, and `test_idempotent_checkout_retry_reconciles_uncertain_payment`.
- [x] **Step 2: Run `python -m pytest -q tests/test_midtrans_notifications.py` from `backend`;** confirmed the new routes and transition were absent.
- [x] **Step 3: Extend `ProviderStatus` and expose `normalisasi_status(response: Any, is_notification: bool = False) -> ProviderStatus` in `backend/app/services/pembayaran_midtrans.py`** to preserve provider `order_id`, exact `Decimal` gross amount, payment type, and provider transaction ID; retain conservative status mapping for unknown values and reuse the normalizer for signed notifications. A notification is successful only with `status_code == "200"`, `settlement`/`capture`, and `fraud_status` absent or `"accept"`; confirm every success notification through the provider status API because transaction/fraud fields are not covered by the signature.
- [x] **Step 4: Implement `terapkan_status_midtrans(db: Session, order_id: str, status: ProviderStatus, provider_verified: bool = False) -> Pembayaran` in `backend/app/services/transaksi.py`;** lock the payment and relevant product rows and apply payment, transaction, stock, and reservation changes atomically. Ignore duplicate terminal updates; reduce stock once only for verified success; release the hold only for a provider-confirmed `gagal` or `kedaluwarsa`. If a direct signed success notification finds that the locked payment became terminal after the initial read, require a current provider lookup before applying it.
- [x] **Step 5: Implement notification validation in `backend/app/routers/pembayaran.py`;** require string `order_id`, `status_code`, `gross_amount`, and `signature_key`; verify `SHA512(order_id + status_code + gross_amount + ServerKey)` with constant-time comparison; require exact stored order and amount match. Require the documented success status fields and verify every success notification against the provider status API before changing stock. Query provider status before applying terminal failure/expiry, inconsistent success, or conflicting/late notifications. On provider error, mismatch, or pending state keep payment and hold unchanged.
- [x] **Step 6: Add `rekonsiliasi_pembayaran(db: Session, pembayaran: Pembayaran) -> Pembayaran` and `rekonsiliasi_pembayaran_kedaluwarsa(db: Session) -> None` in `backend/app/services/transaksi.py`.** Reconcile pending payments on status requests, on a matching idempotency retry for that uncertain/expired payment, and before a new transaction's stock check for all pending payments whose Snap session is uncertain (`meminta`/`perlu_verifikasi`) or payment expiry has passed. Apply only provider results whose order ID and exact amount match. A status request/provider notification returns 503 if verification cannot be completed; preflight logs the provider error, retains the hold, and proceeds to normal stock validation. Do not add a periodic worker.
- [x] **Step 7: Add `GET /api/pembayaran/{transaksi_id}/status`** for the transaction owner or an admin; return only transaction/payment state needed by checkout, and return 404 for another cashier's transaction.
- [x] **Step 8: Register the router in `backend/app/main.py`,** remove the Task 3 placeholder shortcut in `backend/app/services/reservasi.py`, then run `python -m pytest -q tests/test_midtrans_notifications.py tests/test_midtrans_provider.py` and the full `python -m pytest -q` suite from `backend`.

**Task 3 completion checkpoint (2026-12-14):** focused provider/notification tests: 43 passed; full backend suite: 101 passed, 2 dependency deprecation warnings. Success callbacks are verified against the provider status API before stock changes. Sandbox callbacks and PostgreSQL row-lock behavior remain unverified. Continue with Task 4; see the README checkpoint and `.superpowers/sdd/2026-12-13-midtrans-snap-sandbox/progress.md`.

### Task 4: Snap checkout UI and pending status

**Files:**
- Modify: `frontend/src/pages/Bayar.jsx`
- Modify: `frontend/src/pages/Selesai.jsx`
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/api.js`
- Create: `frontend/src/pages/StatusPembayaran.jsx`

**Interfaces:**
- Consumes: `POST /api/transaksi` Snap response and `GET /api/pembayaran/{transaksi_id}/status`.
- Produces: checkout redirect to the returned Snap URL and a return page that polls server status until paid, failed, or expired.

- [ ] **Step 1: Replace the simulated QRIS option with Midtrans Snap Sandbox** and keep Tunai; never show the Sandbox as a real charge.
- [ ] **Step 2: Add redirect-return status handling**; success screen is reachable only after the backend reports `berhasil`, otherwise show pending/error and recovery actions.
- [ ] **Step 3: Run `npm run build` from `frontend`;** manually verify Snap return without callback still stays pending until API status changes.

### Task 5: Full refunds and cancellation consistency

**Files:**
- Modify: `backend/app/services/transaksi.py`
- Modify: `backend/app/routers/transaksi.py`
- Modify: `backend/app/services/pembayaran_midtrans.py`
- Modify: `backend/app/schemas/__init__.py`
- Modify: `frontend/src/staff/Transaksi.jsx`
- Create: `backend/tests/test_refunds.py`

**Interfaces:**
- Consumes: provider refund adapter and persisted `Refund` state.
- Produces: admin-only `POST /api/transaksi/{id}/refund` for full amount, with `alasan` and `kondisi_barang` (`layak_jual|susut`); provider refunds use `menunggu` then provider-confirmed `berhasil`, while cash/unsupported provider types use `manual_perlu_diproses` then admin-confirmed `manual_berhasil`.

- [ ] **Step 1: Write failing tests** `test_paid_midtrans_requires_refund_state`, `test_provider_refund_only_completes_after_confirmation`, `test_ineligible_method_requires_manual_refund`, `test_manual_refund_requires_admin_confirmation`, `test_successful_refund_returns_saleable_stock_once`, and `test_returned_unsaleable_item_is_written_off_not_added_to_stock`.
- [ ] **Step 2: Run `python -m pytest -q tests/test_refunds.py` from `backend`;** confirm cancellation currently restores stock without recording a money refund.
- [ ] **Step 3: Replace unconditional paid-transaction cancellation** with a full-refund workflow; pending orders may be canceled/released, paid orders require refund state and reason.
- [ ] **Step 4: For Midtrans, request provider refund only for eligible settled card, e-wallet, QRIS, ShopeePay, or Akulaku payments with payable funds**; for unsupported types record a manual refund requiring admin confirmation. Do not equate request acceptance with funds returned.
- [ ] **Step 5: Keep a provider refund pending until a provider status/notification confirms completion;** for cash and unsupported Midtrans methods, record the manual refund reference and require admin confirmation before `manual_berhasil`.
- [ ] **Step 6: Update transaction detail UI** to show payment/refund state and prevent duplicate refund actions.
- [ ] **Step 7: Run refund/payment/backend suites** and verify stock, sales reports, and refund status agree for cash and Sandbox cases.
