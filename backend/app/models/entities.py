"""Definisi tabel basis data (lihat bagian 7 dokumen Rincian Proyek).

Catatan: uang disimpan sebagai bilangan bulat dalam rupiah.
"""
from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


def sekarang() -> datetime:
    return datetime.now()


class Pengguna(Base):
    __tablename__ = "pengguna"

    id: Mapped[int] = mapped_column(primary_key=True)
    nama: Mapped[str] = mapped_column(String(100))
    nama_pengguna: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    kata_sandi_hash: Mapped[str] = mapped_column(String(100))
    peran: Mapped[str] = mapped_column(String(10), default="kasir")  # kasir | admin
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, default=sekarang)


class Produk(Base):
    __tablename__ = "produk"

    id: Mapped[int] = mapped_column(primary_key=True)
    nama: Mapped[str] = mapped_column(String(100))
    # Harus sama persis dengan nama kelas pada model YOLO
    nama_kelas: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    kategori: Mapped[str] = mapped_column(String(50), default="Lainnya")
    harga: Mapped[int] = mapped_column(Integer, default=0)
    stok: Mapped[int] = mapped_column(Integer, default=0)
    stok_minimum: Mapped[int] = mapped_column(Integer, default=0)
    foto: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    aktif: Mapped[bool] = mapped_column(Boolean, default=True)
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, default=sekarang)


class Transaksi(Base):
    __tablename__ = "transaksi"

    id: Mapped[int] = mapped_column(primary_key=True)
    waktu: Mapped[datetime] = mapped_column(DateTime, default=sekarang, index=True)
    kasir_id: Mapped[int] = mapped_column(ForeignKey("pengguna.id"))
    subtotal: Mapped[int] = mapped_column(Integer, default=0)
    diskon: Mapped[int] = mapped_column(Integer, default=0)
    total: Mapped[int] = mapped_column(Integer, default=0)
    metode_bayar: Mapped[str] = mapped_column(String(20), default="tunai")  # tunai | qris_simulasi | midtrans_snap
    uang_diterima: Mapped[int] = mapped_column(Integer, default=0)
    kembalian: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="selesai")  # menunggu_pembayaran | selesai | batal
    alasan_batal: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    dibatalkan_oleh: Mapped[Optional[int]] = mapped_column(ForeignKey("pengguna.id"), nullable=True)
    waktu_batal: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    kasir: Mapped["Pengguna"] = relationship(foreign_keys=[kasir_id])
    detail: Mapped[list["DetailTransaksi"]] = relationship(
        back_populates="transaksi", cascade="all, delete-orphan", order_by="DetailTransaksi.id"
    )
    pembayaran: Mapped[Optional["Pembayaran"]] = relationship(
        back_populates="transaksi", cascade="all, delete-orphan", uselist=False
    )


class IdempotensiTransaksi(Base):
    __tablename__ = "idempotensi_transaksi"

    kunci: Mapped[str] = mapped_column(String(64), primary_key=True)
    pengguna_id: Mapped[int] = mapped_column(ForeignKey("pengguna.id"), primary_key=True)
    transaksi_id: Mapped[int] = mapped_column(ForeignKey("transaksi.id"), unique=True)
    permintaan_hash: Mapped[str] = mapped_column(String(64))


class DetailTransaksi(Base):
    __tablename__ = "detail_transaksi"

    id: Mapped[int] = mapped_column(primary_key=True)
    transaksi_id: Mapped[int] = mapped_column(ForeignKey("transaksi.id"))
    produk_id: Mapped[int] = mapped_column(ForeignKey("produk.id"), index=True)
    jumlah: Mapped[int] = mapped_column(Integer)
    # Disalin dari harga produk saat transaksi agar riwayat tidak berubah bila harga diubah
    harga_satuan: Mapped[int] = mapped_column(Integer)
    subtotal: Mapped[int] = mapped_column(Integer)
    sumber: Mapped[str] = mapped_column(String(20), default="manual")  # deteksi | manual | tombol_cepat

    transaksi: Mapped["Transaksi"] = relationship(back_populates="detail")
    produk: Mapped["Produk"] = relationship()


class Pembayaran(Base):
    __tablename__ = "pembayaran"

    id: Mapped[int] = mapped_column(primary_key=True)
    transaksi_id: Mapped[int] = mapped_column(ForeignKey("transaksi.id"), unique=True)
    provider_order_id: Mapped[str] = mapped_column(String(64), unique=True)
    jumlah: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), default="menunggu")
    kedaluwarsa_pada: Mapped[datetime] = mapped_column(DateTime)
    snap_token: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    snap_redirect_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    snap_session_status: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    jenis_pembayaran: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    provider_transaksi_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, default=sekarang)
    diperbarui_pada: Mapped[datetime] = mapped_column(DateTime, default=sekarang, onupdate=sekarang)
    berhasil_pada: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    transaksi: Mapped["Transaksi"] = relationship(back_populates="pembayaran")
    refund: Mapped[Optional["Refund"]] = relationship(
        back_populates="pembayaran", cascade="all, delete-orphan", uselist=False
    )


class Refund(Base):
    __tablename__ = "refund"
    __table_args__ = (UniqueConstraint("pembayaran_id", name="uq_refund_pembayaran"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    pembayaran_id: Mapped[int] = mapped_column(ForeignKey("pembayaran.id"))
    provider_refund_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    jumlah: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), default="menunggu")
    alasan: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    kondisi_barang: Mapped[str] = mapped_column(String(20), default="layak_jual")
    referensi_manual: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    stok_diproses: Mapped[bool] = mapped_column(Boolean, default=False)
    diproses_oleh: Mapped[Optional[int]] = mapped_column(ForeignKey("pengguna.id"), nullable=True)
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, default=sekarang)
    diperbarui_pada: Mapped[datetime] = mapped_column(DateTime, default=sekarang, onupdate=sekarang)
    selesai_pada: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    pembayaran: Mapped["Pembayaran"] = relationship(back_populates="refund")


class RiwayatDeteksi(Base):
    __tablename__ = "riwayat_deteksi"

    id: Mapped[int] = mapped_column(primary_key=True)
    waktu: Mapped[datetime] = mapped_column(DateTime, default=sekarang, index=True)
    kasir_id: Mapped[int] = mapped_column(ForeignKey("pengguna.id"))
    transaksi_id: Mapped[Optional[int]] = mapped_column(ForeignKey("transaksi.id"), nullable=True)
    foto: Mapped[str] = mapped_column(String(200))  # alamat URL foto, mis. /uploads/deteksi/xxx.jpg
    mode: Mapped[str] = mapped_column(String(10), default="simulasi")
    hasil_deteksi: Mapped[list] = mapped_column(JSON, default=list)   # keluaran model (kotak mentah)
    hasil_akhir: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)  # isi transaksi setelah koreksi kasir
    waktu_proses_ms: Mapped[int] = mapped_column(Integer, default=0)
    dipakai_latih: Mapped[bool] = mapped_column(Boolean, default=False)

    kasir: Mapped["Pengguna"] = relationship()


class SampelLatih(Base):
    __tablename__ = "sampel_latih"
    __table_args__ = (
        Index("ix_sampel_latih_produk_split", "produk_id", "split"),
        Index("ix_sampel_latih_produk_capture", "produk_id", "capture_group"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    produk_id: Mapped[int] = mapped_column(ForeignKey("produk.id"), index=True)
    foto_path: Mapped[str] = mapped_column(String(255))
    capture_group: Mapped[str] = mapped_column(String(64))
    kotak_x1: Mapped[float] = mapped_column(Float)
    kotak_y1: Mapped[float] = mapped_column(Float)
    kotak_x2: Mapped[float] = mapped_column(Float)
    kotak_y2: Mapped[float] = mapped_column(Float)
    split: Mapped[str] = mapped_column(String(5))
    label_status: Mapped[str] = mapped_column(String(10), default="valid")
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, default=sekarang)

    produk: Mapped["Produk"] = relationship()


class TrainingJob(Base):
    __tablename__ = "training_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metrics: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    artifact_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    claimed_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, default=sekarang)
    dimulai_pada: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    selesai_pada: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class ModelVersion(Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        Index("ix_model_versions_active", "aktif"),
        UniqueConstraint("versi", name="uq_model_versions_versi"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    training_job_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("training_jobs.id"), nullable=True, index=True
    )
    versi: Mapped[str] = mapped_column(String(32))
    artifact_path: Mapped[str] = mapped_column(String(255))
    aktif: Mapped[bool] = mapped_column(Boolean, default=False)
    metrics: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    known_classes: Mapped[Optional[list]] = mapped_column(JSON, nullable=True, default=list)
    dibuat_pada: Mapped[datetime] = mapped_column(DateTime, default=sekarang)


class PergerakanStok(Base):
    __tablename__ = "pergerakan_stok"

    id: Mapped[int] = mapped_column(primary_key=True)
    produk_id: Mapped[int] = mapped_column(ForeignKey("produk.id"), index=True)
    jenis: Mapped[str] = mapped_column(String(15))  # masuk | penjualan | pembatalan | penyesuaian
    jumlah: Mapped[int] = mapped_column(Integer)  # positif = bertambah, negatif = berkurang
    stok_setelah: Mapped[int] = mapped_column(Integer)
    referensi: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    catatan: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    pengguna_id: Mapped[Optional[int]] = mapped_column(ForeignKey("pengguna.id"), nullable=True)
    waktu: Mapped[datetime] = mapped_column(DateTime, default=sekarang)

    produk: Mapped["Produk"] = relationship()
    pengguna: Mapped[Optional["Pengguna"]] = relationship()


class LogAktivitas(Base):
    __tablename__ = "log_aktivitas"

    id: Mapped[int] = mapped_column(primary_key=True)
    pengguna_id: Mapped[Optional[int]] = mapped_column(ForeignKey("pengguna.id"), nullable=True)
    aksi: Mapped[str] = mapped_column(String(40))
    objek: Mapped[str] = mapped_column(String(40))
    objek_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    detail: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    waktu: Mapped[datetime] = mapped_column(DateTime, default=sekarang, index=True)

    pengguna: Mapped[Optional["Pengguna"]] = relationship()


class ReservasiStok(Base):
    """Stok yang sedang 'tertahan' oleh keranjang yang belum dibayar.

    Stok sebenarnya (produk.stok) baru berkurang saat pembayaran dikonfirmasi. Baris yang
    tidak diperbarui lebih dari TAHAN_MENIT dianggap kedaluwarsa dan diabaikan/dihapus.
    """
    __tablename__ = "reservasi_stok"
    __table_args__ = (UniqueConstraint("sesi", "produk_id", name="uq_reservasi_sesi_produk"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sesi: Mapped[str] = mapped_column(String(64), index=True)
    produk_id: Mapped[int] = mapped_column(ForeignKey("produk.id"), index=True)
    transaksi_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("transaksi.id", name="fk_reservasi_stok_transaksi_id"), nullable=True, index=True
    )
    jumlah: Mapped[int] = mapped_column(Integer)
    kasir_id: Mapped[int] = mapped_column(ForeignKey("pengguna.id"))
    diperbarui: Mapped[datetime] = mapped_column(DateTime, default=sekarang, index=True)
