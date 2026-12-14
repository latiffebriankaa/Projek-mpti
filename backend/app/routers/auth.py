from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import pengguna_aktif
from ..models import Pengguna
from ..schemas import LoginIn
from ..services import log
from ..services.security import buat_token, cek_sandi

router = APIRouter(prefix="/api/auth", tags=["auth"])


def info(u: Pengguna) -> dict:
    return {"id": u.id, "nama": u.nama, "nama_pengguna": u.nama_pengguna, "peran": u.peran, "aktif": u.aktif}


@router.post("/login")
def login(data: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(Pengguna).where(Pengguna.nama_pengguna == data.nama_pengguna))
    if not u or not u.aktif or not cek_sandi(data.kata_sandi, u.kata_sandi_hash):
        raise HTTPException(401, "Nama pengguna atau kata sandi salah")
    log.catat(db, u.id, "login", "pengguna", u.id)
    db.commit()
    return {"token": buat_token(u.id), "pengguna": info(u)}


@router.get("/saya")
def saya(u: Pengguna = Depends(pengguna_aktif)):
    return info(u)
