from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import hanya_admin
from ..models import Pengguna
from ..schemas import PenggunaIn, PenggunaUbah
from ..services import log
from ..services.security import hash_sandi
from .auth import info

router = APIRouter(prefix="/api/pengguna", tags=["pengguna"])


@router.get("")
def daftar(u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    return [info(p) for p in db.scalars(select(Pengguna).order_by(Pengguna.id))]


@router.post("", status_code=201)
def tambah(data: PenggunaIn, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    p = Pengguna(nama=data.nama, nama_pengguna=data.nama_pengguna, peran=data.peran,
                 kata_sandi_hash=hash_sandi(data.kata_sandi))
    db.add(p)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Nama pengguna sudah dipakai")
    log.catat(db, u.id, "tambah", "pengguna", p.id)
    db.commit()
    return info(p)


@router.patch("/{pid}")
def ubah(pid: int, data: PenggunaUbah, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    p = db.get(Pengguna, pid)
    if not p:
        raise HTTPException(404, "Pengguna tidak ditemukan")
    if p.id == u.id and (data.aktif is False or (data.peran and data.peran != "admin")):
        raise HTTPException(409, "Anda tidak dapat menonaktifkan atau menurunkan peran akun Anda sendiri")
    if data.nama is not None:
        p.nama = data.nama
    if data.peran is not None:
        p.peran = data.peran
    if data.aktif is not None:
        p.aktif = data.aktif
    if data.kata_sandi:
        p.kata_sandi_hash = hash_sandi(data.kata_sandi)
    log.catat(db, u.id, "ubah", "pengguna", p.id)
    db.commit()
    return info(p)
