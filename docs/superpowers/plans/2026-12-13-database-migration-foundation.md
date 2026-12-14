# Database Migration Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add safe, repeatable database schema migrations for existing KasirVision installations before CV, payment, and store-operation features add schema.

**Architecture:** Use Alembic with SQLAlchemy `Base.metadata` and an initial baseline matching the current schema. New databases run `upgrade head`; existing databases are backed up, schema-checked, and stamped at the baseline before later upgrades.

**Tech Stack:** Python 3.12, Alembic, SQLAlchemy 2, SQLite, PostgreSQL, pytest.

**Spec:** [../specs/2026-12-13-kasirvision-roadmap-design.md](../specs/2026-12-13-kasirvision-roadmap-design.md)

## Global Constraints

- Preserve existing database rows and the one-installation-per-store layout.
- Use SQLite for development/tests and PostgreSQL for Docker production.
- Do not run a baseline create migration against an existing non-empty database; back it up and stamp only after schema verification.
- Later plans consume the `alembic upgrade head` deployment entry point.

## Review Focus

- Existing SQLite/PostgreSQL databases without `alembic_version` — test stamp does not recreate/drop existing tables or rows.
- Fresh database — test baseline upgrade creates every current table and foreign key.
- Repeated deploy — test `upgrade head` twice is idempotent.
- Migration failure — test startup does not serve the app as if migration succeeded.
- SQLite and PostgreSQL URL normalization — test migration configuration uses the same configured database as SQLAlchemy.

---

### Task 1: Alembic baseline and migration command

**Files:**
- Create: `backend/alembic.ini`
- Create: `backend/migrations/env.py`
- Create: `backend/migrations/script.py.mako`
- Create: `backend/migrations/versions/0001_baseline.py`
- Create: `backend/tests/test_migrations.py`
- Modify: `backend/requirements.txt`
- Modify: `backend/app/main.py`
- Modify: `backend/tests/conftest.py`

**Interfaces:**
- Consumes: `backend.app.database.Base`, `backend.app.config.DATABASE_URL`.
- Produces: `alembic upgrade head` for fresh databases and `alembic stamp 0001_baseline` for verified existing databases.

- [ ] **Step 1: Write failing migration tests** for `test_upgrade_empty_database_creates_current_tables_and_foreign_keys`, `test_upgrade_rejects_non_empty_unversioned_database`, `test_stamp_existing_database_preserves_rows`, `test_stamp_rejects_schema_mismatch`, and `test_upgrade_head_is_repeatable`.
- [ ] **Step 2: Run `python -m pytest -q tests/test_migrations.py` from `backend`;** confirm the tests fail because Alembic configuration/migrations do not exist.
- [ ] **Step 3: Add Alembic configuration and baseline migration** using `Base.metadata`, and make the migration URL come from the same `DATABASE_URL` normalization used by the app.
- [ ] **Step 4: Update the test fixture to run Alembic against its temporary database** before opening `TestClient`; leave the production startup switch to Task 2, which adds the migration CLI.
- [ ] **Step 5: Run `python -m pytest -q tests/test_migrations.py` from `backend`;** confirm fresh, stamped-existing, and repeated-upgrade cases pass.

### Task 2: Deployment and local migration workflow

**Files:**
- Create: `backend/app/migrate.py`
- Modify: `backend/Dockerfile`
- Modify: `backend/app/main.py`
- Modify: `README.md`
- Test: `backend/tests/test_migrations.py`

**Interfaces:**
- Consumes: Alembic configuration from Task 1.
- Produces: `python -m app.migrate upgrade` as the single migration entry point used before Uvicorn starts.

- [ ] **Step 1: Add failing command tests** for successful `upgrade` and propagation of a migration error; the application must not start after a failed migration.
- [ ] **Step 2: Run the migration command tests** and confirm they fail before the command exists.
- [ ] **Step 3: Implement the migration CLI and Docker startup command** so the image runs migrations before `uvicorn`, remove implicit `Base.metadata.create_all(engine)` from app startup, and document backup/schema-check/`stamp` instructions for existing installs.
- [ ] **Step 4: Run `python -m pytest -q tests/test_migrations.py` and build the Docker image**; verify migration errors produce a non-zero startup exit.
