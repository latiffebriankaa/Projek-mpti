"""Pengaturan aplikasi.

Semua nilai dapat diubah lewat variabel lingkungan berawalan KV_, misalnya:
    KV_DETEKSI_MODE=yolo
    KV_SECRET_KEY=kunci-rahasia-anda
"""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent


def _env(nama: str, default: str) -> str:
    return os.getenv(f"KV_{nama}", default)


APP_ENV = _env("APP_ENV", "development").lower()


def _wajib_produksi(nama: str) -> str:
    nilai = _env(nama, "")
    if APP_ENV == "production" and not nilai:
        raise RuntimeError(f"KV_{nama} wajib diisi saat KV_APP_ENV=production")
    return nilai


# Lokasi data
DATA_DIR = Path(_env("DATA_DIR", str(ROOT_DIR / "data")))
UPLOAD_DIR = DATA_DIR / "uploads"
FOTO_LATIH_DIR = DATA_DIR / "foto_latih"
FRONTEND_DIR = Path(_env("FRONTEND_DIR", str(ROOT_DIR / "frontend" / "dist")))

# Basis data (SQLite untuk pengembangan, dapat diganti PostgreSQL lewat KV_DATABASE_URL)
def _normalkan_url(url: str) -> str:
    """Terima alamat PostgreSQL gaya Supabase/Heroku (postgres://, postgresql://) lalu arahkan ke driver psycopg 3."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


DATABASE_URL = _normalkan_url(_env("DATABASE_URL", f"sqlite:///{(DATA_DIR / 'kasirvision.db').as_posix()}"))

# Keamanan
SECRET_KEY = _wajib_produksi("SECRET_KEY") or "ganti-kunci-ini-sebelum-dipakai-sungguhan"
TOKEN_JAM = int(_env("TOKEN_JAM", "8"))
BCRYPT_ROUNDS = int(_env("BCRYPT_ROUNDS", "12"))

# Deteksi produk
# "simulasi": hasil contoh tanpa model (untuk pengembangan dan pengujian sistem)
# "yolo": memakai model YOLO terlatih pada MODEL_PATH
DETEKSI_MODE = _env("DETEKSI_MODE", "simulasi").lower()
MODEL_PATH = Path(_env("MODEL_PATH", str(ROOT_DIR / "models" / "best.pt")))
MODELS_DIR = MODEL_PATH.parent
MODEL_CANDIDATES_DIR = Path(_env("MODEL_CANDIDATES_DIR", str(MODELS_DIR / "candidates")))
TRAINING_RUNS_DIR = Path(_env("TRAINING_RUNS_DIR", str(DATA_DIR / "runs")))
TRAINING_MAP50_THRESHOLD = float(_env("TRAINING_MAP50_THRESHOLD", "0.85"))
TRAINING_EPOCHS = int(_env("TRAINING_EPOCHS", "80"))
TRAINING_MODEL = _env("TRAINING_MODEL", "yolov8s.pt")
AMBANG_TERIMA = float(_env("AMBANG_TERIMA", "0.5"))  # kotak di bawah nilai ini dibuang
AMBANG_RAGU = float(_env("AMBANG_RAGU", "0.7"))      # item di bawah nilai ini ditandai "ragu"

# CORS: alamat frontend yang boleh memanggil API (dipisah koma). Dibutuhkan saat React dijalankan terpisah (mis. Vite di :5173).
CORS_ORIGINS = [o.strip() for o in _env("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

# Lain-lain
NAMA_TOKO = _env("NAMA_TOKO", "KasirVision")
SEED_AWAL = _env("SEED_AWAL", "1") == "1"
SEED_ADMIN_USER = _env("SEED_ADMIN_USER", "admin")
SEED_ADMIN_PASSWORD = _wajib_produksi("SEED_ADMIN_PASSWORD") or "admin123"
SEED_KASIR_USER = _env("SEED_KASIR_USER", "kasir")
SEED_KASIR_PASSWORD = _wajib_produksi("SEED_KASIR_PASSWORD") or "kasir123"
if APP_ENV == "production" and SEED_AWAL and (
    SEED_ADMIN_PASSWORD == "admin123" or SEED_KASIR_PASSWORD == "kasir123"
):
    raise RuntimeError("Kata sandi akun awal produksi tidak boleh memakai nilai bawaan")
MAKS_UKURAN_FOTO = 8 * 1024 * 1024  # 8 MB

# Lama stok tertahan (menit) bila keranjang tidak diperbarui lagi, lalu dikembalikan otomatis
TAHAN_MENIT = int(_env("TAHAN_MENIT", "5"))
# Masa berlaku awal pembayaran Snap (menit); expiry alone never releases its stock hold.
MIDTRANS_SNAP_EXPIRY_MINUTES = int(_env("MIDTRANS_SNAP_EXPIRY_MINUTES", "15"))
if MIDTRANS_SNAP_EXPIRY_MINUTES < 1:
    raise RuntimeError("KV_MIDTRANS_SNAP_EXPIRY_MINUTES harus lebih besar dari nol")

MIDTRANS_SERVER_KEY = _env("MIDTRANS_SERVER_KEY", "")
MIDTRANS_CLIENT_KEY = _env("MIDTRANS_CLIENT_KEY", "")
_midtrans_mode = _env("MIDTRANS_IS_PRODUCTION", "0").strip().lower()
if _midtrans_mode not in ("", "0", "false"):
    raise RuntimeError("Midtrans Live mode dinonaktifkan; KV_MIDTRANS_IS_PRODUCTION harus 0 (Sandbox)")
MIDTRANS_IS_PRODUCTION = False
