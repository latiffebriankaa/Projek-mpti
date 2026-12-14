from decimal import Decimal
import hashlib
import uuid

import pytest

from app.database import SessionLocal
from app.models import Pembayaran, PergerakanStok, Refund
from app.services import pembayaran_midtrans


SERVER_KEY = "refund-test-server-key"


@pytest.fixture(autouse=True)
def server_key(monkeypatch):
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_SERVER_KEY", SERVER_KEY)


@pytest.fixture
def buat_produk(client, admin):
    dibuat = []

    def create(nama=None, harga=5000, stok=10):
        kelas = nama or f"ref_{uuid.uuid4().hex[:10]}"
        response = client.post(
            "/api/produk",
            headers=admin,
            json={"nama": kelas, "nama_kelas": kelas, "harga": harga, "stok": stok},
        )
        assert response.status_code == 201, response.text
        product = response.json()
        dibuat.append(product["id"])
        return product

    yield create
    for product_id in dibuat:
        client.delete(f"/api/produk/{product_id}", headers=admin)


def _stok(client, kasir, product_id):
    return next(
        item["stok"]
        for item in client.get("/api/produk", headers=kasir).json()
        if item["id"] == product_id
    )


def _create_settled_snap(client, kasir, monkeypatch, product_id, quantity=2, payment_type="qris"):
    monkeypatch.setattr(
        pembayaran_midtrans,
        "buat_snap",
        lambda *_args: pembayaran_midtrans.SnapSession("snap-token", "https://sandbox.example/checkout"),
    )
    trx = client.post(
        "/api/transaksi",
        headers=kasir,
        json={"item": [{"produk_id": product_id, "jumlah": quantity}], "metode_bayar": "midtrans_snap"},
    ).json()
    order_id = trx["pembayaran"]["provider_order_id"]
    amount = trx["total"]
    monkeypatch.setattr(
        pembayaran_midtrans,
        "ambil_status",
        lambda _oid: pembayaran_midtrans.ProviderStatus(
            "berhasil", payment_type, order_id, Decimal(str(amount)), "provider-trx-1"
        ),
    )
    status_res = client.get(f"/api/pembayaran/{trx['id']}/status", headers=kasir)
    assert status_res.status_code == 200
    assert status_res.json()["payment_status"] == "berhasil"
    return trx


def test_paid_midtrans_requires_refund_state(client, admin, kasir, buat_produk, monkeypatch):
    product = buat_produk(harga=5000, stok=10)
    trx = _create_settled_snap(client, kasir, monkeypatch, product["id"], quantity=2, payment_type="qris")
    assert _stok(client, kasir, product["id"]) == 8

    cancel_res = client.post(
        f"/api/transaksi/{trx['id']}/batal",
        headers=admin,
        json={"alasan": "pelanggan batal"},
    )
    assert cancel_res.status_code == 409
    assert _stok(client, kasir, product["id"]) == 8

    monkeypatch.setattr(
        pembayaran_midtrans,
        "minta_refund",
        lambda _oid, _amt, _rsn, key: pembayaran_midtrans.ProviderRefund(key, "menunggu"),
    )
    assert (
        client.post(
            f"/api/transaksi/{trx['id']}/refund",
            headers=kasir,
            json={"alasan": "bukan admin", "kondisi_barang": "layak_jual"},
        ).status_code
        == 403
    )

    refund_res = client.post(
        f"/api/transaksi/{trx['id']}/refund",
        headers=admin,
        json={"alasan": "Salah pesan", "kondisi_barang": "layak_jual"},
    )
    assert refund_res.status_code == 200, refund_res.text
    body = refund_res.json()
    assert body["pembayaran"]["refund"]["status"] == "menunggu"
    assert body["pembayaran"]["refund"]["jumlah"] == 10000
    assert _stok(client, kasir, product["id"]) == 8


def test_provider_refund_only_completes_after_confirmation(client, admin, kasir, buat_produk, monkeypatch):
    product = buat_produk(harga=4000, stok=6)
    trx = _create_settled_snap(client, kasir, monkeypatch, product["id"], quantity=2, payment_type="gopay")
    order_id = trx["pembayaran"]["provider_order_id"]

    monkeypatch.setattr(
        pembayaran_midtrans,
        "minta_refund",
        lambda _oid, _amt, _rsn, key: pembayaran_midtrans.ProviderRefund(key, "menunggu"),
    )
    res = client.post(
        f"/api/transaksi/{trx['id']}/refund",
        headers=admin,
        json={"alasan": "Produk rusak di nampan", "kondisi_barang": "layak_jual"},
    )
    assert res.status_code == 200
    assert res.json()["pembayaran"]["refund"]["status"] == "menunggu"
    assert _stok(client, kasir, product["id"]) == 4

    monkeypatch.setattr(
        pembayaran_midtrans,
        "ambil_status",
        lambda _oid: pembayaran_midtrans.ProviderStatus(
            "berhasil", "gopay", order_id, Decimal("8000"), "provider-trx-1", refund_status="berhasil"
        ),
    )
    notif_payload = {
        "order_id": order_id,
        "status_code": "200",
        "gross_amount": "8000",
        "transaction_status": "refund",
        "payment_type": "gopay",
        "transaction_id": "provider-trx-1",
    }
    notif_payload["signature_key"] = hashlib.sha512(
        f"{order_id}2008000{SERVER_KEY}".encode()
    ).hexdigest()
    notif_res = client.post("/api/pembayaran/midtrans/notifikasi", json=notif_payload)
    assert notif_res.status_code == 200, notif_res.text

    detail = client.get(f"/api/transaksi/{trx['id']}", headers=admin).json()
    assert detail["pembayaran"]["refund"]["status"] == "berhasil"
    assert detail["pembayaran"]["refund"]["selesai_pada"] is not None
    assert _stok(client, kasir, product["id"]) == 6


def test_ineligible_method_requires_manual_refund(client, admin, kasir, buat_produk, monkeypatch):
    product = buat_produk(harga=3000, stok=5)
    trx = _create_settled_snap(client, kasir, monkeypatch, product["id"], quantity=2, payment_type="bank_transfer")

    provider_calls = []
    monkeypatch.setattr(
        pembayaran_midtrans,
        "minta_refund",
        lambda *args: provider_calls.append(args),
    )

    res = client.post(
        f"/api/transaksi/{trx['id']}/refund",
        headers=admin,
        json={"alasan": "VA tidak bisa refund API", "kondisi_barang": "layak_jual"},
    )
    assert res.status_code == 200, res.text
    assert provider_calls == []
    assert res.json()["pembayaran"]["refund"]["status"] == "manual_perlu_diproses"
    assert _stok(client, kasir, product["id"]) == 3


def test_manual_refund_requires_admin_confirmation(client, admin, kasir, buat_produk):
    product = buat_produk(harga=5000, stok=5)
    trx = client.post(
        "/api/transaksi",
        headers=kasir,
        json={"item": [{"produk_id": product["id"], "jumlah": 2}], "metode_bayar": "tunai", "uang_diterima": 10000},
    ).json()
    assert _stok(client, kasir, product["id"]) == 3

    req = client.post(
        f"/api/transaksi/{trx['id']}/refund",
        headers=admin,
        json={"alasan": "Kembali tunai", "kondisi_barang": "layak_jual", "referensi_manual": "KAS-01"},
    )
    assert req.status_code == 200, req.text
    assert req.json()["pembayaran"]["refund"]["status"] == "manual_perlu_diproses"
    assert _stok(client, kasir, product["id"]) == 3

    assert (
        client.post(
            f"/api/transaksi/{trx['id']}/refund/konfirmasi",
            headers=kasir,
            json={"referensi_manual": "KAS-01"},
        ).status_code
        == 403
    )

    confirm = client.post(
        f"/api/transaksi/{trx['id']}/refund/konfirmasi",
        headers=admin,
        json={"referensi_manual": "KAS-01-OK"},
    )
    assert confirm.status_code == 200, confirm.text
    assert confirm.json()["pembayaran"]["refund"]["status"] == "manual_berhasil"
    assert confirm.json()["pembayaran"]["refund"]["referensi_manual"] == "KAS-01-OK"
    assert _stok(client, kasir, product["id"]) == 5


def test_successful_refund_returns_saleable_stock_once(client, admin, kasir, buat_produk, monkeypatch):
    product = buat_produk(harga=7000, stok=10)
    before_summary = client.get("/api/laporan/ringkasan", headers=admin).json()

    trx = _create_settled_snap(client, kasir, monkeypatch, product["id"], quantity=3, payment_type="qris")
    during_summary = client.get("/api/laporan/ringkasan", headers=admin).json()
    assert during_summary["omzet"] == before_summary["omzet"] + 21000

    monkeypatch.setattr(
        pembayaran_midtrans,
        "minta_refund",
        lambda _oid, _amt, _rsn, key: pembayaran_midtrans.ProviderRefund(key, "berhasil"),
    )
    res = client.post(
        f"/api/transaksi/{trx['id']}/refund",
        headers=admin,
        json={"alasan": "Kembalikan stok", "kondisi_barang": "layak_jual"},
    )
    assert res.status_code == 200
    assert res.json()["pembayaran"]["refund"]["status"] == "berhasil"
    assert _stok(client, kasir, product["id"]) == 10

    # Duplicate refund request is rejected without touching stock
    dup = client.post(
        f"/api/transaksi/{trx['id']}/refund",
        headers=admin,
        json={"alasan": "Ulang", "kondisi_barang": "layak_jual"},
    )
    assert dup.status_code == 409
    assert _stok(client, kasir, product["id"]) == 10

    # Duplicate provider notification does not increment stock a second time
    order_id = trx["pembayaran"]["provider_order_id"]
    monkeypatch.setattr(
        pembayaran_midtrans,
        "ambil_status",
        lambda _oid: pembayaran_midtrans.ProviderStatus(
            "berhasil", "qris", order_id, Decimal("21000"), "provider-trx-1", refund_status="berhasil"
        ),
    )
    notif = {
        "order_id": order_id,
        "status_code": "200",
        "gross_amount": "21000",
        "transaction_status": "refund",
        "payment_type": "qris",
        "transaction_id": "provider-trx-1",
        "signature_key": hashlib.sha512(f"{order_id}20021000{SERVER_KEY}".encode()).hexdigest(),
    }
    assert client.post("/api/pembayaran/midtrans/notifikasi", json=notif).status_code == 200
    assert _stok(client, kasir, product["id"]) == 10

    after_summary = client.get("/api/laporan/ringkasan", headers=admin).json()
    assert after_summary["omzet"] == before_summary["omzet"]
    assert after_summary["jumlah_transaksi"] == before_summary["jumlah_transaksi"]


def test_returned_unsaleable_item_is_written_off_not_added_to_stock(client, admin, kasir, buat_produk):
    product = buat_produk(harga=5000, stok=6)
    trx = client.post(
        "/api/transaksi",
        headers=kasir,
        json={"item": [{"produk_id": product["id"], "jumlah": 2}], "metode_bayar": "tunai", "uang_diterima": 10000},
    ).json()
    assert _stok(client, kasir, product["id"]) == 4

    client.post(
        f"/api/transaksi/{trx['id']}/refund",
        headers=admin,
        json={"alasan": "Roti jatuh/rusak", "kondisi_barang": "susut"},
    )
    confirm = client.post(
        f"/api/transaksi/{trx['id']}/refund/konfirmasi",
        headers=admin,
        json={},
    )
    assert confirm.status_code == 200
    assert confirm.json()["pembayaran"]["refund"]["status"] == "manual_berhasil"
    assert confirm.json()["pembayaran"]["refund"]["kondisi_barang"] == "susut"
    assert _stok(client, kasir, product["id"]) == 4

    with SessionLocal() as db:
        movements = db.query(PergerakanStok).filter_by(produk_id=product["id"], referensi=f"REF-{trx['id']}").all()
        assert len(movements) == 1
        assert movements[0].jenis == "susut_refund"
        assert movements[0].jumlah == 0


def test_status_endpoint_reconciles_pending_refund(client, admin, kasir, buat_produk, monkeypatch):
    product = buat_produk(harga=5000, stok=6)
    trx = _create_settled_snap(client, kasir, monkeypatch, product["id"], quantity=2, payment_type="qris")
    order_id = trx["pembayaran"]["provider_order_id"]

    monkeypatch.setattr(
        pembayaran_midtrans,
        "minta_refund",
        lambda _oid, _amt, _rsn, key: pembayaran_midtrans.ProviderRefund(key, "menunggu"),
    )
    assert client.post(
        f"/api/transaksi/{trx['id']}/refund",
        headers=admin,
        json={"alasan": "Cek lewat status", "kondisi_barang": "layak_jual"},
    ).status_code == 200
    assert _stok(client, kasir, product["id"]) == 4

    monkeypatch.setattr(
        pembayaran_midtrans,
        "ambil_status",
        lambda _oid: pembayaran_midtrans.ProviderStatus(
            "berhasil", "qris", order_id, Decimal("10000"), "provider-trx-1", refund_status="berhasil"
        ),
    )
    status_res = client.get(f"/api/pembayaran/{trx['id']}/status", headers=admin)
    assert status_res.status_code == 200
    detail = client.get(f"/api/transaksi/{trx['id']}", headers=admin).json()
    assert detail["pembayaran"]["refund"]["status"] == "berhasil"
    assert _stok(client, kasir, product["id"]) == 6
