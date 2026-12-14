"""Data awal: akun contoh dan produk contoh (ganti dengan katalog sebenarnya)."""
from sqlalchemy import func, select

from . import config
from .models import Pengguna, Produk
from .services.security import hash_sandi
from .services.stok import ubah_stok

PRODUK = [
    ("Roti Cokelat", "roti_cokelat", "Roti", 5000), ("Roti Keju", "roti_keju", "Roti", 6000),
    ("Roti Sosis", "roti_sosis", "Roti", 7000), ("Donat Gula", "donat_gula", "Roti", 4000),
    ("Brownies", "brownies", "Kue", 8000), ("Bolu Kukus", "bolu_kukus", "Kue", 3500),
    ("Kue Lapis", "kue_lapis", "Kue", 3000), ("Risoles", "risoles", "Gorengan", 3000),
    ("Pastel", "pastel", "Gorengan", 3000), ("Tahu Isi", "tahu_isi", "Gorengan", 2500),
    ("Lemper", "lemper", "Jajanan", 3500), ("Onde-onde", "onde_onde", "Jajanan", 2500),
]


def isi_awal(db):
    if db.scalar(select(func.count(Pengguna.id))) == 0:
        db.add(Pengguna(nama="Administrator", nama_pengguna=config.SEED_ADMIN_USER, peran="admin",
                        kata_sandi_hash=hash_sandi(config.SEED_ADMIN_PASSWORD)))
        db.add(Pengguna(nama="Kasir 1", nama_pengguna=config.SEED_KASIR_USER, peran="kasir",
                        kata_sandi_hash=hash_sandi(config.SEED_KASIR_PASSWORD)))
        db.flush()
    if db.scalar(select(func.count(Produk.id))) == 0:
        for nama, kelas, kat, harga in PRODUK:
            p = Produk(nama=nama, nama_kelas=kelas, kategori=kat, harga=harga, stok=0, stok_minimum=5)
            db.add(p)
            db.flush()
            ubah_stok(db, p, "masuk", 30, None, catatan="Stok awal (data contoh)")
    db.commit()
