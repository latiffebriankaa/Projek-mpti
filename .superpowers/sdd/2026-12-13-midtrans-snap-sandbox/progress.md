# SDD ledger — plan: docs/superpowers/plans/2026-12-13-midtrans-snap-sandbox.md

## Setup

- User approved direct implementation in `C:\project mpti` because this is not a Git repository; do not initialize Git, create commits, or use a worktree.
- Ruling: work directly in the user-approved non-Git folder without a branch/worktree — Git isolation is unavailable and initialization was explicitly ruled out; cost if wrong is no Git diff/rollback, so use focused tests and retain file snapshots for review.
- Continue after approved database migration and CV tasks. Current full backend suite passed 50 tests; frontend build passed during CV Task 4.
- Do not run Alembic against a configured or populated application database. Use isolated temporary databases for tests.
- No Midtrans keys are needed for payment-state implementation or mocked provider tests. Never request or expose credentials in chat.
- The project-owned SDD helper requires Git; use pre-task file snapshots and package exact diffs for review.

## Existing rulings and constraints

- Demo uses Midtrans Sandbox only; never expose or commit the Server Key.
- Initial Snap expiry is 15 minutes, configurable.
- Cash payments remain available and complete only after validation.
- Snap payment success is decided only by verified provider status/notification; pending holds stock.
- A payment reservation is not the abandoned-cart reservation and cannot expire solely from the five-minute cart timeout.
- Preserve historical `qris_simulasi` transaction reads.
- Refunds are full amount only in this phase and do not imply stock return.
- No live payments, partial refunds, loyalty, delivery, online ordering, or multi-tenancy.

## Pre-flight

| Tasks | Shared files/interface | Finding and ruling |
|---|---|---|
| Payment 1 / 2 | `backend/app/routers/transaksi.py`, schemas | Payment 1 creates persistent pending state; Payment 2 calls provider after creating that pending state. |
| Payment 1 / 3 | transaction state and reservation service | Payment 1 must not reduce stock for Snap or release payment holds on local timeout; Payment 3 verifies provider status before terminal release. |
| Payment 1 / Ops 2, 3 | stock and reports | Pending orders are not completed sales; preserve sales-only reporting and cash-only shift totals. |
| Payment 2 / 3 | provider adapter | Keep provider interactions outside state persistence; Payment 3 consumes normalized provider states. |
| Existing CV model versions / Payment 1 | migration head | Add revision `0004_payment_refunds` after `0003_training_jobs`; do not alter earlier migrations. |

## Progress

- README checkpoint updated with completed DB/CV work, remaining roadmap, known validation limits, and local-only Midtrans credential guidance.
- Midtrans Payment Task 1: payment/refund persistence and transaction state machine — complete after one fix round; 56 backend tests passed and frontend build passed.
- Task 1 review: 2 Important findings (concurrent pending stock holds may oversubscribe inventory; admin transaction list labels pending Snap as completed) and 1 Minor (downgrade with pending status may fail).
- Task 1: minor (deferred): `0004_payment_refunds` downgrade narrows status to VARCHAR(10), which cannot store `menunggu_pembayaran`; carry to final review.
- Task 1 fix round 1: 2 addressed, 0 open; reviewer approved. PostgreSQL row-lock behavior and downgrade with pending rows remain unverified.
- Payment Task 2: Snap Sandbox provider adapter and checkout creation — complete after one fix round; 79 backend tests passed.
- Ruling: persist Snap token and redirect URL against the pending payment using a new `0005_midtrans_snap_session` revision — an idempotent transaction retry must return the original checkout session rather than create another provider checkout; cost is one small additive migration.
- Ruling: persist `snap_session_status` and claim it before provider I/O; after ambiguous outcome keep `perlu_verifikasi` and refuse another create call until provider reconciliation — avoids duplicate payment sessions while keeping stock reserved; rare uncertain requests require Task 3 status reconciliation.
- Task 2 review: initial Medium timeout retry and Low Docker expiry-forwarding findings were addressed; scoped re-review approved with no new breakage.
- Payment Task 2 fix round 1: 2 addressed, 0 open; 40 focused and 79 full backend tests passed.
- Payment Task 3 design approved: signed notifications, status query and on-demand reconciliation (before new transaction for only uncertain/expired payments); provider failures preserve holds; no periodic worker.
- Payment Task 3 plan expanded with provider metadata validation, transition locking, endpoint/error behavior, and focused tests — ready for implementation.
- Task 3: in progress; Task 3 brief created and dependencies recorded in the session todo list.
- Ruling: status endpoint returns `{id, status, payment_status}` — matches existing checkout response naming and gives Task 4 the transaction/payment states it needs; cost if wrong is a small frontend contract adjustment.
- Ruling: do not add a persisted provider-check throttle in Task 3 — no migration is required and each pending status request verifies current provider state; cost if wrong is more Midtrans status calls if a later UI polls too frequently.
- Ruling: reconcile an uncertain/expired payment on its matching idempotent checkout retry before returning the existing transaction — otherwise a timed-out checkout could stay held despite the next retry; cost if wrong is an extra provider lookup for a retry of an uncertain order.
- Ruling: if a signed success notification reaches the locked transition after another request made the payment terminal, require a fresh provider lookup before settlement — prevents a late callback racing expiry from decrementing stock; cost if wrong is one extra status request in this rare race.
- Ruling: accept notification success only with `status_code == "200"`, `settlement`/`capture`, and absent/accepted fraud status, then verify every success against the provider status API before applying it — `transaction_status` and `fraud_status` are not part of the signature; cost is one provider status lookup per success notification.
- Task 3 final verification (2026-12-14): callback success is checked against current provider status before stock changes; callback status code/fraud inconsistency and capture-without-fraud behavior have focused coverage. `python -m pytest -q tests/test_midtrans_notifications.py tests/test_midtrans_provider.py`: 43 passed. Full `python -m pytest -q`: 101 passed, 2 dependency deprecation warnings. Task 3 is complete.
- Current handoff: Task 4 (Snap checkout redirect/return status UI) and Task 5 (full refunds) remain unchecked in the plan. Then complete the README's remaining operational features. Midtrans Sandbox, PostgreSQL row locks, Docker/Compose, GPU training, and real camera flows are not verified. No credentials were used; do not ask for or paste keys in chat.
- The project folder is intentionally not a Git repository; continue directly in the existing workspace, do not initialize Git or create a worktree/commit unless the user changes that instruction. Read the plan and README checkpoint before continuing.
