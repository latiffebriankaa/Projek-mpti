from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import config, models  # noqa: F401
from .database import SessionLocal, engine
from .routers import auth, deteksi, keranjang, laporan, model, pembayaran, pengguna, produk, stok, transaksi
from .seed import isi_awal


@asynccontextmanager
async def lifespan(app):
    if config.SEED_AWAL:
        with SessionLocal() as db:
            isi_awal(db)
    with SessionLocal() as db:
        from .services.model_training import ensure_active_version, restore_active_version
        ensure_active_version(db)
        restore_active_version(db)
    yield


app = FastAPI(title="KasirVision", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
for r in (auth, deteksi, keranjang, produk, stok, transaksi, pembayaran, laporan, pengguna, model):
    app.include_router(r.router)


@app.get("/api/health")
def health():
    from sqlalchemy import text
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.get("/api/pengaturan")
def pengaturan():
    return {"nama_toko": config.NAMA_TOKO, "mode": config.DETEKSI_MODE}


class SPAStatic(StaticFiles):
    """Layani build React; rute sisi-klien (mis. /transaksi) dikembalikan ke index.html."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except Exception:
            if path.startswith("api/") or "." in path.rsplit("/", 1)[-1]:
                raise
            return await super().get_response("index.html", scope)


if config.FRONTEND_DIR.exists():
    app.mount("/", SPAStatic(directory=config.FRONTEND_DIR, html=True), name="frontend")
