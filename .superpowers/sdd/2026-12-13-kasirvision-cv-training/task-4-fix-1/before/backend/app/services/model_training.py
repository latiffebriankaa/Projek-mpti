import hashlib
import importlib.util
import math
import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..detector.yolo_detector import MODEL_LOCK, reload_active_model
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
    all_rows = db.execute(
        select(SampelLatih, Produk)
        .outerjoin(Produk, SampelLatih.produk_id == Produk.id)
        .order_by(Produk.id, SampelLatih.id)
    ).all()

    for sample, product in all_rows:
        if product is None:
            raise RuntimeError("Sampel memiliki produk_id yang tidak ditemukan")
        if not product.aktif:
            raise RuntimeError("Sampel memiliki produk_id yang tidak aktif")
        if not product.nama_kelas or re.fullmatch(r"[a-z0-9_]+", product.nama_kelas) is None:
            raise RuntimeError("Sampel memiliki nama kelas produk yang tidak valid")
        if sample.label_status != "valid":
            raise RuntimeError("Sampel memiliki label_status yang tidak valid")
        coordinates = (
            sample.kotak_x1,
            sample.kotak_y1,
            sample.kotak_x2,
            sample.kotak_y2,
        )
        if not all(isinstance(value, (int, float)) and math.isfinite(float(value)) for value in coordinates):
            raise RuntimeError("Sampel memiliki kotak dengan koordinat tidak berhingga")
        x1, y1, x2, y2 = (float(value) for value in coordinates)
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise RuntimeError("Sampel memiliki kotak bounds yang tidak terurut atau tidak ternormalisasi")
        if capture_group_split(sample.capture_group) != sample.split:
            raise RuntimeError("Split sampel tidak konsisten dengan capture_group")
        source = config.FOTO_LATIH_DIR / Path(sample.foto_path).name
        if not source.is_file():
            raise RuntimeError(f"Foto sampel tidak ditemukan: {sample.foto_path}")

    rows = [
        (sample, product)
        for sample, product in all_rows
        if product is not None
        and product.aktif
        and sample.label_status == "valid"
    ]

    readiness = kesiapan_dataset(db)
    if not readiness["siap"]:
        raise RuntimeError("Dataset belum siap untuk dilatih")

    ensure_active_version(db)
    dataset_classes = sorted({product.nama_kelas for _, product in rows})
    if not pastikan_ada_kelas_baru(db, dataset_classes):
        raise RuntimeError("Tidak ada kelas baru untuk dilatih")

    job_dir = config.TRAINING_RUNS_DIR / str(job_id)
    data_dir = job_dir / "dataset"
    for split in ("train", "val", "test"):
        (data_dir / "images" / split).mkdir(parents=True, exist_ok=True)
        (data_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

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


def ensure_active_version(db: Session) -> Optional[ModelVersion]:
    active = db.scalar(select(ModelVersion).where(ModelVersion.aktif.is_(True)).order_by(ModelVersion.id.desc()))
    if active:
        if active.known_classes is None:
            active.known_classes = []
            db.commit()
        return active

    if not config.MODEL_PATH.is_file():
        return None

    existing_versions = db.scalars(select(ModelVersion)).all()
    numeric_versions = [int(v.versi) for v in existing_versions if v.versi.isdigit()]
    version_number = max(numeric_versions, default=0) + 1
    immutable_dir = config.MODEL_CANDIDATES_DIR / f"v{version_number}"
    immutable_dir.mkdir(parents=True, exist_ok=True)
    immutable_path = immutable_dir / "best.pt"
    shutil.copy2(config.MODEL_PATH, immutable_path)
    active = ModelVersion(
        versi=str(version_number),
        artifact_path=str(immutable_path.resolve()),
        aktif=True,
        metrics=None,
        known_classes=[],
    )
    db.add(active)
    db.commit()
    return active


def restore_active_version(db: Session) -> bool:
    active = db.scalar(
        select(ModelVersion).where(ModelVersion.aktif.is_(True)).order_by(ModelVersion.id.desc())
    )
    if not active or not active.artifact_path or not Path(active.artifact_path).is_file():
        return False

    source = Path(active.artifact_path)
    config.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = config.MODEL_PATH.with_suffix(f"{config.MODEL_PATH.suffix}.{uuid.uuid4().hex}.tmp")
    with MODEL_LOCK:
        try:
            if source.resolve() != config.MODEL_PATH.resolve():
                shutil.copy2(source, temporary)
                os.replace(temporary, config.MODEL_PATH)
            reload_active_model()
            return True
        finally:
            temporary.unlink(missing_ok=True)


def pastikan_ada_kelas_baru(db: Session, dataset_classes: list[str]) -> bool:
    active = ensure_active_version(db)
    if active is None:
        return True
    known = set(active.known_classes or [])
    return bool(set(dataset_classes) - known)


def _switch_active_version(db: Session, target: ModelVersion) -> bool:
    config.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    backup = config.MODEL_PATH.with_suffix(f"{config.MODEL_PATH.suffix}.{uuid.uuid4().hex}.backup")
    temporary = config.MODEL_PATH.with_suffix(f"{config.MODEL_PATH.suffix}.{uuid.uuid4().hex}.tmp")
    with MODEL_LOCK:
        had_active_file = config.MODEL_PATH.is_file()
        try:
            if had_active_file:
                shutil.copy2(config.MODEL_PATH, backup)
            shutil.copy2(target.artifact_path, temporary)
            os.replace(temporary, config.MODEL_PATH)
            reload_active_model()
            for version in db.scalars(select(ModelVersion).where(ModelVersion.aktif.is_(True))).all():
                version.aktif = False
            target.aktif = True
            db.commit()
            return True
        except Exception:
            db.rollback()
            if backup.is_file():
                os.replace(backup, config.MODEL_PATH)
            elif not had_active_file:
                config.MODEL_PATH.unlink(missing_ok=True)
            try:
                reload_active_model()
            except Exception:
                pass
            raise
        finally:
            temporary.unlink(missing_ok=True)
            backup.unlink(missing_ok=True)


def activate_model_version(db: Session, version_id: int) -> bool:
    target = db.get(ModelVersion, version_id)
    if not target:
        raise LookupError("Versi model tidak ditemukan")
    metrics = _normalize_metrics(dict(target.metrics or {}))
    try:
        map50 = float(metrics.get("map50", -1))
    except (TypeError, ValueError):
        map50 = -1
    job = db.get(TrainingJob, target.training_job_id) if target.training_job_id else None
    if (
        not math.isfinite(map50)
        or map50 < config.TRAINING_MAP50_THRESHOLD
        or not job
        or job.status != "succeeded"
    ):
        raise ValueError("Kandidat belum berhasil melewati evaluasi")
    if not target.artifact_path or not Path(target.artifact_path).is_file():
        raise FileNotFoundError("Artefak versi model tidak ditemukan")
    return _switch_active_version(db, target)


def rollback_active_version(db: Session, version_id: int) -> bool:
    target = db.get(ModelVersion, version_id)
    if not target or not target.artifact_path or not Path(target.artifact_path).is_file():
        return False
    return _switch_active_version(db, target)


def aktifkan_kandidat(
    db: Session,
    job_id: int,
    candidate_path: str,
    metrics: dict,
    known_classes: Optional[list[str]] = None,
) -> bool:
    job = db.get(TrainingJob, job_id)
    if not job:
        raise ValueError("Job training tidak ditemukan")

    metrics = _normalize_metrics(dict(metrics))
    try:
        map50 = float(metrics.get("map50", -1))
    except (TypeError, ValueError):
        map50 = -1
    if not math.isfinite(map50) or map50 < config.TRAINING_MAP50_THRESHOLD:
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

    ensure_active_version(db)
    active_versions = db.scalars(select(ModelVersion).where(ModelVersion.aktif.is_(True))).all()
    previous_known_classes = []
    for version in active_versions:
        previous_known_classes.extend(version.known_classes or [])

    existing_versions = db.scalars(select(ModelVersion)).all()
    numeric_versions = [
        int(version.versi) for version in existing_versions if version.versi.isdigit()
    ]
    next_number = max(numeric_versions, default=0) + 1
    candidate_dir = config.MODEL_CANDIDATES_DIR / f"v{next_number}"
    candidate_dir.mkdir(parents=True, exist_ok=True)
    immutable_candidate = candidate_dir / "best.pt"
    shutil.copy2(candidate, immutable_candidate)

    try:
        combined_classes = sorted(set(previous_known_classes).union(known_classes or []))
        version = ModelVersion(
            training_job_id=job.id,
            versi=str(next_number),
            artifact_path=str(immutable_candidate.resolve()),
            aktif=False,
            metrics=metrics,
            known_classes=combined_classes,
        )
        db.add(version)
        db.flush()
        job.status = "succeeded"
        job.progress = 100
        job.metrics = metrics
        job.artifact_path = str(immutable_candidate.resolve())
        job.error = None
        job.selesai_pada = datetime.now()
        _switch_active_version(db, version)
        return True
    except Exception as exc:
        db.rollback()
        try:
            failed_job = db.get(TrainingJob, job_id)
            if failed_job:
                failed_job.status = "failed"
                failed_job.progress = 100
                failed_job.error = f"Model activation failed: {exc}"
                failed_job.selesai_pada = datetime.now()
                db.commit()
        except Exception:
            db.rollback()
        raise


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
        return aktifkan_kandidat(
            db,
            job.id,
            candidate_path,
            metrics,
            known_classes=dataset["classes"],
        )
    except Exception as exc:
        job.status = "failed"
        job.progress = 100
        job.error = str(exc)
        job.selesai_pada = datetime.now()
        db.commit()
        raise


class _UltralyticsTrainer:
    def train(self, data: str, project: str, epochs: int) -> str:
        helper = _load_training_helper("train")
        result = helper.train_model(
            data=data,
            model=config.TRAINING_MODEL,
            epochs=epochs,
            imgsz=640,
            batch=16,
            name="candidate",
            project=project,
        )
        return str(Path(project) / "candidate" / "weights" / "best.pt")

    def evaluate(self, model: str, data: str) -> dict:
        helper = _load_training_helper("evaluate")
        return helper.evaluate_model(model=model, data=data, imgsz=640)


def _load_training_helper(script_name: str):
    script_path = config.ROOT_DIR / "training" / f"{script_name}.py"
    spec = importlib.util.spec_from_file_location(
        f"kasirvision_{script_name}",
        script_path,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Training helper tidak ditemukan: {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
