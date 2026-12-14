import csv
import io
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import hanya_admin
from ..models import Pengguna, Transaksi
from ..services import laporan as svc

router = APIRouter(prefix="/api/laporan", tags=["laporan"])


def _rentang(dari, sampai):
    sampai = sampai or date.today()
    dari = dari or sampai - timedelta(days=6)
    if dari > sampai:
        raise HTTPException(400, "Tanggal awal tidak boleh setelah tanggal akhir")
    if (sampai - dari).days > 366:
        raise HTTPException(400, "Rentang laporan maksimal 1 tahun")
    return dari, sampai


@router.get("/ringkasan")
def ringkasan(dari: date | None = None, sampai: date | None = None, u: Pengguna = Depends(hanya_admin),
              db: Session = Depends(get_db)):
    return svc.ringkasan(db, *_rentang(dari, sampai))


@router.get("/ekspor.csv")
def ekspor(dari: date | None = None, sampai: date | None = None, u: Pengguna = Depends(hanya_admin),
           db: Session = Depends(get_db)):
    from datetime import datetime
    dari, sampai = _rentang(dari, sampai)
    a = datetime.combine(dari, datetime.min.time())
    b = datetime.combine(sampai + timedelta(days=1), datetime.min.time())
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["id", "waktu", "kasir", "status", "metode", "total", "item"])
    for t in db.scalars(select(Transaksi).where(Transaksi.waktu >= a, Transaksi.waktu < b).order_by(Transaksi.id)):
        w.writerow([t.id, t.waktu.isoformat(timespec="seconds"), t.kasir.nama, t.status, t.metode_bayar, t.total,
                    "; ".join(f"{d.produk.nama} x{d.jumlah}" for d in t.detail)])
    return Response(out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="penjualan_{dari}_{sampai}.csv"'})
