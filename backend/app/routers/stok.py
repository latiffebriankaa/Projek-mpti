from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import hanya_admin, pengguna_aktif
from ..models import PergerakanStok, Pengguna, Produk
from ..schemas import PenyesuaianIn, StokMasukIn
from ..services import log
from ..services.stok import ubah_stok

router = APIRouter(prefix="/api/stok", tags=["stok"])


def _produk(db, pid):
    p = db.get(Produk, pid)
    if not p:
        raise HTTPException(404, "Produk tidak ditemukan")
    return p


@router.post("/masuk", status_code=201)
def masuk(data: StokMasukIn, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    p = _produk(db, data.produk_id)
    ubah_stok(db, p, "masuk", data.jumlah, u.id, catatan=data.catatan)
    log.catat(db, u.id, "stok_masuk", "produk", p.id, {"jumlah": data.jumlah})
    db.commit()
    return {"produk_id": p.id, "stok": p.stok}


@router.post("/penyesuaian", status_code=201)
def penyesuaian(data: PenyesuaianIn, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    p = _produk(db, data.produk_id)
    selisih = data.stok_baru - p.stok
    ubah_stok(db, p, "penyesuaian", selisih, u.id, catatan=data.catatan)
    log.catat(db, u.id, "penyesuaian", "produk", p.id, {"selisih": selisih})
    db.commit()
    return {"produk_id": p.id, "stok": p.stok}


@router.get("/riwayat")
def riwayat(produk_id: int | None = None, limit: int = 100, u: Pengguna = Depends(pengguna_aktif),
            db: Session = Depends(get_db)):
    q = select(PergerakanStok).order_by(PergerakanStok.id.desc()).limit(min(limit, 500))
    if produk_id:
        q = q.where(PergerakanStok.produk_id == produk_id)
    return [{"id": g.id, "waktu": g.waktu.isoformat(timespec="seconds"), "produk": g.produk.nama,
             "produk_id": g.produk_id, "jenis": g.jenis, "jumlah": g.jumlah, "stok_setelah": g.stok_setelah,
             "referensi": g.referensi, "catatan": g.catatan,
             "oleh": g.pengguna.nama if g.pengguna else None} for g in db.scalars(q)]
