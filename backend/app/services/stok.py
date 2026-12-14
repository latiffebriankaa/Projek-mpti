from fastapi import HTTPException

from ..models import PergerakanStok, Produk


def ubah_stok(db, produk: Produk, jenis: str, jumlah: int, pengguna_id: int | None,
              referensi: str | None = None, catatan: str | None = None) -> PergerakanStok:
    """Ubah stok dan catat pergerakannya. jumlah positif = tambah, negatif = kurang."""
    baru = produk.stok + jumlah
    if baru < 0:
        raise HTTPException(409, f"Stok {produk.nama} tidak cukup (tersisa {produk.stok})")
    produk.stok = baru
    gerak = PergerakanStok(produk_id=produk.id, jenis=jenis, jumlah=jumlah, stok_setelah=baru,
                           referensi=referensi, catatan=catatan, pengguna_id=pengguna_id)
    db.add(gerak)
    return gerak
