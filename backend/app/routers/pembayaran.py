import hashlib
import hmac
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..database import get_db
from ..deps import pengguna_aktif
from ..models import Pembayaran, Pengguna, Transaksi
from ..services import pembayaran_midtrans
from ..services import transaksi as svc

router = APIRouter(prefix="/api/pembayaran", tags=["pembayaran"])


class NotifikasiMidtrans(BaseModel):
    order_id: str
    status_code: str
    gross_amount: str
    signature_key: str
    transaction_status: str
    payment_type: str | None = None
    transaction_id: str | None = None
    fraud_status: str | None = None


def _status_provider(order_id: str) -> pembayaran_midtrans.ProviderStatus:
    try:
        return pembayaran_midtrans.ambil_status(order_id)
    except (pembayaran_midtrans.MidtransConfigurationError, pembayaran_midtrans.MidtransProviderError) as exc:
        raise HTTPException(503, "Status pembayaran belum dapat diverifikasi. Coba lagi.") from exc


@router.post("/midtrans/notifikasi")
def notifikasi(data: NotifikasiMidtrans, db: Session = Depends(get_db)):
    server_key = config.MIDTRANS_SERVER_KEY
    if not server_key:
        raise HTTPException(503, "Verifikasi pembayaran Midtrans belum dikonfigurasi")
    signature = hashlib.sha512(
        f"{data.order_id}{data.status_code}{data.gross_amount}{server_key}".encode()
    ).hexdigest()
    if len(data.signature_key) != 128 or not hmac.compare_digest(
        signature.encode("ascii"), data.signature_key.encode("utf-8")
    ):
        raise HTTPException(401, "Signature notifikasi Midtrans tidak valid")

    try:
        amount = Decimal(data.gross_amount)
    except InvalidOperation as exc:
        raise HTTPException(422, "gross_amount notifikasi tidak valid") from exc
    if not amount.is_finite() or amount < 0:
        raise HTTPException(422, "gross_amount notifikasi tidak valid")

    payment = db.scalar(
        select(Pembayaran).where(Pembayaran.provider_order_id == data.order_id)
    )
    if not payment:
        raise HTTPException(404, "Pembayaran tidak ditemukan")
    if amount != Decimal(payment.jumlah):
        raise HTTPException(409, "Jumlah notifikasi tidak cocok dengan pembayaran")

    status = pembayaran_midtrans.normalisasi_status(data.model_dump(), is_notification=True)
    current_status = payment.status
    if current_status == "berhasil" and status.status != "berhasil":
        db.rollback()
        return {"status": "ok"}

    status_sukses_tidak_konsisten = data.transaction_status in ("settlement", "capture") and (
        data.status_code != "200"
        or (data.fraud_status is not None and data.fraud_status != "accept")
    )
    cek_status_terkini = (
        status.status in ("berhasil", "gagal", "kedaluwarsa")
        or status.refund_status is not None
        or status_sukses_tidak_konsisten
        or (current_status in ("gagal", "kedaluwarsa") and status.status != current_status)
    )
    db.rollback()
    provider_verified = False
    if cek_status_terkini:
        status = _status_provider(data.order_id)
        provider_verified = True
        if status.status == "berhasil" and status.refund_status is None:
            provider_verified = False
    try:
        svc.terapkan_status_midtrans(
            db, data.order_id, status, provider_verified=provider_verified
        )
    except svc.StatusProviderPerluDiverifikasi:
        status = _status_provider(data.order_id)
        try:
            svc.terapkan_status_midtrans(
                db, data.order_id, status, provider_verified=True
            )
        except svc.StatusProviderTidakCocok as exc:
            raise HTTPException(503, "Status pembayaran belum dapat diverifikasi. Coba lagi.") from exc
        except LookupError as exc:
            raise HTTPException(404, "Pembayaran tidak ditemukan") from exc
    except svc.StatusProviderTidakCocok as exc:
        raise HTTPException(503, "Status pembayaran belum dapat diverifikasi. Coba lagi.") from exc
    except LookupError as exc:
        raise HTTPException(404, "Pembayaran tidak ditemukan") from exc
    return {"status": "ok"}


@router.get("/{transaksi_id}/status")
def status_pembayaran(
    transaksi_id: int,
    u: Pengguna = Depends(pengguna_aktif),
    db: Session = Depends(get_db),
):
    transaksi = db.get(Transaksi, transaksi_id)
    if not transaksi or (u.peran != "admin" and transaksi.kasir_id != u.id):
        raise HTTPException(404, "Transaksi tidak ditemukan")
    pembayaran = db.scalar(
        select(Pembayaran).where(Pembayaran.transaksi_id == transaksi_id)
    )
    if not pembayaran:
        raise HTTPException(404, "Pembayaran tidak ditemukan")
    if pembayaran.status == "menunggu" or (pembayaran.refund and pembayaran.refund.status == "menunggu"):
        try:
            pembayaran = svc.rekonsiliasi_pembayaran(db, pembayaran)
        except (
            pembayaran_midtrans.MidtransConfigurationError,
            pembayaran_midtrans.MidtransProviderError,
            svc.StatusProviderTidakCocok,
        ) as exc:
            raise HTTPException(503, "Status pembayaran belum dapat diverifikasi. Coba lagi.") from exc
        except LookupError as exc:
            raise HTTPException(404, "Pembayaran tidak ditemukan") from exc
    transaksi = db.get(Transaksi, transaksi_id)
    return {
        "id": transaksi.id,
        "status": transaksi.status,
        "payment_status": pembayaran.status,
    }
