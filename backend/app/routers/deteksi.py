from pathlib import Path, PurePosixPath

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..deps import hanya_admin, pengguna_aktif
from ..models import Pengguna, Produk, RiwayatDeteksi
from ..schemas import KoreksiDeteksiIn, TandaiIn
from ..services import deteksi as svc, log

router = APIRouter(prefix="/api/deteksi", tags=["deteksi"])


@router.post("")
async def deteksi(foto: UploadFile = File(...), simpan: bool = True, u: Pengguna = Depends(pengguna_aktif), db: Session = Depends(get_db)):
    data = await foto.read(config.MAKS_UKURAN_FOTO + 1)
    return svc.proses(db, u, data, foto.content_type or "", simpan)


@router.get("/riwayat")
def riwayat(limit: int = 50, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    baris = db.scalars(select(RiwayatDeteksi).order_by(RiwayatDeteksi.id.desc()).limit(min(limit, 200))).all()
    return [{"id": r.id, "waktu": r.waktu.isoformat(timespec="seconds"), "foto": f"/api/deteksi/{r.id}/foto", "mode": r.mode,
             "jumlah_kotak": len(r.hasil_deteksi or []), "transaksi_id": r.transaksi_id,
             "waktu_proses_ms": r.waktu_proses_ms, "dipakai_latih": r.dipakai_latih,
             "dikoreksi": r.hasil_akhir is not None, "hasil_akhir": r.hasil_akhir} for r in baris]


@router.get("/{rid}/foto")
def foto_deteksi(rid: int, u: Pengguna = Depends(pengguna_aktif), db: Session = Depends(get_db)):
    riwayat = db.get(RiwayatDeteksi, rid)
    if not riwayat or (u.peran != "admin" and riwayat.kasir_id != u.id):
        raise HTTPException(404, "Riwayat deteksi tidak ditemukan")

    lokasi = PurePosixPath(riwayat.foto)
    if lokasi.parent != PurePosixPath("/uploads/deteksi") or lokasi.name in ("", ".", ".."):
        raise HTTPException(404, "Foto deteksi tidak ditemukan")
    path = config.UPLOAD_DIR / "deteksi" / lokasi.name
    if not path.is_file():
        raise HTTPException(404, "Foto deteksi tidak ditemukan")
    return FileResponse(path)


@router.patch("/{rid}/tandai")
def tandai(rid: int, data: TandaiIn, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    r = db.get(RiwayatDeteksi, rid)
    if not r:
        raise HTTPException(404, "Riwayat deteksi tidak ditemukan")
    r.dipakai_latih = data.dipakai_latih
    db.commit()
    return {"id": r.id, "dipakai_latih": r.dipakai_latih}


@router.patch("/{rid}/koreksi")
def koreksi(rid: int, data: KoreksiDeteksiIn, u: Pengguna = Depends(pengguna_aktif),
            db: Session = Depends(get_db)):
    r = db.get(RiwayatDeteksi, rid)
    if not r or (u.peran != "admin" and r.kasir_id != u.id):
        raise HTTPException(404, "Riwayat deteksi tidak ditemukan")

    gabung: dict[int, int] = {}
    for item in data.item:
        gabung[item.produk_id] = gabung.get(item.produk_id, 0) + item.jumlah

    hasil = []
    for produk_id, jumlah in gabung.items():
        produk = db.get(Produk, produk_id)
        if not produk or not produk.aktif:
            raise HTTPException(404, f"Produk dengan id {produk_id} tidak ditemukan atau nonaktif")
        hasil.append({"produk_id": produk.id, "nama_kelas": produk.nama_kelas, "jumlah": jumlah})

    r.hasil_akhir = hasil
    r.dipakai_latih = True
    log.catat(db, u.id, "koreksi", "deteksi", r.id, {"jumlah_produk": len(hasil)})
    db.commit()
    return {"id": r.id, "hasil_akhir": r.hasil_akhir, "dipakai_latih": r.dipakai_latih}
