"""Koneksi basis data (SQLAlchemy)."""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from . import config


class Base(DeclarativeBase):
    pass


config.DATA_DIR.mkdir(parents=True, exist_ok=True)
config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
config.FOTO_LATIH_DIR.mkdir(parents=True, exist_ok=True)
config.MODEL_CANDIDATES_DIR.mkdir(parents=True, exist_ok=True)
config.TRAINING_RUNS_DIR.mkdir(parents=True, exist_ok=True)

_adalah_sqlite = config.DATABASE_URL.startswith("sqlite")
if _adalah_sqlite:
    engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False})
else:
    # prepare_threshold=None: aman untuk pooler mode transaksi (Supabase, PgBouncer)
    engine = create_engine(
        config.DATABASE_URL, pool_pre_ping=True, pool_size=5, max_overflow=5, pool_recycle=1800,
        connect_args={"prepare_threshold": None},
    )

if _adalah_sqlite:
    @event.listens_for(engine, "connect")
    def _aktifkan_foreign_key(dbapi_conn, _record):
        kursor = dbapi_conn.cursor()
        kursor.execute("PRAGMA foreign_keys=ON")
        kursor.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
