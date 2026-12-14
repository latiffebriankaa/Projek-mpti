# SDD ledger — plan: docs/superpowers/plans/2026-12-13-kasirvision-cv-training.md

## Setup

- User approved direct edits in `C:\project mpti`; there is no Git repository. Do not initialize Git, create commits, or create a worktree.
- Database migration plan Tasks 1–2 are complete and reviewed; 24 backend tests passed after that plan.
- Docker build and PostgreSQL live validation are unavailable and are tracked in the parent ledger.
- Task briefs and snapshots use the plan-scoped helper workspace; review packages are snapshot diffs because no Git history exists.

## Pre-flight conflict scan

| Tasks | Shared file/interface | Finding and ruling |
|---|---|---|
| CV1 / CV2 | `/api/model/sampel`, dataset API, `frontend/src/api.js` | CV2 consumes CV1 endpoints; implement sequentially. |
| CV1 / CV3 | entities and `backend/app/routers/model.py` | CV1 owns labeled samples/readiness; CV3 adds jobs/versions; keep state separate and run after CV1. |
| CV1 / CV4 | detection-photo access and `Deteksi.jsx` | CV4 must preserve protected photo access and manual review. |
| CV2 / CV4 | `frontend/src/staff/Deteksi.jsx` | Enrollment annotation and inference review touch same staff UI; preserve both flows. |
| CV3 / CV4 | entities, model routes, version contract | CV3 produces persisted candidate versions; CV4 consumes and activates them. |

| Task | Internal consistency check |
|---|---|
| CV1 | Upload authorization, validation, readiness, and protected-photo tests align with entity/service/API/UI files. |
| CV2 | Camera-denial, fallback upload, box editing, and API error cases are manually verified against CV1 contract. |
| CV3 | Worker readiness, capture-group split, failure, and evaluation threshold tests align with persisted jobs and candidate artifacts. |
| CV4 | Failed-candidate, reload/restart persistence, and cart safety tests align with version activation and inference review. |

## Rulings

- Ruling: retain the active detector until a candidate passes evaluation and activation; a worker failure or partial artifact cannot change the active version — required by the approved spec and prevents cashier interruption.
- Ruling: capture photos remain private and fetched only through authenticated API routes — direct public `/uploads` access is not acceptable for training/detection images.
- Ruling: map capture-group IDs deterministically into 70/20/10 split buckets — this guarantees concurrent uploads and samples across product classes share one split without introducing a locking table; class-level split proportions become approximate and readiness still blocks when a held-out test sample is absent.
- Ruling: every database-entity task declares a numbered Alembic revision in its file list — later tasks depend on the migration chain, and the original CV Task 1 file list omitted its implemented revision, preventing review from seeing it.
- Ruling: camera enrollment creates one stable group ID per product capture session and reuses it for every selected frame — required for deterministic split assignment to keep nearby frames together.
- Ruling: omit `frontend/src/api.js` from CV Task 1 and Task 2 file lists — the existing `api.unduh`/`api.unggah` helpers already satisfy both tasks, so no change is required.

## Progress

- Task 1: complete; 33 backend tests passed; the Important split-race finding was fixed and re-reviewed; no new breakage.
- Task 1: minor (deferred): pre-existing sample rows from a pre-release build using the former balancing algorithm would need a split backfill; no configured DB was migrated and no sample table existed before this change.
- Task 2: in progress.
- Task 3: pending.
- Task 4: pending.
