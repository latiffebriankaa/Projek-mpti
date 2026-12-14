from ..models import LogAktivitas


def catat(db, pengguna_id, aksi, objek, objek_id=None, detail=None):
    """Tambahkan catatan aktivitas (commit dilakukan pemanggil)."""
    db.add(LogAktivitas(pengguna_id=pengguna_id, aksi=aksi, objek=objek, objek_id=objek_id, detail=detail))
