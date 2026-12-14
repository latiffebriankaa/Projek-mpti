from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import Pengguna
from .services.security import baca_token


def pengguna_aktif(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> Pengguna:
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Belum masuk. Silakan login terlebih dahulu")
    uid = baca_token(authorization[7:])
    u = db.get(Pengguna, uid) if uid else None
    if not u or not u.aktif:
        raise HTTPException(401, "Sesi tidak valid atau sudah berakhir")
    return u


def hanya_admin(u: Pengguna = Depends(pengguna_aktif)) -> Pengguna:
    if u.peran != "admin":
        raise HTTPException(403, "Fitur ini hanya untuk admin")
    return u
