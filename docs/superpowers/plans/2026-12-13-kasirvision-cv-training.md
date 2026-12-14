# KasirVision Camera Enrollment and YOLO Training Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let an admin enroll changing products with the live camera, label useful examples, train YOLO in the backend, validate a candidate, and activate or roll it back without interrupting checkout.

**Architecture:** Store selected camera frames and normalized object boxes as training samples. A single database-backed worker builds train/val/test data, runs the existing Ultralytics train/evaluate scripts, and stores versioned artifacts; the active detector changes only after an evaluated candidate is explicitly activated.

**Tech Stack:** React 18, FastAPI, SQLAlchemy/Alembic, Ultralytics YOLO, Pillow, Docker Compose, pytest.

**Spec:** [../specs/2026-12-13-kasirvision-roadmap-design.md](../specs/2026-12-13-kasirvision-roadmap-design.md)

## Global Constraints

- Capture one product at a time for enrollment; checkout still targets mixed-tray multi-product detection.
- Each selected training frame must have a valid product class and normalized bounding box; do not infer labels from product name/count alone.
- New products remain available through manual selection until a real model candidate passes evaluation.
- Do not require retraining for products/classes the active model already knows.
- Training and evaluation run in a background worker; a failed/partial candidate never replaces the active model.
- Preserve manual correction, confidence review, and rollback paths.

## Review Focus

- Invalid image type, over-size photo, inactive product, or out-of-range box — API tests reject it and store no sample; unauthenticated users cannot fetch stored detection/training photos.
- A class has images but no valid labels or no held-out test split — readiness must block activation.
- Dataset contains adjacent video frames from one capture burst — assign every capture group deterministically to one split using the repository's 70/20/10 train/val/test target so near-duplicates cannot leak between splits, including across simultaneous uploads.
- Worker exits or produces a corrupt model — active model ID and inference remain unchanged.
- Model predicts a low-confidence or unknown class — cashier can review and manually correct without silently adding a wrong item.

---

### Task 1: Labeled sample storage and readiness API

**Files:**
- Modify: `backend/app/models/entities.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/app/schemas/__init__.py`
- Modify: `backend/app/routers/model.py`
- Modify: `backend/app/routers/deteksi.py`
- Modify: `backend/app/main.py`
- Create: `backend/migrations/versions/0002_training_samples.py`
- Modify: `frontend/src/staff/Deteksi.jsx`
- Create: `backend/app/services/training_data.py`
- Create: `backend/tests/test_training_data.py`

**Interfaces:**
- Consumes: `Produk`, `config.FOTO_LATIH_DIR`, and migration runner from the migration-foundation plan.
- Produces: `POST /api/model/sampel` accepting multipart `foto`, `produk_id`, and normalized `kotak: [x1, y1, x2, y2]`; `GET /api/model/dataset` returning per-class labeled counts, split counts, and readiness warnings; authenticated sample/detection-photo endpoints enforcing admin or owning-cashier access.

- [ ] **Step 1: Write failing tests** `test_sample_requires_admin`, `test_sample_rejects_invalid_image_and_box`, `test_sample_rejects_oversize_or_inactive_product`, `test_capture_group_split_is_stable_across_products`, `test_dataset_readiness_counts_labels_by_class`, and `test_detection_photo_requires_owner_or_admin`; assert normalized coordinates are within `[0,1]` and `x1 < x2`, `y1 < y2`.
- [ ] **Step 2: Run `python -m pytest -q tests/test_training_data.py` from `backend`;** confirm the route and service are missing.
- [ ] **Step 3: Add a `SampelLatih` entity, validation schemas, and migration `0002_training_samples`** with product FK, stored image path, capture group, normalized box, split, and label status; assign splits deterministically from the capture-group ID with 70/20/10 buckets so concurrent uploads cannot assign one group to multiple splits; write images under `FOTO_LATIH_DIR`.
- [ ] **Step 4: Implement dataset endpoints** with admin authorization and explicit upload/box validation; do not treat `RiwayatDeteksi.hasil_akhir` counts as YOLO boxes.
- [ ] **Step 5: Replace public `/uploads` photo access** with authenticated detection-photo (admin or owning cashier) and training-sample (admin) endpoints; update the detection UI to fetch protected photos.
- [ ] **Step 6: Run `python -m pytest -q tests/test_training_data.py`;** confirm rejected samples leave no row/file, valid samples appear in readiness counts, and unauthorized photo requests fail.

### Task 2: Camera enrollment and selected-frame annotation

**Files:**
- Create: `frontend/src/staff/Pelatihan.jsx`
- Create: `frontend/src/components/LabelKotak.jsx`
- Modify: `frontend/src/App.jsx`
- Modify: `frontend/src/staff/Layout.jsx`
- Modify: `frontend/src/styles.css`

**Interfaces:**
- Consumes: `POST /api/model/sampel` and `GET /api/model/dataset` from Task 1.
- Produces: an admin workflow to choose a product, capture varied frames, draw/confirm a box on selected frames, and see dataset readiness; it must never label every live video frame automatically. Reuse one `capture_group` for all selected frames in a capture session and generate a new group when the product/session changes.

- [ ] **Step 1: Implement the capture/annotation screen** with camera permission errors, manual photo upload fallback, selected-frame preview, box draw/adjust, and save errors shown to the admin.
- [ ] **Step 2: Add the admin-only route/navigation link** and connect uploads to the Task 1 API using existing `api.unggah`; send a stable `capture_group` for all frames in the same capture session.
- [ ] **Step 3: Run `npm run build` from `frontend`;** confirm the new route/component compiles.
- [ ] **Step 4: Manually verify** one successful sample, camera denied, upload fallback, box adjustment, and API error; confirm unsaved frames are not counted as training data.

### Task 3: Background training jobs and versioned artifacts

**Files:**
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

**Interfaces:**
- Consumes: readiness and labeled samples from Task 1.
- Produces: `POST /api/model/latih` returning `{job_id, status}`, `GET /api/model/latih/{job_id}` returning persisted progress/error/metrics, and a single worker process that claims queued jobs from the database.

- [ ] **Step 1: Write failing tests** `test_training_rejects_unready_dataset`, `test_split_keeps_capture_group_together`, `test_worker_records_failure_without_changing_active_version`, and `test_candidate_requires_eval_threshold_before_activation`.
- [ ] **Step 2: Run `python -m pytest -q tests/test_training_jobs.py` from `backend`;** confirm job APIs/worker are missing.
- [ ] **Step 3: Add persisted `TrainingJob` and `ModelVersion` rows** with states `queued`, `running`, `evaluating`, `succeeded`, `failed`, immutable artifact paths, metrics, and error text; allow only one worker to claim a job at a time.
- [ ] **Step 4: Generate deterministic 70/20/10 train/val/test splits by capture group and YAML from labeled samples**, then run existing YOLO training/evaluation in the worker; keep `runs/`/candidate artifacts separate from the active model path.
- [ ] **Step 5: Add a `training-worker` Compose service** sharing the database and writable persistent data/model volume; keep the API container responsive while training runs.
- [ ] **Step 6: Run the job tests** with an injected fake trainer; assert failure and `mAP@0.5 < 0.85` never replace the active model.

### Task 4: Safe model activation and inference feedback

**Files:**
- Modify: `backend/app/detector/yolo_detector.py`
- Modify: `backend/app/services/deteksi.py`
- Modify: `backend/app/routers/model.py`
- Modify: `backend/app/main.py`
- Modify: `frontend/src/staff/Deteksi.jsx`
- Modify: `frontend/src/pages/Scan.jsx`
- Create: `backend/tests/test_model_activation.py`

**Interfaces:**
- Consumes: candidate model versions and metrics from Task 3.
- Produces: `POST /api/model/versi/{version_id}/aktifkan`, `GET /api/model/status` including active/candidate version and latest metrics, plus inference output that preserves low-confidence/unknown detections for manual review.

- [ ] **Step 1: Write failing tests** `test_activation_rejects_failed_candidate`, `test_activation_reloads_model_without_process_restart`, `test_active_model_persists_across_restart`, and `test_low_confidence_detections_are_not_added_to_cart`.
- [ ] **Step 2: Run `python -m pytest -q tests/test_model_activation.py` from `backend`;** confirm the activation/status contract is absent.
- [ ] **Step 3: Implement atomic active-version switching** with a lock around detector reload, load the persisted active version at API startup, and keep the previous version available for rollback.
- [ ] **Step 4: Update scan/review UI** to expose uncertain or unrecognized candidates without adding them to the cart; manual correction remains available.
- [ ] **Step 5: Run focused backend tests and `npm run build`;** manually test activation, rollback, and a mixed-tray image using real store data.

## Data and Hardware Gate

- Before claiming a product is recognized, collect real camera samples with labels and a held-out test set containing mixed trays.
- The repository guide's 150 photos/class is a starting target, not a guarantee. Report current labeled counts and validation metrics.
- The Docker image currently installs CPU-only Torch when `INSTALL_YOLO=1`. Measure training time and memory on the intended host before promising quick daily enrollment; if unacceptable, choose a GPU-capable worker host before release.
