# SDD ledger — plan: docs/superpowers/plans/2026-12-13-kasirvision-demo-roadmap.md

## Setup

- User approved direct implementation in `C:\project mpti` because it is not a Git repository; do not initialize Git, create commits, or attempt a worktree.
- Baseline: backend `14 passed`; frontend `npm run build` succeeded.
- The official SDD workspace/task-brief/review-package scripts require a Git working tree. Adaptation: keep this ledger and task artifacts here; snapshot exact task files before each implementation and produce a file-based review package for the fresh reviewer.
- Base commit: unavailable (no `.git` directory).

## Rulings

- Ruling: work directly in the current project folder — user explicitly selected this after being told it is not a Git repository — changes lack Git rollback and commit history.
- Ruling: do not run database migrations against a configured or populated application database during implementation — tests must use isolated temporary databases — avoids irreversible data changes.
- Ruling: use a 15-minute initial Snap payment expiry, configurable through application settings and sent to the provider when supported — limits stock reservation time in the demo — a different store payment cadence may require adjusting this setting.
- Ruling: store training/detection photos only in the existing per-installation private storage location with authenticated retrieval; do not automatically delete samples during the demo — preserves model reproducibility — retention/deletion policy remains a production-readiness decision.
- Ruling: no additional workflow scope (loyalty, delivery, online ordering, partial refunds, multi-tenancy, live payments) — explicitly excluded by the approved spec.

## Pre-flight conflict scan

| Tasks | Shared file/interface | Finding and ruling |
|---|---|---|
| DB1 / DB2 | `backend/app/main.py`; migration entry point | DB1 establishes Alembic and test fixtures; DB2 removes `create_all` and wires migration startup. Plan was corrected so the CLI is added before startup switches. |
| DB2 / CV1 | migration runner | CV1 consumes the migration runner; execute DB2 before CV1. |
| DB2 / CV3 | migration runner | CV3 adds persisted jobs/model versions; execute after DB2. |
| DB2 / Pay1 | migration runner | Payment entities require migrations; execute after DB2. |
| DB2 / Ops1 | migration runner | Store settings/menu entities require migrations; execute after DB2. |
| DB2 / Ops3 | migration runner | Shift entities require migrations; execute after DB2. |
| CV1 / CV2 | `/api/model/sampel`, dataset API, `frontend/src/api.js` | Enrollment UI consumes Task 1 APIs; Task 2 follows CV1. |
| CV1 / CV3 | models, `backend/app/routers/model.py` | CV1 owns labeled samples/readiness; CV3 adds job/version persistence. Keep schema responsibilities distinct and execute sequentially. |
| CV1 / CV4 | detector photo/review flow | CV1 secures photo access; CV4 preserves manual correction and review. CV4 must use protected photo routes. |
| CV3 / CV4 | model versions and activation API | CV3 produces candidates; CV4 activates/reloads them. Execute CV3 first. |
| CV1 / Ops1 | entities/schemas | CV and menu add separate entities; use distinct Alembic revisions and preserve product/model class semantics. |
| CV2 / Ops1 | `frontend/src/App.jsx`, `frontend/src/staff/Layout.jsx` | Both add staff navigation; preserve both routes/links. Execute sequentially. |
| CV3 / Ops1 | `backend/app/models/entities.py` | Keep training-version and menu/profile tables independent. |
| CV4 / Pay3 | `backend/app/main.py` | Both register routes/startup behavior; preserve both model initialization and payment router registration. |
| Pay1 / Pay2 | `backend/app/routers/transaksi.py`, schemas | Pay1 persists pending payment state; Pay2 creates Snap using it. |
| Pay1 / Pay3 | transaction service/router | Pay1 defines state transitions/reservations; Pay3 applies verified notifications. |
| Pay2 / Pay3 | transaction router/provider adapter | Pay2 exposes provider status; Pay3 consumes it for notification reconciliation. |
| Pay3 / Pay4 | payment-status API | UI consumes server-authoritative status; protect it for transaction owner/admin. |
| Pay2 / Pay5 | provider refund adapter | Pay5 consumes refund request interface from Pay2. |
| Pay3 / Pay5 | payment state/refund callbacks | Pay3 owns verified provider events; Pay5 must not mark provider refund successful on request acceptance alone. |
| Pay1 / Ops2 | `backend/app/services/laporan.py` | Exclude pending/failed/refunded amounts from sales while keeping waste separate. |
| Pay1 / Ops3 | transaction service/router | Shift cash totals consume the payment state model; count only completed cash sales. |
| Pay5 / Ops3 | confirmed cash refunds | Shift reconciliation counts confirmed cash refunds once; do not count pending Midtrans refunds as cash. |
| Pay4 / Ops4 | `frontend/src/pages/Selesai.jsx` | Checkout status UI and printable receipt share the success page; receipt must use persisted status/data. |
| Pay5 / Ops4 | refund state and transaction detail | Receipt/detail must reflect refund states without treating refund as order cancellation. |
| Ops1 / Ops3 | entities/main/router registration | Distinct tables/routes; preserve both settings/menu and shift registrations. |
| Ops1 / Ops4 | shop profile and receipt | Receipt consumes persisted profile; implement profile API before receipt UI. |

| Task | Internal consistency check |
|---|---|
| DB1 | Migration tests cover fresh schema, existing rows, schema mismatch, and repeat upgrade; migration configuration and fixture are in listed files. |
| DB2 | CLI/Docker startup test covers success and failure; `main.py` startup change follows CLI addition. |
| CV1 | Upload/readiness/photo authorization tests align with entity, routes, service, UI, and protected-photo changes. |
| CV2 | Camera-denied/upload-fallback/annotation behavior has manual verification; API upload uses CV1 contract. |
| CV3 | Worker tests cover readiness, group split, failure, and threshold; candidate files are separated from active model. |
| CV4 | Activation tests cover failed candidate, reload, restart persistence, and cart safety; uses CV3 versions. |
| Pay1 | Payment persistence tests cover pending stock, cash, and expiry reconciliation; historical simulated payments remain readable. |
| Pay2 | Adapter tests cover Sandbox/live rejection, amount/order, error propagation, and missing key; interface types are in task contract. |
| Pay3 | Notification tests cover authenticity, ownership, idempotency, and late transitions; endpoint outputs match Pay4. |
| Pay4 | UI handles return/pending/server status and keeps cash; build/manual check included. |
| Pay5 | Refund tests cover provider/manual confirmation and stock condition; provider request and notification contracts come from Pay2/Pay3. |
| Ops1 | Menu/profile tests cover dates, idempotency, model class independence, and authorization. |
| Ops2 | Write-off tests cover valid movement, validation, stock bound, and sales exclusion. |
| Ops3 | Shift tests cover payment method, closure, refund idempotency/amount, and one open shift; expected-cash formula is explicit. |
| Ops4 | Receipt tests cover price snapshot and pending status; receipt obtains transaction detail and profile from server. |

## Progress

- Baseline verification complete.
- Database migration tasks 1–2 complete and approved after review.
- CV Task 1 complete and re-reviewed.
- CV Task 2 complete after review; real camera and live API remain unverified.
- CV Task 3 fix round 1: 4 findings addressed, 1 open (training-time dataset query filtered invalid rows rather than rejecting them); 27 focused tests pass.
- Task 3: minor (deferred): `test_split_keeps_capture_group_together` hashes the same group twice instead of proving cross-product group consistency; carry to final review.
- Task 3: fix round 2/5 (0 addressed, 1 open — dataset builder accepted invalid class-name format; no new critical/important breakage; no commits).
- Task 3: fix round 3/5 (1 addressed, 0 open — strict model class-name validation; no new critical/important breakage; no commits).
- Task 3: complete (no Git commits; review clean after 3 fix rounds). 37 full backend tests passed before review fixes; final focused tests: 19 passed. Docker Compose and live YOLO/GPU training remain unverified; two pytest warnings remain unclassified.
- CV Task 4 implementation in progress: safe model activation, status, and inference feedback.
- Ruling: Task 4's full-suite failures are test isolation, not production behavior: session-scoped test DB samples persist while `test_training_jobs.py` replaces `FOTO_LATIH_DIR` with per-test temporary paths, causing the strict dataset validator to report unrelated sample files missing. Keep strict validation and isolate those tests by clearing their `SampelLatih` fixture rows before using the temporary photo directory.
- CV Task 4 test-isolation fix complete: full backend suite 48 passed; focused activation tests 4 passed; frontend build passed. Review found automatic candidate activation and null-artifact status errors.
- Task 4: minor (deferred): `restore_active_version()` may leave a stale deployed model file in place when the persisted artifact is missing; final review must triage.
- Task 4: fix round 1/5 (2 addressed, 0 open — deferred candidates and null artifact status; no new critical/important breakage; no commits).
- Task 4: complete (no Git commits; review clean after 1 fix round). Full backend suite 50 passed; original Task 4 frontend build passed. Minor startup stale-artifact handling deferred to final review; live YOLO/GPU and real mixed-tray validation unavailable.
- CV and training tasks complete. Next roadmap work is Midtrans Snap Sandbox, refunds, and store operations.
