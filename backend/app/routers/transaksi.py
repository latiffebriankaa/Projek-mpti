from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import hanya_admin, pengguna_aktif
from ..models import Pembayaran, Pengguna, Transaksi
from ..schemas import BatalIn, RefundIn, RefundKonfirmasiIn, SnapCheckoutResponse, TransaksiIn
from ..services import pembayaran_midtrans
from ..services import transaksi as svc

router = APIRouter(prefix="/api/transaksi", tags=["transaksi"])


@router.post("", status_code=201)
def buat(data: TransaksiIn, idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
         u: Pengguna = Depends(pengguna_aktif), db: Session = Depends(get_db)):
    if idempotency_key is not None and (len(idempotency_key) < 8 or len(idempotency_key) > 64):
        raise HTTPException(400, "Idempotency-Key harus terdiri dari 8 sampai 64 karakter")
    transaksi = svc.buat(db, u, data, idempotency_key)
    if transaksi.metode_bayar != "midtrans_snap":
        return svc.serialisasi(transaksi)

    pembayaran = transaksi.pembayaran
    if not pembayaran:
        raise HTTPException(500, "Catatan pembayaran Snap tidak ditemukan")
    if not (pembayaran.snap_token and pembayaran.snap_redirect_url):
        if pembayaran.status != "menunggu" or transaksi.status != "menunggu_pembayaran":
            raise HTTPException(409, "Pembayaran Snap tidak lagi menunggu checkout")
        order_id, amount = pembayaran.provider_order_id, pembayaran.jumlah
        item_details = [
            {
                "id": str(detail.produk_id),
                "price": detail.harga_satuan,
                "quantity": detail.jumlah,
                "name": detail.produk.nama,
            }
            for detail in transaksi.detail
        ]
        claim = db.execute(
            update(Pembayaran)
            .where(
                Pembayaran.id == pembayaran.id,
                Pembayaran.snap_session_status.is_(None),
            )
            .values(snap_session_status="meminta")
        )
        db.commit()
        if claim.rowcount != 1:
            db.refresh(pembayaran)
            if not (pembayaran.snap_token and pembayaran.snap_redirect_url):
                raise HTTPException(
                    409,
                    "Checkout Snap sedang diproses atau perlu verifikasi; checkout ulang ditahan.",
                )
        else:
            try:
                session = pembayaran_midtrans.buat_snap(order_id, amount, item_details)
            except pembayaran_midtrans.MidtransConfigurationError as exc:
                pembayaran.snap_session_status = None
                db.commit()
                raise HTTPException(503, str(exc)) from exc
            except pembayaran_midtrans.MidtransProviderError as exc:
                pembayaran.snap_session_status = "perlu_verifikasi"
                db.commit()
                raise HTTPException(
                    502,
                    "Hasil checkout Midtrans belum dapat dipastikan; pembayaran tetap menunggu verifikasi.",
                ) from exc

            pembayaran.snap_token = session.token
            pembayaran.snap_redirect_url = session.redirect_url
            pembayaran.snap_session_status = "tersedia"
            db.commit()
            db.refresh(pembayaran)

    response = {
        **svc.serialisasi(transaksi),
        "payment_status": pembayaran.status,
        "token": pembayaran.snap_token,
        "redirect_url": pembayaran.snap_redirect_url,
    }
    return SnapCheckoutResponse(**response).model_dump()


@router.get("")
def daftar(dari: date | None = None, sampai: date | None = None, status: str | None = None, limit: int = 200,
           u: Pengguna = Depends(pengguna_aktif), db: Session = Depends(get_db)):
    q = select(Transaksi).order_by(Transaksi.id.desc()).limit(min(limit, 1000))
    if dari:
        q = q.where(Transaksi.waktu >= datetime.combine(dari, datetime.min.time()))
    if sampai:
        q = q.where(Transaksi.waktu < datetime.combine(sampai + timedelta(days=1), datetime.min.time()))
    if status in ("menunggu_pembayaran", "selesai", "batal"):
        q = q.where(Transaksi.status == status)
    if u.peran != "admin":
        q = q.where(Transaksi.kasir_id == u.id)
    return [svc.serialisasi(t) for t in db.scalars(q)]


@router.get("/{tid}")
def detail(tid: int, u: Pengguna = Depends(pengguna_aktif), db: Session = Depends(get_db)):
    t = db.get(Transaksi, tid)
    if not t or (u.peran != "admin" and t.kasir_id != u.id):
        raise HTTPException(404, "Transaksi tidak ditemukan")
    return svc.serialisasi(t)


@router.post("/{tid}/batal")
def batal(tid: int, data: BatalIn, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    return svc.serialisasi(svc.batalkan(db, u, tid, data.alasan))


@router.post("/{tid}/refund")
def minta_refund(tid: int, data: RefundIn, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)):
    return svc.serialisasi(svc.minta_refund_transaksi(db, u, tid, data))


@router.post("/{tid}/refund/konfirmasi")
def konfirmasi_refund(
    tid: int, data: RefundKonfirmasiIn, u: Pengguna = Depends(hanya_admin), db: Session = Depends(get_db)
):
    return svc.serialisasi(svc.konfirmasi_refund_manual(db, u, tid, data))
