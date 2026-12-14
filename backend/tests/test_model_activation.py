import io
import sys
import types

from PIL import Image
from sqlalchemy import delete

from app import config
from app.database import SessionLocal
from app.models import ModelVersion, Produk, TrainingJob
from app.routers import model as model_router
from app.services import deteksi, model_training


def _image():
    buffer = io.BytesIO()
    Image.new("RGB", (32, 24), "white").save(buffer, "JPEG")
    return buffer.getvalue()


def _version(db, *, name, path, active, metrics=None, job=None):
    version = ModelVersion(
        versi=name,
        artifact_path=str(path),
        aktif=active,
        metrics=metrics,
        training_job_id=job.id if job else None,
        known_classes=[],
    )
    db.add(version)
    db.commit()
    return version


def _cleanup(db, names, jobs=()):
    db.execute(delete(ModelVersion).where(ModelVersion.versi.in_(names)))
    if jobs:
        db.execute(delete(TrainingJob).where(TrainingJob.id.in_(jobs)))
    db.commit()


def test_activation_rejects_failed_candidate(client, admin, monkeypatch, tmp_path):
    model_path = tmp_path / "best.pt"
    model_path.write_bytes(b"current")
    monkeypatch.setattr(config, "MODEL_PATH", model_path)
    monkeypatch.setattr(model_training, "reload_active_model", lambda: None)
    db = SessionLocal()
    job_ids = []
    try:
        active = _version(db, name="failed-active", path=model_path, active=True, metrics={"map50": 0.9})
        failed_job = TrainingJob(status="failed", progress=100, metrics={"map50": 0.95})
        db.add(failed_job)
        db.commit()
        job_ids.append(failed_job.id)
        candidate_path = tmp_path / "failed.pt"
        candidate_path.write_bytes(b"failed")
        candidate = _version(
            db, name="failed-candidate", path=candidate_path, active=False,
            metrics={"map50": 0.95}, job=failed_job,
        )

        response = client.post(f"/api/model/versi/{candidate.id}/aktifkan", headers=admin)

        assert response.status_code == 409
        assert model_path.read_bytes() == b"current"
        db.refresh(active)
        db.refresh(candidate)
        assert active.aktif is True
        assert candidate.aktif is False
        status = client.get("/api/model/status", headers=admin).json()
        assert status["active_version"]["id"] == active.id
        assert status["latest_metrics"]["status"] == "failed"
    finally:
        _cleanup(db, ("failed-active", "failed-candidate"), job_ids)
        db.close()


def test_training_candidate_waits_for_staff_activation(client, admin, monkeypatch, tmp_path):
    model_path = tmp_path / "best.pt"
    model_path.write_bytes(b"active")
    active_artifact = tmp_path / "active-version.pt"
    active_artifact.write_bytes(b"active")
    monkeypatch.setattr(config, "MODEL_PATH", model_path)
    monkeypatch.setattr(config, "MODEL_CANDIDATES_DIR", tmp_path / "candidates")
    reloads = []
    monkeypatch.setattr(model_training, "reload_active_model", lambda: reloads.append(True))
    db = SessionLocal()
    job_ids = []
    try:
        active = _version(
            db, name="worker-active", path=active_artifact, active=True, metrics={"map50": 0.9},
        )
        job = TrainingJob(status="evaluating", progress=90)
        db.add(job)
        db.commit()
        job_ids.append(job.id)
        candidate_path = tmp_path / "trained-candidate.pt"
        candidate_path.write_bytes(b"candidate")

        assert model_training.aktifkan_kandidat(
            db, job.id, str(candidate_path), {"map50": 0.95}, known_classes=["new_product"],
        ) is True

        db.refresh(job)
        db.refresh(active)
        candidate = db.query(ModelVersion).filter_by(training_job_id=job.id).one()
        assert job.status == "succeeded"
        assert active.aktif is True
        assert candidate.aktif is False
        assert model_path.read_bytes() == b"active"
        assert reloads == []
        status = client.get("/api/model/status", headers=admin)
        assert status.status_code == 200
        assert status.json()["candidate_version"]["id"] == candidate.id
    finally:
        if job_ids:
            db.execute(delete(ModelVersion).where(ModelVersion.training_job_id.in_(job_ids)))
        _cleanup(db, ("worker-active",), job_ids)
        db.close()


def test_model_status_handles_candidate_without_artifact_path():
    candidate = types.SimpleNamespace(
        aktif=False,
        metrics={"map50": 0.95},
        training_job_id=1,
        artifact_path=None,
    )

    class FakeDB:
        def scalar(self, query):
            return None

        def scalars(self, query):
            return [candidate]

        def get(self, entity, identity):
            return types.SimpleNamespace(status="succeeded")

    result = model_router.status(u=types.SimpleNamespace(), db=FakeDB())

    assert result["candidate_version"] is None


def test_activation_reloads_model_without_process_restart(client, admin, monkeypatch, tmp_path):
    model_path = tmp_path / "best.pt"
    model_path.write_bytes(b"old")
    previous_artifact = tmp_path / "previous.pt"
    previous_artifact.write_bytes(b"old")
    monkeypatch.setattr(config, "MODEL_PATH", model_path)
    loaded = []

    class FakeYolo:
        def __init__(self, path):
            self.artifact = open(path, "rb").read()
            loaded.append(self.artifact)

        def predict(self, *args, **kwargs):
            return [types.SimpleNamespace(names={}, boxes=[])]

    monkeypatch.setitem(sys.modules, "ultralytics", types.SimpleNamespace(YOLO=FakeYolo))
    from app.detector.yolo_detector import DetektorYolo

    previous_instance = DetektorYolo._inst
    DetektorYolo._inst = None
    db = SessionLocal()
    job_ids = []
    try:
        detector = DetektorYolo.instance()
        active = _version(db, name="live-active", path=previous_artifact, active=True, metrics={"map50": 0.9})
        job = TrainingJob(status="succeeded", progress=100, metrics={"map50": 0.95})
        db.add(job)
        db.commit()
        job_ids.append(job.id)
        candidate_path = tmp_path / "candidate.pt"
        candidate_path.write_bytes(b"new")
        candidate = _version(
            db, name="live-candidate", path=candidate_path, active=False,
            metrics={"map50": 0.95}, job=job,
        )

        response = client.post(f"/api/model/versi/{candidate.id}/aktifkan", headers=admin)

        assert response.status_code == 200
        assert loaded == [b"old", b"new"]
        detector.deteksi(_image(), [])
        assert loaded == [b"old", b"new"]
        response = client.post(f"/api/model/versi/{active.id}/rollback", headers=admin)
        assert response.status_code == 200
        assert loaded == [b"old", b"new", b"old"]
        assert model_path.read_bytes() == b"old"
        db.refresh(active)
        assert active.aktif is True
    finally:
        _cleanup(db, ("live-active", "live-candidate"), job_ids)
        db.close()
        DetektorYolo._inst = previous_instance


def test_active_model_persists_across_restart(monkeypatch, tmp_path):
    model_path = tmp_path / "best.pt"
    artifact = tmp_path / "versions" / "v3" / "best.pt"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"persisted")
    monkeypatch.setattr(config, "MODEL_PATH", model_path)
    db = SessionLocal()
    try:
        active = _version(db, name="restart-active", path=artifact, active=True, metrics={"map50": 0.9})
        model_path.write_bytes(b"stale")

        assert model_training.restore_active_version(db) is True
        db.close()
        with SessionLocal() as restarted_db:
            selected = restarted_db.get(ModelVersion, active.id)
            assert selected.aktif is True
            assert model_path.read_bytes() == b"persisted"
    finally:
        if db.is_active:
            _cleanup(db, ("restart-active",))
            db.close()


def test_low_confidence_detections_are_not_added_to_cart(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "AMBANG_TERIMA", 0.5)
    monkeypatch.setattr(config, "AMBANG_RAGU", 0.7)
    db = SessionLocal()
    product = Produk(
        nama="Review Product",
        nama_kelas=f"review_product_{tmp_path.name.replace('-', '_')}",
        harga=1000,
        stok=5,
    )
    db.add(product)
    db.commit()

    class FakeDetector:
        mode = "yolo"

        def deteksi(self, data, classes):
            return [
                {"kelas": product.nama_kelas, "keyakinan": 0.65, "kotak": [1, 2, 10, 12]},
                {"kelas": product.nama_kelas, "keyakinan": 0.45, "kotak": [2, 3, 11, 13]},
                {"kelas": "unknown_class", "keyakinan": 0.95, "kotak": [3, 4, 12, 14]},
            ], (32, 24)

    monkeypatch.setattr(deteksi, "ambil_detektor", FakeDetector)
    try:
        result = deteksi.proses(db, None, _image(), "image/jpeg", simpan=False)

        assert result["item"] == []
        assert len(result["perlu_tinjau"]) == 3
        assert {candidate["alasan"] for candidate in result["perlu_tinjau"]} == {
            "keyakinan_rendah", "kelas_tidak_dikenal",
        }
    finally:
        db.delete(product)
        db.commit()
        db.close()
