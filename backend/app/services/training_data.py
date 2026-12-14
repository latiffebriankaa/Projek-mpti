import io
import hashlib
import uuid
import warnings
from collections import Counter

from fastapi import HTTPException
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..models import Produk, SampelLatih

_FORMAT = {"image/jpeg": ("JPEG", ".jpg"), "image/png": ("PNG", ".png"), "image/webp": ("WEBP", ".webp")}
def _format_foto(data: bytes, content_type: str) -> str:
    if content_type not in _FORMAT:
        raise HTTPException(415, "Format foto harus JPG, PNG, atau WebP")
    if not data:
        raise HTTPException(400, "Foto tidak boleh kosong")
    if len(data) > config.MAKS_UKURAN_FOTO:
        raise HTTPException(413, "Ukuran foto melebihi 8 MB")

    expected_format, extension = _FORMAT[content_type]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.format != expected_format:
                    raise ValueError("Format berkas tidak sesuai")
                image.verify()
            with Image.open(io.BytesIO(data)) as image:
                image.load()
    except Exception as exc:
        raise HTTPException(400, "Berkas foto tidak valid") from exc
    return extension


def _split_untuk(capture_group: str) -> str:
    bucket = int.from_bytes(
        hashlib.sha256(capture_group.encode("utf-8")).digest()[:8],
        byteorder="big",
    ) % 100
    if bucket < 70:
        return "train"
    if bucket < 90:
        return "val"
    return "test"


def simpan_sampel(db: Session, produk: Produk, data: bytes, content_type: str,
                  kotak: list[float], capture_group: str) -> dict:
    extension = _format_foto(data, content_type)
    nama = f"{uuid.uuid4().hex}{extension}"
    path = config.FOTO_LATIH_DIR / nama
    try:
        split = _split_untuk(capture_group)
        path.write_bytes(data)
        sample = SampelLatih(
            produk_id=produk.id,
            foto_path=nama,
            capture_group=capture_group,
            kotak_x1=kotak[0],
            kotak_y1=kotak[1],
            kotak_x2=kotak[2],
            kotak_y2=kotak[3],
            split=split,
            label_status="valid",
        )
        db.add(sample)
        db.commit()
    except Exception as exc:
        db.rollback()
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        raise HTTPException(500, "Sampel gagal disimpan") from exc

    return {
        "id": sample.id,
        "produk_id": sample.produk_id,
        "foto": f"/api/model/sampel/{sample.id}/foto",
        "capture_group": sample.capture_group,
        "kotak": kotak,
        "split": sample.split,
        "label_status": sample.label_status,
    }


def kesiapan_dataset(db: Session) -> dict:
    rows = db.execute(
        select(SampelLatih, Produk)
        .join(Produk, SampelLatih.produk_id == Produk.id)
        .where(Produk.aktif.is_(True))
        .order_by(Produk.id, SampelLatih.id)
    ).all()
    per_produk: dict[int, dict] = {}
    for sample, product in rows:
        item = per_produk.setdefault(product.id, {
            "produk_id": product.id,
            "nama_kelas": product.nama_kelas,
            "jumlah_sampel": 0,
            "jumlah_berlabel": 0,
            "split": Counter(train=0, val=0, test=0),
        })
        item["jumlah_sampel"] += 1
        if sample.label_status == "valid":
            item["jumlah_berlabel"] += 1
            item["split"][sample.split] += 1

    classes, warnings_ = [], []
    for item in per_produk.values():
        class_warnings = []
        if item["jumlah_berlabel"] == 0:
            class_warnings.append("Belum ada sampel berlabel yang valid.")
        if item["split"]["test"] == 0:
            class_warnings.append("Belum ada sampel pada split test.")
        item["split"] = dict(item["split"])
        item["peringatan"] = class_warnings
        classes.append(item)
        warnings_.extend(
            {"produk_id": item["produk_id"], "nama_kelas": item["nama_kelas"], "pesan": warning}
            for warning in class_warnings
        )

    if not classes:
        warnings_.append({"pesan": "Belum ada sampel untuk dataset."})
    return {"siap": bool(classes) and not warnings_, "kelas": classes, "peringatan": warnings_}
