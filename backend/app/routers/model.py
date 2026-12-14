import json
import math
import re
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..deps import hanya_admin, pengguna_aktif
from ..models import ModelVersion, Pengguna, Produk, SampelLatih
from ..schemas import KotakLatih
from ..services.training_data import kesiapan_dataset, simpan_sampel
from ..models import TrainingJob
from ..services.model_training import (
    activate_model_version,
    ensure_active_version,
    pastikan_ada_kelas_baru,
    rollback_active_version,
)

router = APIRouter(prefix="/api/model", tags=["model"])


@router.get("/status")
def status(u: Pengguna = Depends(pengguna_aktif), db: Session = Depends(get_db)):
    active = db.scalar(
        select(ModelVersion).where(ModelVersion.aktif.is_(True)).order_by(ModelVersion.id.desc())
    )
    latest_job = db.scalar(select(TrainingJob).order_by(TrainingJob.id.desc()))
    candidate = None
    for version in db.scalars(
        select(ModelVersion).where(ModelVersion.aktif.is_(False)).order_by(ModelVersion.id.desc())
    ):
        job = db.get(TrainingJob, version.training_job_id) if version.training_job_id else None
        try:
            map50 = float((version.metrics or {}).get("map50", -1))
        except (TypeError, ValueError):
            map50 = -1
        if (
            job and job.status == "succeeded"
            and math.isfinite(map50) and map50 >= config.TRAINING_MAP50_THRESHOLD
            and version.artifact_path
            and Path(version.artifact_path).is_file()
        ):
            candidate = version
            break

    def ringkasan(version):
        return {"id": version.id, "versi": version.versi, "metrics": version.metrics}

    return {
        "mode": config.DETEKSI_MODE,
        "model_ada": config.MODEL_PATH.exists(),
        "ambang_terima": config.AMBANG_TERIMA,
        "ambang_ragu": config.AMBANG_RAGU,
        "active_version": ringkasan(active) if active else None,
        "candidate_version": ringkasan(candidate) if candidate else None,
        "latest_metrics": {
            "job_id": latest_job.id,
            "status": latest_job.status,
            "metrics": latest_job.metrics,
        } if latest_job else None,
    }


@router.post("/sampel", status_code=201)
async def unggah_sampel(
    foto: UploadFile = File(...),
    produk_id: int = Form(...),
    kotak: str = Form(...),
    capture_group: Optional[str] = Form(default=None),
    u: Pengguna = Depends(hanya_admin),
    db: Session = Depends(get_db),
):
    try:
        kotak_data = KotakLatih.model_validate({"kotak": json.loads(kotak)})
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, "Kotak harus berisi empat koordinat ternormalisasi yang valid") from exc

    if capture_group is not None and (
        not capture_group or len(capture_group) > 64 or not re.fullmatch(r"[A-Za-z0-9_-]+", capture_group)
    ):
        raise HTTPException(422, "capture_group hanya boleh berisi huruf, angka, garis bawah, dan tanda hubung (maksimal 64)")
    capture_group = capture_group or uuid.uuid4().hex

    produk = db.get(Produk, produk_id)
    if not produk or not produk.aktif:
        raise HTTPException(404, "Produk tidak ditemukan atau nonaktif")

    data = await foto.read(config.MAKS_UKURAN_FOTO + 1)
    return simpan_sampel(db, produk, data, foto.content_type or "", kotak_data.kotak, capture_group)


@router.get("/dataset")
def dataset(u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    return kesiapan_dataset(db)


@router.post("/latih", status_code=202)
def latih(u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    dataset = kesiapan_dataset(db)
    if not dataset["siap"]:
        raise HTTPException(409, "Dataset belum siap untuk dilatih")

    ensure_active_version(db)
    dataset_classes = [item["nama_kelas"] for item in dataset["kelas"]]
    if not pastikan_ada_kelas_baru(db, dataset_classes):
        raise HTTPException(409, "Model aktif sudah mengenal semua kelas dataset")

    queued = db.scalar(
        select(TrainingJob)
        .where(TrainingJob.status.in_(("queued", "running", "evaluating")))
        .order_by(TrainingJob.id.desc())
    )
    if queued:
        raise HTTPException(409, "Masih ada job training aktif")

    job = TrainingJob(status="queued", progress=0)
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"job_id": job.id, "status": job.status}


@router.get("/latih/{job_id}")
def status_latih(job_id: int, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    job = db.get(TrainingJob, job_id)
    if not job:
        raise HTTPException(404, "Job training tidak ditemukan")
    return {
        "job_id": job.id,
        "status": job.status,
        "progress": job.progress,
        "error": job.error,
        "metrics": job.metrics,
        "artifact_path": job.artifact_path,
    }


@router.post("/versi/{version_id}/rollback")
def rollback_versi(version_id: int, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    if not rollback_active_version(db, version_id):
        raise HTTPException(404, "Versi model atau artefak tidak ditemukan")
    return {"aktif": True, "versi_id": version_id}


@router.post("/versi/{version_id}/aktifkan")
def aktifkan_versi(version_id: int, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    try:
        activate_model_version(db, version_id)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"aktif": True, "versi_id": version_id}


@router.get("/sampel/{sampel_id}/foto")
def foto_sampel(sampel_id: int, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    sample = db.get(SampelLatih, sampel_id)
    if not sample or Path(sample.foto_path).name != sample.foto_path:
        raise HTTPException(404, "Foto sampel tidak ditemukan")
    path = config.FOTO_LATIH_DIR / sample.foto_path
    if not path.is_file():
        raise HTTPException(404, "Foto sampel tidak ditemukan")
    return FileResponse(path)
