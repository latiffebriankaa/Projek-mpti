from collections import OrderedDict
from datetime import timedelta
from decimal import Decimal
import hashlib
import logging
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError

from .. import config
from ..models import DetailTransaksi, IdempotensiTransaksi, Pembayaran, Produk, ReservasiStok, RiwayatDeteksi, Transaksi
from ..models.entities import sekarang
from . import log, pembayaran_midtrans, reservasi
from .stok import ubah_stok

logger = logging.getLogger(__name__)


class StatusProviderTidakCocok(RuntimeError):
    pass


class StatusProviderPerluDiverifikasi(RuntimeError):
    pass


def serialisasi(t: Transaksi) -> dict:
    pembayaran = t.pembayaran
    return {
        "id": t.id, "waktu": t.waktu.isoformat(timespec="seconds"),
        "kasir": t.kasir.nama if t.kasir else None, "kasir_id": t.kasir_id,
        "subtotal": t.subtotal, "diskon": t.diskon, "total": t.total,
        "metode_bayar": t.metode_bayar, "uang_diterima": t.uang_diterima, "kembalian": t.kembalian,
        "status": t.status, "alasan_batal": t.alasan_batal,
        "waktu_batal": t.waktu_batal.isoformat(timespec="seconds") if t.waktu_batal else None,
        "pembayaran": ({
            "id": pembayaran.id,
            "provider_order_id": pembayaran.provider_order_id,
            "jumlah": pembayaran.jumlah,
            "status": pembayaran.status,
            "kedaluwarsa_pada": pembayaran.kedaluwarsa_pada.isoformat(timespec="seconds"),
            "jenis_pembayaran": pembayaran.jenis_pembayaran,
            "provider_transaksi_id": pembayaran.provider_transaksi_id,
            "berhasil_pada": pembayaran.berhasil_pada.isoformat(timespec="seconds") if pembayaran.berhasil_pada else None,
            "refund": ({
                "id": pembayaran.refund.id,
                "provider_refund_id": pembayaran.refund.provider_refund_id,
                "jumlah": pembayaran.refund.jumlah,
                "status": pembayaran.refund.status,
                "selesai_pada": pembayaran.refund.selesai_pada.isoformat(timespec="seconds")
                if pembayaran.refund.selesai_pada else None,
            } if pembayaran.refund else None),
        } if pembayaran else None),
        "item": [{"produk_id": d.produk_id, "nama": d.produk.nama, "jumlah": d.jumlah,
                  "harga_satuan": d.harga_satuan, "subtotal": d.subtotal, "sumber": d.sumber}
                 for d in t.detail],
    }


def _hash_permintaan(data) -> str:
    payload = data.model_dump_json(exclude_none=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def terapkan_status_midtrans(
    db,
    order_id: str,
    status: pembayaran_midtrans.ProviderStatus,
    provider_verified: bool = False,
) -> Pembayaran:
    try:
        pembayaran = db.scalar(
            select(Pembayaran)
            .where(Pembayaran.provider_order_id == order_id)
            .with_for_update()
        )
        if not pembayaran:
            raise LookupError("Pembayaran tidak ditemukan")
        if (
            status.order_id != order_id
            or status.gross_amount is None
            or status.gross_amount != Decimal(pembayaran.jumlah)
        ):
            raise StatusProviderTidakCocok("Status provider tidak cocok dengan pembayaran tersimpan")
        if status.status not in ("menunggu", "berhasil", "gagal", "kedaluwarsa"):
            raise StatusProviderTidakCocok("Status provider tidak dikenal")

        transaksi = db.scalar(
            select(Transaksi)
            .where(Transaksi.id == pembayaran.transaksi_id)
            .with_for_update()
        )
        if not transaksi:
            raise LookupError("Transaksi pembayaran tidak ditemukan")
        if (
            pembayaran.status in ("gagal", "kedaluwarsa")
            and status.status == "berhasil"
            and not provider_verified
        ):
            raise StatusProviderPerluDiverifikasi("Status terminal berubah saat notifikasi diproses")
        if pembayaran.status == "berhasil" or (
            pembayaran.status in ("gagal", "kedaluwarsa") and status.status != "berhasil"
        ):
            db.commit()
            return pembayaran

        if status.payment_type:
            pembayaran.jenis_pembayaran = status.payment_type
        if status.provider_transaction_id:
            pembayaran.provider_transaksi_id = status.provider_transaction_id

        if status.status == "berhasil":
            produk_ids = sorted({detail.produk_id for detail in transaksi.detail})
            produk = {
                item.id: item
                for item in db.scalars(
                    select(Produk)
                    .where(Produk.id.in_(produk_ids))
                    .order_by(Produk.id)
                    .with_for_update()
                )
            }
            for detail in transaksi.detail:
                ubah_stok(
                    db,
                    produk[detail.produk_id],
                    "penjualan",
                    -detail.jumlah,
                    transaksi.kasir_id,
                    referensi=f"TRX-{transaksi.id}",
                )
            pembayaran.status = "berhasil"
            pembayaran.berhasil_pada = sekarang()
            transaksi.status = "selesai"
            db.execute(delete(ReservasiStok).where(ReservasiStok.transaksi_id == transaksi.id))
        elif status.status in ("gagal", "kedaluwarsa"):
            pembayaran.status = status.status
            transaksi.status = "batal"
            transaksi.alasan_batal = f"Pembayaran Midtrans {status.status}"
            transaksi.waktu_batal = sekarang()
            db.execute(delete(ReservasiStok).where(ReservasiStok.transaksi_id == transaksi.id))

        db.commit()
        return pembayaran
    except Exception:
        db.rollback()
        raise


def rekonsiliasi_pembayaran(db, pembayaran: Pembayaran) -> Pembayaran:
    if pembayaran.status != "menunggu":
        return pembayaran
    order_id = pembayaran.provider_order_id
    db.rollback()
    try:
        status = pembayaran_midtrans.ambil_status(order_id)
        return terapkan_status_midtrans(db, order_id, status, provider_verified=True)
    except (pembayaran_midtrans.MidtransConfigurationError, pembayaran_midtrans.MidtransProviderError,
            StatusProviderTidakCocok, LookupError):
        db.rollback()
        raise


def rekonsiliasi_pembayaran_kedaluwarsa(db) -> None:
    ids = list(db.scalars(
        select(Pembayaran.id).where(
            Pembayaran.status == "menunggu",
            or_(
                Pembayaran.snap_session_status.in_(("meminta", "perlu_verifikasi")),
                Pembayaran.kedaluwarsa_pada <= sekarang(),
            ),
        )
    ))
    db.rollback()
    for payment_id in ids:
        pembayaran = db.get(Pembayaran, payment_id)
        if not pembayaran:
            continue
        try:
            rekonsiliasi_pembayaran(db, pembayaran)
        except (pembayaran_midtrans.MidtransConfigurationError, pembayaran_midtrans.MidtransProviderError,
                StatusProviderTidakCocok, LookupError) as exc:
            logger.warning(
                "Midtrans reconciliation skipped for payment %s (%s)",
                payment_id,
                type(exc).__name__,
            )


def buat(db, kasir, data, idempotency_key: str | None = None) -> Transaksi:
    permintaan_hash = _hash_permintaan(data)
    idempotensi = db.get(IdempotensiTransaksi, (idempotency_key, kasir.id)) if idempotency_key else None
    if idempotensi:
        if idempotensi.permintaan_hash != permintaan_hash:
            raise HTTPException(409, "Idempotency-Key sudah digunakan untuk permintaan berbeda")
        transaction_id = idempotensi.transaksi_id
        transaksi_tersimpan = db.get(Transaksi, transaction_id)
        pembayaran = transaksi_tersimpan.pembayaran
        if pembayaran and pembayaran.status == "menunggu" and (
            pembayaran.snap_session_status in ("meminta", "perlu_verifikasi")
            or pembayaran.kedaluwarsa_pada <= sekarang()
        ):
            payment_id = pembayaran.id
            try:
                rekonsiliasi_pembayaran(db, pembayaran)
            except (pembayaran_midtrans.MidtransConfigurationError,
                    pembayaran_midtrans.MidtransProviderError, StatusProviderTidakCocok,
                    StatusProviderPerluDiverifikasi, LookupError) as exc:
                logger.warning(
                    "Midtrans reconciliation skipped for payment %s (%s)",
                    payment_id,
                    type(exc).__name__,
                )
        return db.get(Transaksi, transaction_id)

    rekonsiliasi_pembayaran_kedaluwarsa(db)

    # Gabungkan item dengan produk yang sama
    gabung: "OrderedDict[int, dict]" = OrderedDict()
    for it in data.item:
        if it.produk_id in gabung:
            gabung[it.produk_id]["jumlah"] += it.jumlah
        else:
            gabung[it.produk_id] = {"jumlah": it.jumlah, "sumber": it.sumber}

    try:
        reservasi.bersihkan(db)
        produk_terkunci = {
            pid: db.scalar(select(Produk).where(Produk.id == pid).with_for_update())
            for pid in sorted(gabung)
        }
        lain = reservasi.peta_tertahan(db, kecuali_sesi=data.sesi)
        total = 0
        baris = []
        for pid, v in gabung.items():
            p = produk_terkunci[pid]
            if not p or not p.aktif:
                raise HTTPException(404, f"Produk dengan id {pid} tidak ditemukan atau nonaktif")
            tahan_lain = lain.get(pid, 0)
            tersedia = p.stok - tahan_lain
            if v["jumlah"] > tersedia and tahan_lain:
                raise HTTPException(409, f"Stok {p.nama} sedang ditahan keranjang lain (tersedia {max(p.stok - tahan_lain, 0)})")
            if v["jumlah"] > tersedia:
                raise HTTPException(409, f"Stok {p.nama} tidak cukup (tersisa {max(tersedia, 0)})")
            sub = p.harga * v["jumlah"]
            total += sub
            baris.append((p, v, sub))

        if data.metode_bayar == "midtrans_snap" and total < 1:
            raise HTTPException(400, "Jumlah pembayaran Snap harus lebih besar dari nol")

        if data.metode_bayar == "tunai":
            if data.uang_diterima is None or data.uang_diterima < total:
                raise HTTPException(400, "Uang yang diterima kurang dari total belanja")
            diterima, kembali = data.uang_diterima, data.uang_diterima - total
        else:
            diterima, kembali = total, 0

        t = Transaksi(kasir_id=kasir.id, subtotal=total, diskon=0, total=total,
                      metode_bayar=data.metode_bayar, uang_diterima=diterima, kembalian=kembali,
                      status="menunggu_pembayaran" if data.metode_bayar == "midtrans_snap" else "selesai")
        db.add(t)
        db.flush()
        if idempotency_key:
            db.add(IdempotensiTransaksi(
                kunci=idempotency_key,
                pengguna_id=kasir.id,
                transaksi_id=t.id,
                permintaan_hash=permintaan_hash,
            ))
        for p, v, sub in baris:
            db.add(DetailTransaksi(transaksi_id=t.id, produk_id=p.id, jumlah=v["jumlah"],
                                   harga_satuan=p.harga, subtotal=sub, sumber=v["sumber"]))
        if data.metode_bayar == "midtrans_snap":
            dibuat = sekarang()
            pembayaran = Pembayaran(
                transaksi_id=t.id,
                provider_order_id=f"KV-{t.id}-{uuid4().hex}",
                jumlah=total,
                status="menunggu",
                kedaluwarsa_pada=dibuat + timedelta(minutes=config.MIDTRANS_SNAP_EXPIRY_MINUTES),
                dibuat_pada=dibuat,
                diperbarui_pada=dibuat,
            )
            db.add(pembayaran)
            for p, v, _ in baris:
                db.add(ReservasiStok(
                    sesi=f"pembayaran-{t.id}",
                    transaksi_id=t.id,
                    produk_id=p.id,
                    jumlah=v["jumlah"],
                    kasir_id=kasir.id,
                    diperbarui=dibuat,
                ))
        else:
            for p, v, _ in baris:
                ubah_stok(db, p, "penjualan", -v["jumlah"], kasir.id, referensi=f"TRX-{t.id}")
        if data.riwayat_deteksi_id:
            r = db.get(RiwayatDeteksi, data.riwayat_deteksi_id)
            if r and r.transaksi_id is None:
                r.transaksi_id = t.id
                r.hasil_akhir = [{"produk_id": p.id, "nama_kelas": p.nama_kelas, "jumlah": v["jumlah"]}
                                 for p, v, _ in baris]
        if data.sesi:
            reservasi.lepas_tanpa_commit(db, data.sesi)
        log.catat(db, kasir.id, "buat", "transaksi", t.id, {"total": total})
        db.commit()
    except IntegrityError:
        db.rollback()
        if idempotency_key:
            idempotensi = db.get(IdempotensiTransaksi, (idempotency_key, kasir.id))
            if idempotensi and idempotensi.permintaan_hash == permintaan_hash:
                return db.get(Transaksi, idempotensi.transaksi_id)
        raise
    except Exception:
        db.rollback()
        raise
    db.refresh(t)
    return t


def batalkan(db, pengguna, trx_id: int, alasan: str) -> Transaksi:
    t = db.get(Transaksi, trx_id)
    if not t:
        raise HTTPException(404, "Transaksi tidak ditemukan")
    if t.status == "batal":
        raise HTTPException(409, "Transaksi sudah dibatalkan")
    if t.status == "menunggu_pembayaran":
        raise HTTPException(409, "Status pembayaran harus diverifikasi sebelum transaksi dibatalkan")
    try:
        for d in t.detail:
            ubah_stok(db, d.produk, "pembatalan", d.jumlah, pengguna.id, referensi=f"TRX-{t.id}")
        t.status = "batal"
        t.alasan_batal = alasan
        t.dibatalkan_oleh = pengguna.id
        t.waktu_batal = sekarang()
        log.catat(db, pengguna.id, "batal", "transaksi", t.id, {"alasan": alasan})
        db.commit()
    except Exception:
        db.rollback()
        raise
    return t
