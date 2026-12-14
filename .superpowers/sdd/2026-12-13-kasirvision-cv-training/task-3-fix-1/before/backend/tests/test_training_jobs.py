from pathlib import Path

import pytest
from sqlalchemy import select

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
