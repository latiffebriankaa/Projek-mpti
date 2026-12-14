# Task 3: Background training jobs and versioned artifacts

## Global Constraints

- Capture one product at a time for enrollment; checkout still targets mixed-tray multi-product detection.
- Each selected training frame must have a valid product class and normalized bounding box; do not infer labels from product name/count alone.
- New products remain available through manual selection until a real model candidate passes evaluation.
- Do not require retraining for products/classes the active model already knows.
- Training and evaluation run in a background worker; a failed/partial candidate never replaces the active model.
- Preserve manual correction, confidence review, and rollback paths.

## Task Files

- Modify: `backend/app/models/entities.py`
- Modify: `backend/app/routers/model.py`
- Modify: `backend/app/config.py`
- Create: `backend/migrations/versions/0003_training_jobs.py`
- Create: `backend/app/services/model_training.py`
- Create: `backend/app/training_worker.py`
- Modify: `training/train.py`
- Modify: `training/evaluate.py`
- Modify: `docker-compose.yml`
- Modify: `backend/Dockerfile`
- Create: `backend/tests/test_training_jobs.py`

## Interfaces

- Consumes: readiness and labeled samples from Task 1.
- Produces: `POST /api/model/latih` returning `{job_id, status}`, `GET /api/model/latih/{job_id}` returning persisted progress/error/metrics, and a single worker process that claims queued jobs from the database.

## Steps

1. Write failing tests `test_training_rejects_unready_dataset`, `test_split_keeps_capture_group_together`, `test_worker_records_failure_without_changing_active_version`, and `test_candidate_requires_eval_threshold_before_activation`.
2. Run `python -m pytest -q tests/test_training_jobs.py` from `backend`; confirm job APIs/worker are missing.
3. Add persisted `TrainingJob` and `ModelVersion` rows with states `queued`, `running`, `evaluating`, `succeeded`, `failed`, immutable artifact paths, metrics, and error text; allow only one worker to claim a job at a time.
4. Generate deterministic 70/20/10 train/val/test splits by capture group and YAML from labeled samples, then run existing YOLO training/evaluation in the worker; keep `runs/`/candidate artifacts separate from the active model path.
5. Add a `training-worker` Compose service sharing the database and writable persistent data/model volume; keep the API container responsive while training runs.
6. Run the job tests with an injected fake trainer; assert failure and `mAP@0.5 < 0.85` never replace the active model.

## Report Contract

Write the full implementation report to `C:\Users\ASUS\.copilot\session-state\c2cfdec4-3e06-4e67-adeb-dbb2982ff30b\sdd-helper\.superpowers\sdd\2026-12-13-kasirvision-cv-training\task-3-report.md`. Report completion status, touched files, tests run and outcomes, any self-review findings, and real limitations. Return only status, commits (none: this is not a Git repository), one-line test summary, and concerns.
