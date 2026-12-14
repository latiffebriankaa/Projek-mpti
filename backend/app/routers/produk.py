from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import hanya_admin, pengguna_aktif
from ..models import Pengguna, Produk
from ..schemas import ProdukIn, ProdukUbah
from ..services import log, reservasi
from ..services.stok import ubah_stok

router = APIRouter(prefix="/api/produk", tags=["produk"])


def ser(p: Produk, tertahan: int = 0) -> dict:
    return {"id": p.id, "nama": p.nama, "nama_kelas": p.nama_kelas, "kategori": p.kategori, "harga": p.harga,
            "stok": p.stok, "tertahan": tertahan, "tersedia": max(p.stok - tertahan, 0),
            "stok_minimum": p.stok_minimum, "aktif": p.aktif, "menipis": p.stok <= p.stok_minimum}


@router.get("")
def daftar(semua: bool = False, u: Pengguna = Depends(pengguna_aktif), db: Session = Depends(get_db)):
    q = select(Produk).order_by(Produk.kategori, Produk.nama)
    if not (semua and u.peran == "admin"):
        q = q.where(Produk.aktif.is_(True))
    tahan = reservasi.peta_tertahan(db)
    return [ser(p, tahan.get(p.id, 0)) for p in db.scalars(q)]


@router.post("", status_code=201)
def tambah(data: ProdukIn, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    p = Produk(**data.model_dump(exclude={"stok"}), stok=0)
    db.add(p)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Nama kelas sudah dipakai produk lain")
    if data.stok > 0:
        ubah_stok(db, p, "masuk", data.stok, u.id, catatan="Stok awal")
    log.catat(db, u.id, "tambah", "produk", p.id, {"nama": p.nama})
    db.commit()
    return ser(p)


@router.patch("/{pid}")
def ubah(pid: int, data: ProdukUbah, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    p = db.get(Produk, pid)
    if not p:
        raise HTTPException(404, "Produk tidak ditemukan")
    perubahan = data.model_dump(exclude_unset=True)
    for k, v in perubahan.items():
        setattr(p, k, v)
    log.catat(db, u.id, "ubah", "produk", p.id, perubahan)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Nama kelas sudah dipakai produk lain")
    return ser(p)


@router.delete("/{pid}")
def nonaktifkan(pid: int, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    p = db.get(Produk, pid)
    if not p:
        raise HTTPException(404, "Produk tidak ditemukan")
    p.aktif = False
    log.catat(db, u.id, "nonaktif", "produk", p.id)
    db.commit()
    return ser(p)
