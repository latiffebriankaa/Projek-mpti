"""Jalankan deteksi pada foto, petakan ke produk, dan simpan riwayatnya."""
import time
import uuid
from collections import defaultdict
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import select

from .. import config
from ..detector import ambil_detektor
from ..models import Produk, RiwayatDeteksi

_UKURAN = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def proses(db, kasir, data: bytes, tipe: str, simpan: bool = True) -> dict:
    if tipe not in _UKURAN:
        raise HTTPException(415, "Format foto harus JPG, PNG, atau WebP")
    if len(data) > config.MAKS_UKURAN_FOTO:
        raise HTTPException(413, "Ukuran foto melebihi 8 MB")

    produk_aktif = db.execute(select(Produk).where(Produk.aktif.is_(True))).scalars().all()
    peta = {p.nama_kelas: p for p in produk_aktif}

    try:
        detektor = ambil_detektor()
        mulai = time.perf_counter()
        mentah, (lebar, tinggi) = detektor.deteksi(data, list(peta.keys()))
        ms = int((time.perf_counter() - mulai) * 1000)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(503, str(e))

    kotak, perlu_tinjau, tak_dikenal = [], [], []
    jumlah = defaultdict(lambda: {"jumlah": 0, "min_yakin": 1.0})
    for d in mentah:
        p = peta.get(d["kelas"])
        if not p:
            tak_dikenal.append(d["kelas"])
            perlu_tinjau.append({**d, "alasan": "kelas_tidak_dikenal"})
            continue
        if d["keyakinan"] < config.AMBANG_RAGU:
            perlu_tinjau.append({**d, "nama": p.nama, "alasan": "keyakinan_rendah"})
            continue
        kotak.append({**d, "produk_id": p.id, "nama": p.nama})
        j = jumlah[p.id]
        j["jumlah"] += 1
        j["min_yakin"] = min(j["min_yakin"], d["keyakinan"])

    item = [{"produk_id": pid, "nama": peta_id.nama, "harga": peta_id.harga, "stok": peta_id.stok,
             "jumlah": j["jumlah"], "keyakinan_min": j["min_yakin"],
             "ragu": j["min_yakin"] < config.AMBANG_RAGU}
            for pid, j in jumlah.items() for peta_id in [next(p for p in produk_aktif if p.id == pid)]]

    if not simpan:  # pemindaian langsung: jangan menimbun foto dan riwayat untuk setiap bingkai
        return {"riwayat_id": None, "mode": detektor.mode, "foto": None, "lebar": lebar, "tinggi": tinggi,
                "waktu_proses_ms": ms, "kotak": kotak, "item": item, "perlu_tinjau": perlu_tinjau,
                "kelas_tak_dikenal": sorted(set(tak_dikenal))}

    folder = config.UPLOAD_DIR / "deteksi"
    folder.mkdir(parents=True, exist_ok=True)
    nama = f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}{_UKURAN[tipe]}"
    (folder / nama).write_bytes(data)

    r = RiwayatDeteksi(kasir_id=kasir.id, foto=f"/uploads/deteksi/{nama}", mode=detektor.mode,
                       hasil_deteksi=mentah, waktu_proses_ms=ms)
    db.add(r)
    db.commit()
    return {"riwayat_id": r.id, "mode": detektor.mode, "foto": f"/api/deteksi/{r.id}/foto", "lebar": lebar, "tinggi": tinggi,
            "waktu_proses_ms": ms, "kotak": kotak, "item": item, "perlu_tinjau": perlu_tinjau,
            "kelas_tak_dikenal": sorted(set(tak_dikenal))}
