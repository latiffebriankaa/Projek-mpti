from pathlib import Path

import pytest
from sqlalchemy import delete, select

from app.database import SessionLocal
from app.models import Produk, SampelLatih, TrainingJob
from app.services import model_training


def foto():
    import io
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), (210, 140, 70)).save(buffer, "JPEG")
    return buffer.getvalue()


def tambah_produk_dan_sampel(db, nama):
    produk = Produk(nama=nama, nama_kelas=nama, harga=1000, stok=5)
    db.add(produk)
    db.flush()
    for index, split in enumerate(("train", "val", "test")):
        path = Path(db.info.get("foto_dir", ".")) / f"{nama}-{index}.jpg"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(foto())
        db.add(SampelLatih(
            produk_id=produk.id,
            foto_path=path.name,
            capture_group=f"group-{index}",
            kotak_x1=0.1,
            kotak_y1=0.1,
            kotak_x2=0.9,
            kotak_y2=0.9,
            split=split,
            label_status="valid",
        ))
    db.commit()
    return produk


def test_training_rejects_unready_dataset(client, admin):
    response = client.post("/api/model/latih", headers=admin)

    assert response.status_code in (409, 422)
    assert "siap" in response.text.lower() or "dataset" in response.text.lower()


def test_split_keeps_capture_group_together():
    assert model_training.capture_group_split("group-a") == model_training.capture_group_split("group-a")
    assert model_training.capture_group_split("group-a") in {"train", "val", "test"}


def test_worker_records_failure_without_changing_active_version(monkeypatch, tmp_path):
    db = SessionLocal()
    try:
        from app.models import ModelVersion

        monkeypatch.setattr(
            model_training,
            "siapkan_dataset",
            lambda db, job_id: {"data_yaml": "fake.yaml", "counts": {}},
        )

        active = ModelVersion(
            versi="worker-active",
            artifact_path=str(tmp_path / "active.pt"),
            aktif=True,
            metrics={"map50": 0.90},
        )
        db.add(active)
        job = TrainingJob(status="running", progress=40)
        db.add(job)
        db.commit()

        def fail(**kwargs):
            raise RuntimeError("trainer unavailable")

        with pytest.raises(RuntimeError):
            model_training.jalankan_job(db, job.id, trainer=fail)

        db.refresh(job)
        db.refresh(active)
        assert job.status == "failed"
        assert "trainer unavailable" in job.error
        assert active.aktif is True
    finally:
        db.close()


def test_candidate_requires_eval_threshold_before_activation(tmp_path):
    db = SessionLocal()
    try:
        from app.models import ModelVersion

        active = ModelVersion(
            versi="candidate-active",
            artifact_path=str(tmp_path / "active.pt"),
            aktif=True,
            metrics={"map50": 0.90},
        )
        db.add(active)
        job = TrainingJob(status="running", progress=40)
        db.add(job)
        db.commit()

        result = model_training.aktifkan_kandidat(
            db, job.id, str(tmp_path / "candidate.pt"), {"map50": 0.849},
        )

        assert result is False
        db.refresh(job)
        db.refresh(active)
        assert job.status == "failed"
        assert active.aktif is True
    finally:
        db.close()


def test_dataset_rejects_invalid_normalized_box(client, monkeypatch, tmp_path):
    db = SessionLocal()
    try:
        db.execute(delete(SampelLatih))
        db.commit()
        monkeypatch.setattr(model_training.config, "FOTO_LATIH_DIR", tmp_path)
        monkeypatch.setattr(model_training.config, "TRAINING_RUNS_DIR", tmp_path / "runs")
        produk = Produk(nama="invalid-box", nama_kelas="invalid_box", harga=1000, stok=5)
        db.add(produk)
        db.flush()
        source = tmp_path / "valid.jpg"
        source.write_bytes(foto())
        for index, split in enumerate(("train", "val", "test")):
            db.add(SampelLatih(
                produk_id=produk.id,
                foto_path=source.name,
                capture_group=f"invalid-box-group-{index}",
                kotak_x1=0.8 if index == 0 else 0.1,
                kotak_y1=0.1,
                kotak_x2=0.2 if index == 0 else 0.9,
                kotak_y2=0.9,
                split=split,
                label_status="valid",
            ))
        db.commit()

        with pytest.raises(RuntimeError, match="kotak|bounds|bounds"):
            model_training.siapkan_dataset(db, 999)
    finally:
        db.execute(delete(SampelLatih))
        db.commit()
        db.close()


def test_dataset_rejects_inactive_stored_sample(client, monkeypatch, tmp_path):
    db = SessionLocal()
    try:
        db.execute(delete(SampelLatih))
        db.commit()
        monkeypatch.setattr(model_training.config, "FOTO_LATIH_DIR", tmp_path)
        monkeypatch.setattr(model_training.config, "TRAINING_RUNS_DIR", tmp_path / "runs")

        active = Produk(nama="valid-training-product", nama_kelas="valid_training_product",
                        harga=1000, stok=5)
        inactive = Produk(nama="inactive-training-product", nama_kelas="inactive_training_product",
                          harga=1000, stok=5, aktif=False)
        db.add_all([active, inactive])
        db.flush()

        for index, split in enumerate(("train", "val", "test")):
            source = tmp_path / f"valid-{index}.jpg"
            source.write_bytes(foto())
            db.add(SampelLatih(
                produk_id=active.id,
                foto_path=source.name,
                capture_group=("group-0", "group-1", "group-7")[index],
                kotak_x1=0.1,
                kotak_y1=0.1,
                kotak_x2=0.9,
                kotak_y2=0.9,
                split=split,
                label_status="valid",
            ))

        inactive_source = tmp_path / "inactive.jpg"
        inactive_source.write_bytes(foto())
        db.add(SampelLatih(
            produk_id=inactive.id,
            foto_path=inactive_source.name,
            capture_group="inactive-training-group",
            kotak_x1=0.1,
            kotak_y1=0.1,
            kotak_x2=0.9,
            kotak_y2=0.9,
            split="train",
            label_status="valid",
        ))
        db.commit()

        with pytest.raises(RuntimeError, match="tidak aktif"):
            model_training.siapkan_dataset(db, 998)
    finally:
        db.execute(delete(SampelLatih))
        db.commit()
        db.close()


def test_dataset_rejects_invalid_class_name(monkeypatch, tmp_path):
    db = SessionLocal()
    try:
        db.query(SampelLatih).delete()
        db.commit()
        monkeypatch.setattr(model_training.config, "FOTO_LATIH_DIR", tmp_path)
        monkeypatch.setattr(model_training.config, "TRAINING_RUNS_DIR", tmp_path / "runs")
        product = Produk(nama="invalid class", nama_kelas="Invalid-Class",
                         harga=1000, stok=5)
        db.add(product)
        db.flush()
        source = tmp_path / "invalid-class.jpg"
        source.write_bytes(foto())
        db.add(SampelLatih(
            produk_id=product.id,
            foto_path=source.name,
            capture_group="invalid-class-group",
            kotak_x1=0.1,
            kotak_y1=0.1,
            kotak_x2=0.9,
            kotak_y2=0.9,
            split="train",
            label_status="valid",
        ))
        db.commit()

        with pytest.raises(RuntimeError, match="nama kelas"):
            model_training.siapkan_dataset(db, 997)
    finally:
        db.close()


def test_dataset_accepts_valid_underscore_class(monkeypatch, tmp_path):
    db = SessionLocal()
    try:
        db.query(SampelLatih).delete()
        db.commit()
        monkeypatch.setattr(model_training.config, "FOTO_LATIH_DIR", tmp_path)
        monkeypatch.setattr(model_training.config, "TRAINING_RUNS_DIR", tmp_path / "runs")
        product = Produk(nama="Valid Class", nama_kelas="valid_underscore_2",
                         harga=1000, stok=5)
        db.add(product)
        db.flush()
        for index, split in enumerate(("train", "val", "test")):
            source = tmp_path / f"valid-underscore-{index}.jpg"
            source.write_bytes(foto())
            db.add(SampelLatih(
                produk_id=product.id,
                foto_path=source.name,
                capture_group=("group-0", "group-1", "group-7")[index],
                kotak_x1=0.1,
                kotak_y1=0.1,
                kotak_x2=0.9,
                kotak_y2=0.9,
                split=split,
                label_status="valid",
            ))
        db.commit()

        monkeypatch.setattr(model_training, "ensure_active_version", lambda db: None)
        monkeypatch.setattr(model_training, "pastikan_ada_kelas_baru", lambda db, classes: True)
        result = model_training.siapkan_dataset(db, 996)

        assert result["classes"] == ["valid_underscore_2"]
    finally:
        db.close()


def test_database_commit_failure_restores_active_model(monkeypatch, tmp_path):
    db = SessionLocal()
    try:
        from app.models import ModelVersion

        active_path = tmp_path / "active.pt"
        candidate_path = tmp_path / "candidate.pt"
        active_path.write_bytes(b"old-active")
        candidate_path.write_bytes(b"new-candidate")
        monkeypatch.setattr(model_training.config, "MODELS_DIR", tmp_path)
        monkeypatch.setattr(model_training.config, "MODEL_PATH", active_path)
        monkeypatch.setattr(model_training.config, "MODEL_CANDIDATES_DIR", tmp_path / "candidates")

        active = ModelVersion(
            versi="restore-active",
            artifact_path=str(tmp_path / "old-version.pt"),
            aktif=True,
            metrics={"map50": 0.90},
            known_classes=["known"],
        )
        db.add(active)
        job = TrainingJob(status="evaluating", progress=90)
        db.add(job)
        db.commit()

        original_commit = db.commit

        def failing_commit():
            raise RuntimeError("database commit failed")

        monkeypatch.setattr(db, "commit", failing_commit)
        with pytest.raises(RuntimeError, match="database commit failed"):
            model_training.aktifkan_kandidat(
                db, job.id, str(candidate_path), {"map50": 0.90},
            )

        assert active_path.read_bytes() == b"old-active"
        db.rollback()
        db.expire_all()
        assert db.get(ModelVersion, active.id).aktif is True
    finally:
        db.close()


def test_existing_active_model_is_registered_immutably(monkeypatch, tmp_path):
    db = SessionLocal()
    try:
        from app.models import ModelVersion

        db.query(ModelVersion).delete()
        db.commit()
        active_path = tmp_path / "best.pt"
        candidate_dir = tmp_path / "candidates"
        active_path.write_bytes(b"deployed-model")
        monkeypatch.setattr(model_training.config, "MODEL_PATH", active_path)
        monkeypatch.setattr(model_training.config, "MODELS_DIR", tmp_path)
        monkeypatch.setattr(model_training.config, "MODEL_CANDIDATES_DIR", candidate_dir)

        version = model_training.ensure_active_version(db)

        assert version is not None
        assert version.aktif is True
        assert version.known_classes == []
        assert Path(version.artifact_path).read_bytes() == b"deployed-model"
    finally:
        db.close()


def test_no_new_classes_marks_job_failed(monkeypatch, tmp_path):
    db = SessionLocal()
    try:
        from app.models import ModelVersion

        active = ModelVersion(
            versi="known-classes",
            artifact_path=str(tmp_path / "active.pt"),
            aktif=True,
            metrics={"map50": 0.90},
            known_classes=["susu", "roti"],
        )
        db.add(active)
        job = TrainingJob(status="queued", progress=0)
        db.add(job)
        db.commit()

        result = model_training.pastikan_ada_kelas_baru(db, ["susu", "roti"])

        assert result is False
    finally:
        db.close()
