import hashlib
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..models import ModelVersion, Produk, SampelLatih, TrainingJob
from .training_data import kesiapan_dataset


def capture_group_split(capture_group: str) -> str:
    bucket = int.from_bytes(
        hashlib.sha256(capture_group.encode("utf-8")).digest()[:8],
        byteorder="big",
    ) % 100
    if bucket < 70:
        return "train"
    if bucket < 90:
        return "val"
    return "test"


def claim_next_job(db: Session, worker_id: Optional[str] = None) -> Optional[TrainingJob]:
    job = db.scalar(
        select(TrainingJob)
        .where(TrainingJob.status == "queued")
        .order_by(TrainingJob.id)
        .with_for_update()
    )
    if not job:
        return None
    job.status = "running"
    job.progress = 10
    job.claimed_by = worker_id or uuid.uuid4().hex
    job.dimulai_pada = datetime.now()
    db.commit()
    return job


def siapkan_dataset(db: Session, job_id: int) -> dict:
    readiness = kesiapan_dataset(db)
    if not readiness["siap"]:
        raise RuntimeError("Dataset belum siap untuk dilatih")

    job_dir = config.TRAINING_RUNS_DIR / str(job_id)
    data_dir = job_dir / "dataset"
    for split in ("train", "val", "test"):
        (data_dir / "images" / split).mkdir(parents=True, exist_ok=True)
        (data_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

    rows = db.execute(
        select(SampelLatih, Produk)
        .join(Produk, SampelLatih.produk_id == Produk.id)
        .where(
            Produk.aktif.is_(True),
            SampelLatih.label_status == "valid",
        )
        .order_by(Produk.id, SampelLatih.id)
    ).all()

    products = []
    product_ids = sorted({product.id for _, product in rows})
    for product_id in product_ids:
        product = db.get(Produk, product_id)
        products.append(product)

    yaml_path = job_dir / "data.yaml"
    yaml_path.parent.mkdir(parents=True, exist_ok=True)
    names = ", ".join(repr(product.nama_kelas) for product in products)
    yaml_path.write_text(
        f"path: {data_dir.as_posix()}\n"
        f"train: images/train\n"
        f"val: images/val\n"
        f"test: images/test\n"
        f"names: [{names}]\n",
        encoding="utf-8",
    )

    class_index = {product.id: index for index, product in enumerate(products)}
    counts = {"train": 0, "val": 0, "test": 0}
    for sample, product in rows:
        split = capture_group_split(sample.capture_group)
        if split != sample.split:
            raise RuntimeError("Split sampel tidak konsisten dengan capture_group")
        source = config.FOTO_LATIH_DIR / Path(sample.foto_path).name
        if not source.is_file():
            raise RuntimeError(f"Foto sampel tidak ditemukan: {sample.foto_path}")
        image_name = f"{sample.id}{source.suffix.lower()}"
        target = data_dir / "images" / split / image_name
        shutil.copy2(source, target)

        x1, y1, x2, y2 = sample.kotak_x1, sample.kotak_y1, sample.kotak_x2, sample.kotak_y2
        cx, cy, width, height = (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1
        label_name = f"{sample.id}.txt"
        (data_dir / "labels" / split / label_name).write_text(
            f"{class_index[product.id]} {cx:.12f} {cy:.12f} {width:.12f} {height:.12f}\n",
            encoding="utf-8",
        )
        counts[split] += 1

    return {"data_yaml": str(yaml_path), "counts": counts, "classes": [p.nama_kelas for p in products]}


def _call_trainer(trainer, data_yaml: str, job_dir: Path) -> tuple[str, dict]:
    if hasattr(trainer, "train") and hasattr(trainer, "evaluate"):
        try:
            artifact = trainer.train(
                data=data_yaml,
                project=str(job_dir),
                epochs=config.TRAINING_EPOCHS,
            )
        except TypeError:
            artifact = trainer.train(data_yaml, str(job_dir))
        if isinstance(artifact, dict):
            artifact_path = artifact["artifact_path"]
        else:
            artifact_path = str(artifact)
        try:
            metrics = trainer.evaluate(model=artifact_path, data=data_yaml)
        except TypeError:
            metrics = trainer.evaluate(artifact_path, data_yaml)
        if hasattr(metrics, "box"):
            metrics = {"map50": float(metrics.box.map50)}
        elif isinstance(metrics, dict):
            metrics = dict(metrics)
        else:
            metrics = {"map50": float(metrics)}
        return artifact_path, metrics

    if callable(trainer):
        try:
            result = trainer(
                data=data_yaml,
                candidate_dir=str(job_dir),
                epochs=config.TRAINING_EPOCHS,
            )
        except TypeError:
            result = trainer(data_yaml, str(job_dir))
        if isinstance(result, tuple):
            return str(result[0]), dict(result[1])
        if isinstance(result, dict):
            return str(result["artifact_path"]), dict(result.get("metrics", {}))
        return str(result), {}
    raise RuntimeError("Trainer tidak didukung")


def _normalize_metrics(metrics: dict) -> dict:
    if "map50" not in metrics:
        if "mAP@0.5" in metrics:
            metrics["map50"] = metrics["mAP@0.5"]
        elif "map50:0.95" in metrics:
            metrics["map50"] = metrics["map50:0.95"]
    return metrics


def aktifkan_kandidat(
    db: Session,
    job_id: int,
    candidate_path: str,
    metrics: dict,
) -> bool:
    job = db.get(TrainingJob, job_id)
    if not job:
        raise ValueError("Job training tidak ditemukan")

    metrics = _normalize_metrics(dict(metrics))
    map50 = float(metrics.get("map50", -1))
    if map50 < config.TRAINING_MAP50_THRESHOLD:
        job.status = "failed"
        job.progress = 100
        job.error = f"mAP@0.5 {map50:.3f} di bawah ambang {config.TRAINING_MAP50_THRESHOLD:.2f}"
        job.metrics = metrics
        job.selesai_pada = datetime.now()
        db.commit()
        return False

    candidate = Path(candidate_path)
    if not candidate.is_file():
        job.status = "failed"
        job.progress = 100
        job.error = "Artefak kandidat tidak ditemukan"
        job.metrics = metrics
        job.selesai_pada = datetime.now()
        db.commit()
        return False

    config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    config.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)

    for version in db.scalars(select(ModelVersion).where(ModelVersion.aktif.is_(True))).all():
        version.aktif = False
    existing_versions = db.scalars(select(ModelVersion)).all()
    numeric_versions = [
        int(version.versi) for version in existing_versions if version.versi.isdigit()
    ]
    next_number = max(numeric_versions, default=0) + 1
    candidate_dir = config.MODEL_CANDIDATES_DIR / f"v{next_number}"
    candidate_dir.mkdir(parents=True, exist_ok=True)
    immutable_candidate = candidate_dir / "best.pt"
    shutil.copy2(candidate, immutable_candidate)
    temporary_active = config.MODEL_PATH.with_suffix(config.MODEL_PATH.suffix + ".tmp")
    shutil.copy2(immutable_candidate, temporary_active)
    os.replace(temporary_active, config.MODEL_PATH)
    version = ModelVersion(
        training_job_id=job.id,
        versi=str(next_number),
        artifact_path=str(immutable_candidate.resolve()),
        aktif=True,
        metrics=metrics,
    )
    db.add(version)
    job.status = "succeeded"
    job.progress = 100
    job.metrics = metrics
    job.artifact_path = str(immutable_candidate.resolve())
    job.error = None
    job.selesai_pada = datetime.now()
    db.commit()
    return True


def jalankan_job(db: Session, job_id: int, trainer: Optional[Callable] = None) -> bool:
    job = db.get(TrainingJob, job_id)
    if not job:
        raise ValueError("Job training tidak ditemukan")
    if job.status not in {"queued", "running"}:
        return False

    job.status = "running"
    job.progress = 20
    db.commit()
    try:
        dataset = siapkan_dataset(db, job.id)
        job.status = "evaluating"
        job.progress = 60
        db.commit()

        if trainer is None:
            trainer = _UltralyticsTrainer()
        candidate_path, metrics = _call_trainer(trainer, dataset["data_yaml"], config.TRAINING_RUNS_DIR / str(job.id))
        job.status = "evaluating"
        job.progress = 90
        db.commit()
        return aktifkan_kandidat(db, job.id, candidate_path, metrics)
    except Exception as exc:
        job.status = "failed"
        job.progress = 100
        job.error = str(exc)
        job.selesai_pada = datetime.now()
        db.commit()
        raise


class _UltralyticsTrainer:
    def train(self, data: str, project: str, epochs: int) -> str:
        from ultralytics import YOLO

        result = YOLO("yolov8n.pt").train(
            data=data,
            epochs=epochs,
            imgsz=640,
            project=project,
            name="candidate",
            patience=20,
            exist_ok=True,
        )
        return str(Path(project) / "candidate" / "weights" / "best.pt")

    def evaluate(self, model: str, data: str) -> dict:
        from ultralytics import YOLO

        result = YOLO(model).val(data=data, split="test", imgsz=640)
        box = result.box
        return {
            "map50": float(box.map50),
            "map": float(box.map),
            "precision": float(box.mp),
            "recall": float(box.mr),
        }
