from datetime import datetime, timedelta

import pytest
from sqlalchemy import event

from app import config
from app.database import SessionLocal, engine
from app.models import Pembayaran, ReservasiStok
from app.services import pembayaran_midtrans, reservasi


@pytest.fixture(autouse=True)
def mock_snap_checkout(monkeypatch):
    monkeypatch.setattr(
        pembayaran_midtrans,
        "buat_snap",
        lambda *_args: pembayaran_midtrans.SnapSession("test-token", "https://sandbox.example/checkout"),
    )


@pytest.fixture
def buat_produk(client, admin):
    dibuat = []

    def buat(nama):
        response = client.post(
            "/api/produk",
            headers=admin,
            json={"nama": nama, "nama_kelas": nama, "harga": 2500, "stok": 8},
        )
        assert response.status_code == 201, response.text
        product = response.json()
        dibuat.append(product["id"])
        return product

    yield buat
    for product_id in dibuat:
        client.delete(f"/api/produk/{product_id}", headers=admin)


def _stok(client, kasir, produk_id):
    return next(
        item["stok"] for item in client.get("/api/produk", headers=kasir).json()
        if item["id"] == produk_id
    )


def test_snap_order_does_not_reduce_stock_while_pending(client, admin, kasir, buat_produk):
    product = buat_produk("uji_snap_pending")
    completed_before = client.get("/api/laporan/ringkasan", headers=admin).json()["jumlah_transaksi"]

    response = client.post(
        "/api/transaksi",
        headers=kasir,
        json={"item": [{"produk_id": product["id"], "jumlah": 3}], "metode_bayar": "midtrans_snap"},
    )

    assert response.status_code == 201, response.text
    transaction = response.json()
    assert transaction["status"] == "menunggu_pembayaran"
    assert transaction["pembayaran"]["status"] == "menunggu"
    assert transaction["pembayaran"]["jumlah"] == 7500
    assert transaction["pembayaran"]["kedaluwarsa_pada"]
    kedaluwarsa = datetime.fromisoformat(transaction["pembayaran"]["kedaluwarsa_pada"])
    dibuat = datetime.fromisoformat(transaction["waktu"])
    assert timedelta(minutes=14) <= kedaluwarsa - dibuat <= timedelta(minutes=15, seconds=2)
    assert _stok(client, kasir, product["id"]) == 8
    assert next(
        item["tertahan"] for item in client.get("/api/produk", headers=kasir).json()
        if item["id"] == product["id"]
    ) == 3
    assert client.get("/api/laporan/ringkasan", headers=admin).json()["jumlah_transaksi"] == completed_before
    assert any(
        item["id"] == transaction["id"]
        for item in client.get("/api/transaksi?status=menunggu_pembayaran", headers=kasir).json()
    )
    assert client.get(f"/api/transaksi/{transaction['id']}", headers=kasir).json()["pembayaran"]["status"] == "menunggu"


def test_cash_order_still_completes_and_reduces_stock(client, admin, kasir, buat_produk):
    product = buat_produk("uji_cash_completed")

    response = client.post(
        "/api/transaksi",
        headers=kasir,
        json={"item": [{"produk_id": product["id"], "jumlah": 3}], "uang_diterima": 7500},
    )

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "selesai"
    assert _stok(client, kasir, product["id"]) == 5


def test_snap_locks_products_in_order_before_reading_holds(client, kasir, buat_produk, monkeypatch):
    products = [buat_produk("uji_snap_lock_a"), buat_produk("uji_snap_lock_b")]
    product_ids = sorted(product["id"] for product in products)
    locked_products = []

    def catat_pilihan_produk(_connection, _cursor, statement, parameters, _context, _executemany):
        sql = statement.lower()
        if "from produk" in sql and "where produk.id =" in sql:
            locked_products.append(parameters[0])

    event.listen(engine, "before_cursor_execute", catat_pilihan_produk)
    peta_asli = reservasi.peta_tertahan

    def verifikasi_produk_terkunci(db, kecuali_sesi=None):
        assert locked_products[-len(product_ids):] == product_ids
        return peta_asli(db, kecuali_sesi=kecuali_sesi)

    monkeypatch.setattr(reservasi, "peta_tertahan", verifikasi_produk_terkunci)
    try:
        response = client.post(
            "/api/transaksi",
            headers=kasir,
            json={
                "item": [
                    {"produk_id": product_ids[1], "jumlah": 1},
                    {"produk_id": product_ids[0], "jumlah": 1},
                ],
                "metode_bayar": "midtrans_snap",
            },
        )
    finally:
        event.remove(engine, "before_cursor_execute", catat_pilihan_produk)

    assert response.status_code == 201, response.text


def test_snap_idempotent_retry_reuses_payment_and_stock_hold(client, admin, kasir, buat_produk):
    product = buat_produk("uji_snap_idempotent")
    headers = {**kasir, "Idempotency-Key": "snap-payment-retry-1"}
    payload = {
        "item": [{"produk_id": product["id"], "jumlah": 2}],
        "metode_bayar": "midtrans_snap",
    }

    first = client.post("/api/transaksi", headers=headers, json=payload)
    retry = client.post("/api/transaksi", headers=headers, json=payload)

    assert first.status_code == retry.status_code == 201
    assert first.json()["id"] == retry.json()["id"]
    assert first.json()["pembayaran"]["provider_order_id"] == retry.json()["pembayaran"]["provider_order_id"]
    assert _stok(client, kasir, product["id"]) == 8
    with SessionLocal() as db:
        assert db.query(Pembayaran).filter_by(transaksi_id=first.json()["id"]).count() == 1
        assert db.query(ReservasiStok).filter_by(transaksi_id=first.json()["id"]).count() == 1


def test_expired_reservation_checks_provider_before_release(client, admin, kasir, monkeypatch, buat_produk):
    product = buat_produk("uji_snap_expiry_hold")
    cart = client.post(
        "/api/keranjang/sinkron",
        headers=kasir,
        json={
            "sesi": "uji-keranjang-lama",
            "item": [{"produk_id": product["id"], "jumlah": 4}],
        },
    )
    assert cart.status_code == 200
    response = client.post(
        "/api/transaksi",
        headers=kasir,
        json={"item": [{"produk_id": product["id"], "jumlah": 4}], "metode_bayar": "midtrans_snap"},
    )
    assert response.status_code == 201, response.text
    transaction = response.json()
    assert client.post(
        f"/api/transaksi/{transaction['id']}/batal",
        headers=admin,
        json={"alasan": "cek state"},
    ).status_code == 409

    monkeypatch.setattr(config, "TAHAN_MENIT", -1)
    cleanup = client.post(
        "/api/keranjang/sinkron",
        headers=kasir,
        json={"sesi": "uji-keranjang-bersih", "item": []},
    )
    assert cleanup.status_code == 200

    assert _stok(client, kasir, product["id"]) == 8
    assert next(
        item["tertahan"] for item in client.get("/api/produk", headers=kasir).json()
        if item["id"] == product["id"]
    ) == 4
    with SessionLocal() as db:
        payment = db.get(Pembayaran, transaction["pembayaran"]["id"])
        hold = db.query(ReservasiStok).filter_by(transaksi_id=transaction["id"]).one()
        assert payment.status == "menunggu"
        assert hold.jumlah == 4
