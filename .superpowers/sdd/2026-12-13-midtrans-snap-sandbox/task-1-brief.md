# Task 1: Payment/refund persistence and transaction state machine

## Binding constraints

- Midtrans Demo uses Sandbox only; never expose or commit the Server Key.
- Cash payments remain available and complete immediately after validation.
- `Snap` payment success is decided only by verified provider status/notification.
- Hold stock while a valid Snap payment is pending; release only on verified terminal provider status or after expiry has been checked with the provider.
- Duplicate webhooks/refund requests must not duplicate stock changes, sale records, or refunds.
- Refunds are full amount only; refund state is separate from transaction cancellation and inventory return.
- Preserve historical `qris_simulasi` transaction reads.
- Initial Snap payment expiry is 15 minutes and is configurable.

## Files

- Modify: `backend/app/models/entities.py`
- Create: `backend/migrations/versions/0004_payment_refunds.py`
- Modify: `backend/app/schemas/__init__.py`
- Modify: `backend/app/services/transaksi.py`
- Modify: `backend/app/routers/transaksi.py`
- Modify: `backend/app/services/laporan.py`
- Modify: `backend/app/services/reservasi.py` (needed for a payment hold independent from abandoned-cart timeout)
- Create: `backend/tests/test_payment_state.py`

## Interfaces

- `Transaksi.status`: `menunggu_pembayaran|selesai|batal`.
- `Pembayaran.status`: `menunggu|berhasil|gagal|kedaluwarsa`.
- `Refund.status`: `menunggu|berhasil|manual_perlu_diproses|manual_berhasil|gagal`.
- `POST /api/transaksi` accepts `metode_bayar` `tunai|midtrans_snap`. Preserve historical `qris_simulasi` reads and avoid breaking the existing frontend's legacy simulated method before the planned checkout UI replaces it.
- Snap creates a pending transaction and payment record; it does not decrement product stock. Cash still decrements stock and completes as today.
- Persist a unique provider order ID, integer amount, 15-minute configurable expiry, provider payment type/refund identifier fields, and relevant timestamps.
- Payment-owned reservation rows must link to the transaction/payment and must not be deleted or ignored by the normal `TAHAN_MENIT` abandoned-cart cleanup. Until Task 3 exists, expired payments remain held; do not release without provider verification.
- Pending/noncompleted transactions remain excluded from completed sales; historical completed `qris_simulasi` remains readable.

## Required tests (TDD)

1. `test_snap_order_does_not_reduce_stock_while_pending`
2. `test_cash_order_still_completes_and_reduces_stock`
3. `test_expired_reservation_checks_provider_before_release`

Add focused coverage for idempotent retry of a Snap request, serialized payment state, and migration upgrade/round-trip if needed by implementation. Use the existing isolated Alembic test database/fixtures. Never run migrations against application data.

## Report

Write full report to `C:\Users\ASUS\.copilot\session-state\c2cfdec4-3e06-4e67-adeb-dbb2982ff30b\sdd-helper\.superpowers\sdd\2026-12-13-midtrans-snap-sandbox\task-1-report.md`. Include TDD red/green commands, tests and outputs, changed files, self-review, and limitations. No Git operations/commits. Return only status, commits (none), one-line test result, concerns, and report path.
