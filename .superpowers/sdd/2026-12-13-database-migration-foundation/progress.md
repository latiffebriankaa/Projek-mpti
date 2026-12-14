# SDD ledger — plan: docs/superpowers/plans/2026-12-13-database-migration-foundation.md

## Setup

- Parent demo roadmap consented to direct edits in `C:\project mpti`; the project has no Git repository.
- Baseline before any application code change: backend `14 passed`; frontend build succeeded.
- No Git BASE, commits, or Git-generated diff are available. Task files are snapshotted before each implementation and reviewed through a generated unified diff.
- Parent-plan preflight and cross-plan dependency scan are recorded in `.superpowers/sdd/2026-12-13-kasirvision-demo-roadmap/progress.md`.

## Rulings

- Ruling: run migrations only against temporary test databases during this task — production/configured DB mutation is outside the task and may destroy data.
- Ruling: preserve current `create_all()` startup until the following deployment task supplies the migration CLI — avoids a broken intermediate state.

## Progress

- Task 1: complete; 6 migration tests and 20 backend tests passed; first review findings addressed and scoped re-review approved. No commits (non-Git workspace).
- Task 2: complete; 10 migration tests and 24 backend tests passed; task review approved. Docker/PostgreSQL validation unavailable and deferred.

## Task 1 review rulings

- Ruling: propagate every Alembic execution failure — the migration failure must exit non-zero; swallowing `RuntimeError` violates explicit migration error handling and risks a false-success deployment.
- Ruling: reject baseline upgrade whenever any table already exists — the approved constraint forbids baseline creation on any non-empty database, not just one containing known application tables.
- Ruling: schema verification must compare column types/nullability/defaults/primary keys/indexes/foreign keys relevant to the baseline — a same-name but incompatible schema is not safe to stamp.
- Ruling: assert actual foreign-key definitions in the fresh-database migration test — the plan's Review Focus explicitly requires all current foreign keys.
- Task 1: review verdict Needs fixes (1 Critical, 2 Important, 1 Minor); no dependent task may start until reviewed clean.
- Task 1: fix round 1 complete; all four findings addressed, no new breakage, scoped re-review approved.
- Task 1: minor (deferred): PostgreSQL migration behavior was not tested against a live server; require deployment-environment validation before production rollout.
- Task 2: minor (deferred): Docker image build and PostgreSQL live deployment were not tested because Docker/server are unavailable; verify before deployment.
