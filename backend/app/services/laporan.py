from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from ..models import DetailTransaksi, Pembayaran, Produk, Refund, Transaksi


def _rentang(dari: date, sampai: date):
    return datetime.combine(dari, datetime.min.time()), datetime.combine(sampai + timedelta(days=1), datetime.min.time())


def ringkasan(db, dari: date, sampai: date) -> dict:
    a, b = _rentang(dari, sampai)
    sudah_refund = (
        select(Pembayaran.transaksi_id)
        .join(Refund, Refund.pembayaran_id == Pembayaran.id)
        .where(Refund.status.in_(("berhasil", "manual_berhasil")))
    )
    ok = (
        Transaksi.status == "selesai",
        ~Transaksi.id.in_(sudah_refund),
        Transaksi.waktu >= a,
        Transaksi.waktu < b,
    )

    jml, omzet = db.execute(select(func.count(Transaksi.id), func.coalesce(func.sum(Transaksi.total), 0)).where(*ok)).one()
    batal = db.scalar(select(func.count(Transaksi.id)).where(
        Transaksi.status == "batal", Transaksi.waktu >= a, Transaksi.waktu < b))

    harian = {}
    hari = dari
    while hari <= sampai:
        harian[hari.isoformat()] = {"tanggal": hari.isoformat(), "transaksi": 0, "omzet": 0}
        hari += timedelta(days=1)
    for t in db.execute(select(Transaksi.waktu, Transaksi.total).where(*ok)).all():
        k = t.waktu.date().isoformat()
        harian[k]["transaksi"] += 1
        harian[k]["omzet"] += t.total

    per_jam = [0] * 24
    for t in db.execute(select(Transaksi.waktu).where(*ok)).all():
        per_jam[t.waktu.hour] += 1

    terlaris = db.execute(
        select(Produk.nama, func.sum(DetailTransaksi.jumlah).label("terjual"),
               func.sum(DetailTransaksi.subtotal).label("pendapatan"))
        .join(DetailTransaksi, DetailTransaksi.produk_id == Produk.id)
        .join(Transaksi, Transaksi.id == DetailTransaksi.transaksi_id)
        .where(*ok).group_by(Produk.id).order_by(func.sum(DetailTransaksi.jumlah).desc()).limit(10)
    ).all()

    menipis = db.execute(select(Produk).where(Produk.aktif.is_(True), Produk.stok <= Produk.stok_minimum)
                         .order_by(Produk.stok)).scalars().all()
    return {
        "dari": dari.isoformat(), "sampai": sampai.isoformat(),
        "jumlah_transaksi": jml, "omzet": int(omzet), "transaksi_batal": batal,
        "rata_rata": int(omzet / jml) if jml else 0,
        "harian": list(harian.values()), "per_jam": per_jam,
        "terlaris": [{"nama": r.nama, "terjual": int(r.terjual), "pendapatan": int(r.pendapatan)} for r in terlaris],
        "stok_menipis": [{"id": p.id, "nama": p.nama, "stok": p.stok, "stok_minimum": p.stok_minimum} for p in menipis],
    }
