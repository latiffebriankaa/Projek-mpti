# Task 4: Safe model activation and inference feedback

## Global Constraints

- Capture one product at a time for enrollment; checkout still targets mixed-tray multi-product detection.
- Each selected training frame must have a valid product class and normalized bounding box; do not infer labels from product name/count alone.
- New products remain available through manual selection until a real model candidate passes evaluation.
- Do not require retraining for products/classes the active model already knows.
- Training and evaluation run in a background worker; a failed/partial candidate never replaces the active model.
- Preserve manual correction, confidence review, and rollback paths.

## Task Files

- Modify: `backend/app/detector/yolo_detector.py`
- Modify: `backend/app/services/deteksi.py`
- Modify: `backend/app/routers/model.py`
- Modify: `backend/app/main.py`
- Modify: `frontend/src/staff/Deteksi.jsx`
- Modify: `frontend/src/pages/Scan.jsx`
- Create: `backend/tests/test_model_activation.py`

## Interfaces

- Consumes: candidate model versions and metrics from Task 3.
- Produces: `POST /api/model/versi/{version_id}/aktifkan`, `GET /api/model/status` including active/candidate version and latest metrics, plus inference output that preserves low-confidence/unknown detections for manual review.

## Steps

1. Write failing tests `test_activation_rejects_failed_candidate`, `test_activation_reloads_model_without_process_restart`, `test_active_model_persists_across_restart`, and `test_low_confidence_detections_are_not_added_to_cart`.
2. Run `python -m pytest -q tests/test_model_activation.py` from `backend`; confirm the activation/status contract is absent.
3. Implement atomic active-version switching with a lock around detector reload, load the persisted active version at API startup, and keep the previous version available for rollback.
4. Update scan/review UI to expose uncertain or unrecognized candidates without adding them to the cart; manual correction remains available.
5. Run focused backend tests and `npm run build`; manually test activation, rollback, and a mixed-tray image using real store data.

## Report Contract

Write the full implementation report to `C:\Users\ASUS\.copilot\session-state\c2cfdec4-3e06-4e67-adeb-dbb2982ff30b\sdd-helper\.superpowers\sdd\2026-12-13-kasirvision-cv-training\task-4-report.md`. Report completion status, touched files, tests run and outcomes, any self-review findings, and real limitations. Return only status, commits (none: this is not a Git repository), one-line test summary, concerns, and report path.
