# Task 2: Snap Sandbox provider adapter and checkout creation

## Binding constraints

- Midtrans Sandbox only for this demo; reject live mode at configuration/startup.
- Never expose, log, or commit the Server Key. Do not request credentials in chat.
- The Server Key remains backend-only. Sandbox keys are optional until a Snap checkout is requested; cash operation and mocked tests work without keys.
- Snap payment success is decided only by verified provider status/notification from Task 3; this task creates a pending checkout only.
- An idempotent retry must reuse the persisted pending payment's Snap session and must not create another provider checkout.
- Existing `midtrans_snap` pending transactions and stock holds are from Task 1. Do not reduce stock or release holds here.
- Initial payment expiry is 15 minutes by default and configurable (from Task 1).

## Files

- Modify: `backend/requirements.txt`
- Modify: `backend/app/config.py`
- Create: `backend/app/services/pembayaran_midtrans.py`
- Modify: `backend/app/routers/transaksi.py`
- Modify: `backend/app/schemas/__init__.py`
- Modify: `docker-compose.yml` (forward Sandbox settings to backend only)
- Modify: `.env.example` (empty key placeholders and Sandbox flag)
- Modify: `README.md` (local secret setup and sandbox-only instructions)
- Modify: `backend/app/models/entities.py`
- Create: `backend/migrations/versions/0005_midtrans_snap_session.py`
- Create: `backend/tests/test_midtrans_provider.py`

## Interfaces

- `buat_snap(order_id: str, gross_amount: int, item_details: list[dict]) -> SnapSession`, where `SnapSession` contains `token: str` and `redirect_url: str`.
- `ambil_status(order_id: str) -> ProviderStatus`, returning normalized payment state and payment type for Task 3.
- `minta_refund(order_id: str, amount: int, reason: str, refund_key: str) -> ProviderRefund`, returning provider refund identifier and current state for Task 5.
- Snap response from `POST /api/transaksi` contains `payment_status` and `redirect_url` in addition to the persisted transaction.
- Persist Snap token and redirect URL on the `Pembayaran` record via additive Alembic revision `0005_midtrans_snap_session`, so retries reuse the original session.
- Persist a session-creation state (`meminta`, `tersedia`, `perlu_verifikasi`) before provider I/O. If the outcome is uncertain, retries must not submit another provider create request; Task 3 reconciles the order ID and keeps the hold until verified.
- Configure SDK with Sandbox (`IS_PRODUCTION=0`) only; `KV_MIDTRANS_IS_PRODUCTION=1` must be rejected. Environment values are `KV_MIDTRANS_SERVER_KEY`, `KV_MIDTRANS_CLIENT_KEY`, and `KV_MIDTRANS_IS_PRODUCTION`.
- Missing Server Key must raise an explicit safe application error when Snap is requested; it must not prevent cash transactions or leak provider secrets.
- Network/provider errors must be surfaced as failures (not success-shaped fallbacks); keep the pending payment/reservation safe for Task 3 reconciliation if provider acceptance is uncertain.
- Normalize provider statuses conservatively: `settlement` and accepted `capture` => `berhasil`; `pending` and unaccepted/challenge capture => `menunggu`; `deny`/`cancel` => `gagal`; `expire` => `kedaluwarsa`. Unknown/malformed statuses must not become success.

## Required tests (TDD)

1. Add failing adapter tests for Sandbox URL/mode selection, live-mode rejection, integer gross amount/order ID, network/provider error propagation, and missing Server Key.
2. Verify transaction checkout returns token/redirect URL while remaining pending and idempotent retries reuse the persisted Snap session without a second provider call.
3. Verify status/refund responses map conservatively and never serialize the Server Key.
4. Run `python -m pytest -q tests/test_midtrans_provider.py tests/test_payment_state.py tests/test_migrations.py` and the full backend suite. Use mocked SDK calls only; no real network/payment and no application DB migration.

## Report

Write full report to `C:\Users\ASUS\.copilot\session-state\c2cfdec4-3e06-4e67-adeb-dbb2982ff30b\sdd-helper\.superpowers\sdd\2026-12-13-midtrans-snap-sandbox\task-2-report.md`. Include TDD evidence, exact commands/output, changed files, self-review, and limitations. No Git operations/commits. Return only status, commits (none), one-line test result, concerns, and report path.
