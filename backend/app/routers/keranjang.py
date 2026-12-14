from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import pengguna_aktif
from ..models import Pengguna
from ..schemas import SinkronIn
from ..services import reservasi

router = APIRouter(prefix="/api/keranjang", tags=["keranjang"])


@router.post("/sinkron")
def sinkron(data: SinkronIn, u: Pengguna = Depends(pengguna_aktif), db: Session = Depends(get_db)):
    """Tahan stok untuk isi keranjang saat ini (menggantikan tahanan sebelumnya milik sesi yang sama)."""
    return {"item": reservasi.sinkron(db, u, data.sesi, data.item)}


@router.delete("/{sesi}")
def lepas(sesi: str, u: Pengguna = Depends(pengguna_aktif), db: Session = Depends(get_db)):
    """Lepas semua stok tertahan milik sesi ini (keranjang dibatalkan atau ditinggalkan)."""
    return {"dilepas": reservasi.lepas(db, sesi, u.id)}
