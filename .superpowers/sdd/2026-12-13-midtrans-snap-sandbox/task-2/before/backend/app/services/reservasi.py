"""Stok tertahan: keranjang dan pembayaran pending mengurangi stok tersedia untuk keranjang lain.

Stok di tabel produk tidak berubah di sini. Pengurangan tetap terjadi saat transaksi dibayar
(services/transaksi.py); pembayaran pending tetap menahan stok sampai provider diverifikasi.
"""
from collections import defaultdict
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import delete, func, or_, select

from .. import config
from ..models import Produk, ReservasiStok
from ..models.entities import sekarang


def _batas():
    return sekarang() - timedelta(minutes=config.TAHAN_MENIT)


def bersihkan(db) -> None:
    # shortcut: expired payment holds remain until Task 3 provider verification; add verified status lookup before releasing them.
    db.execute(delete(ReservasiStok).where(
        ReservasiStok.transaksi_id.is_(None),
        ReservasiStok.diperbarui < _batas(),
    ))


def peta_tertahan(db, kecuali_sesi: str | None = None) -> dict[int, int]:
    q = (select(ReservasiStok.produk_id, func.sum(ReservasiStok.jumlah))
         .where(or_(ReservasiStok.transaksi_id.is_not(None), ReservasiStok.diperbarui >= _batas()))
         .group_by(ReservasiStok.produk_id))
    if kecuali_sesi:
        q = q.where(or_(ReservasiStok.transaksi_id.is_not(None), ReservasiStok.sesi != kecuali_sesi))
    return {pid: int(n) for pid, n in db.execute(q).all()}


def sinkron(db, kasir, sesi: str, item) -> list[dict]:
    """Ganti seluruh tahanan milik sesi ini dengan isi keranjang terbaru.

    Mengembalikan, per produk: jumlah yang diminta, jumlah yang berhasil ditahan, dan sisa stok untuk
    keranjang lain. Jumlah yang ditahan dibatasi oleh stok yang belum dipegang keranjang lain.
    """
    bersihkan(db)
    milik_pembayaran = db.scalars(select(ReservasiStok).where(
        ReservasiStok.sesi == sesi,
        ReservasiStok.transaksi_id.is_not(None),
    )).first()
    if milik_pembayaran:
        raise HTTPException(409, "Sesi keranjang ini sudah dipakai pembayaran")
    milik_orang = db.scalars(select(ReservasiStok).where(ReservasiStok.sesi == sesi, ReservasiStok.kasir_id != kasir.id)).first()
    if milik_orang:
        raise HTTPException(409, "Sesi keranjang ini dipakai pengguna lain")
    db.execute(delete(ReservasiStok).where(
        ReservasiStok.sesi == sesi,
        ReservasiStok.transaksi_id.is_(None),
    ))

    gabung = defaultdict(int)
    for it in item:
        gabung[it.produk_id] += it.jumlah
    lain = peta_tertahan(db, kecuali_sesi=sesi)

    hasil = []
    for pid, diminta in gabung.items():
        p = db.get(Produk, pid)
        if not p or not p.aktif:
            hasil.append({"produk_id": pid, "diminta": diminta, "ditahan": 0, "sisa": 0, "tersedia": False})
            continue
        bisa = max(p.stok - lain.get(pid, 0), 0)
        ditahan = min(diminta, bisa)
        if ditahan > 0:
            db.add(ReservasiStok(sesi=sesi, produk_id=pid, jumlah=ditahan, kasir_id=kasir.id, diperbarui=sekarang()))
        hasil.append({"produk_id": pid, "diminta": diminta, "ditahan": ditahan, "sisa": bisa - ditahan, "tersedia": True})
    db.commit()
    return hasil


def lepas(db, sesi: str, kasir_id: int | None = None) -> int:
    q = delete(ReservasiStok).where(ReservasiStok.sesi == sesi, ReservasiStok.transaksi_id.is_(None))
    if kasir_id is not None:
        q = q.where(ReservasiStok.kasir_id == kasir_id)
    n = db.execute(q).rowcount
    db.commit()
    return n


def lepas_tanpa_commit(db, sesi: str) -> None:
    db.execute(delete(ReservasiStok).where(
        ReservasiStok.sesi == sesi,
        ReservasiStok.transaksi_id.is_(None),
    ))
