from fastapi import APIRouter, Depends

from .. import config
from ..deps import pengguna_aktif
from ..models import Pengguna

router = APIRouter(prefix="/api/model", tags=["model"])


@router.get("/status")
def status(u: Pengguna = Depends(pengguna_aktif)):
    return {"mode": config.DETEKSI_MODE, "model_ada": config.MODEL_PATH.exists(),
            "ambang_terima": config.AMBANG_TERIMA, "ambang_ragu": config.AMBANG_RAGU}
