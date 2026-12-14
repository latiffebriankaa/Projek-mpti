"""Bentuk data masuk (permintaan) untuk API."""
import math
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SnapCheckoutResponse(BaseModel):
    payment_status: str
    token: str
    redirect_url: str

    model_config = ConfigDict(extra="allow")


class LoginIn(BaseModel):
    nama_pengguna: str = Field(min_length=1, max_length=50)
    kata_sandi: str = Field(min_length=1, max_length=72)


class PenggunaIn(BaseModel):
    nama: str = Field(min_length=1, max_length=100)
    nama_pengguna: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    kata_sandi: str = Field(min_length=6, max_length=72)
    peran: Literal["kasir", "admin"] = "kasir"


class PenggunaUbah(BaseModel):
    nama: Optional[str] = Field(default=None, min_length=1, max_length=100)
    peran: Optional[Literal["kasir", "admin"]] = None
    aktif: Optional[bool] = None
    kata_sandi: Optional[str] = Field(default=None, min_length=6, max_length=72)


class ProdukIn(BaseModel):
    nama: str = Field(min_length=1, max_length=100)
    nama_kelas: str = Field(min_length=1, max_length=60, pattern=r"^[a-z0-9_]+$")
    kategori: str = Field(default="Lainnya", min_length=1, max_length=50)
    harga: int = Field(ge=0, le=100_000_000)
    stok: int = Field(default=0, ge=0, le=1_000_000)
    stok_minimum: int = Field(default=0, ge=0, le=1_000_000)


class ProdukUbah(BaseModel):
    nama: Optional[str] = Field(default=None, min_length=1, max_length=100)
    nama_kelas: Optional[str] = Field(default=None, min_length=1, max_length=60, pattern=r"^[a-z0-9_]+$")
    kategori: Optional[str] = Field(default=None, min_length=1, max_length=50)
    harga: Optional[int] = Field(default=None, ge=0, le=100_000_000)
    stok_minimum: Optional[int] = Field(default=None, ge=0, le=1_000_000)
    aktif: Optional[bool] = None


class ItemTransaksi(BaseModel):
    produk_id: int
    jumlah: int = Field(ge=1, le=1000)
    sumber: Literal["deteksi", "manual", "tombol_cepat"] = "manual"


class TransaksiIn(BaseModel):
    item: list[ItemTransaksi] = Field(min_length=1, max_length=100)
    metode_bayar: Literal["tunai", "qris_simulasi", "midtrans_snap"] = "tunai"
    uang_diterima: Optional[int] = Field(default=None, ge=0, le=1_000_000_000)
    riwayat_deteksi_id: Optional[int] = None
    sesi: Optional[str] = Field(default=None, min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")


class BatalIn(BaseModel):
    alasan: str = Field(min_length=3, max_length=200)


class RefundIn(BaseModel):
    alasan: str = Field(min_length=3, max_length=200)
    kondisi_barang: Literal["layak_jual", "susut"] = "layak_jual"
    referensi_manual: Optional[str] = Field(default=None, max_length=100)


class RefundKonfirmasiIn(BaseModel):
    referensi_manual: Optional[str] = Field(default=None, max_length=100)


class StokMasukIn(BaseModel):
    produk_id: int
    jumlah: int = Field(ge=1, le=1_000_000)
    catatan: Optional[str] = Field(default=None, max_length=200)


class PenyesuaianIn(BaseModel):
    produk_id: int
    stok_baru: int = Field(ge=0, le=1_000_000)
    catatan: Optional[str] = Field(default=None, max_length=200)


class TandaiIn(BaseModel):
    dipakai_latih: bool


class KoreksiDeteksiIn(BaseModel):
    item: list[ItemTransaksi] = Field(min_length=1, max_length=100)


class ItemKeranjang(BaseModel):
    produk_id: int
    jumlah: int = Field(ge=1, le=99)


class SinkronIn(BaseModel):
    sesi: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    item: list[ItemKeranjang] = Field(default_factory=list, max_length=100)


class KotakLatih(BaseModel):
    kotak: list[float] = Field(min_length=4, max_length=4)

    @model_validator(mode="before")
    @classmethod
    def bukan_boolean(cls, data):
        kotak = data.get("kotak") if isinstance(data, dict) else None
        if isinstance(kotak, list) and any(isinstance(value, bool) for value in kotak):
            raise ValueError("Koordinat kotak harus berupa angka")
        return data

    @model_validator(mode="after")
    def validasi_kotak(self):
        x1, y1, x2, y2 = self.kotak
        if not all(math.isfinite(value) and 0 <= value <= 1 for value in self.kotak):
            raise ValueError("Koordinat kotak harus berada dalam rentang 0 sampai 1")
        if x1 >= x2 or y1 >= y2:
            raise ValueError("Kotak harus memiliki lebar dan tinggi lebih dari nol")
        return self
