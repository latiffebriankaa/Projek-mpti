from datetime import datetime, timedelta
from decimal import Decimal
import hashlib
import uuid

import pytest

from app.database import SessionLocal
from app.models import Pembayaran, ReservasiStok
from app.services import pembayaran_midtrans
from app.services import transaksi as transaksi_svc


SERVER_KEY = "notification-test-server-key"


@pytest.fixture(autouse=True)
def server_key(monkeypatch):
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_SERVER_KEY", SERVER_KEY)


@pytest.fixture
def buat_order_snap(client, admin, kasir, monkeypatch):
    produk_dibuat = []

    def create(quantity=2, idempotency_key=None):
        nama = f"notif_{uuid.uuid4().hex[:12]}"
        product_response = client.post(
            "/api/produk",
            headers=admin,
            json={"nama": nama, "nama_kelas": nama, "harga": 1000, "stok": 10},
        )
        assert product_response.status_code == 201, product_response.text
        product = product_response.json()
        produk_dibuat.append(product["id"])
        monkeypatch.setattr(
            pembayaran_midtrans,
            "buat_snap",
            lambda *_args: pembayaran_midtrans.SnapSession(
                "snap-token", "https://sandbox.example/checkout"
            ),
        )
        headers = kasir
        if idempotency_key:
            headers = {**kasir, "Idempotency-Key": idempotency_key}
        payload = {
            "item": [{"produk_id": product["id"], "jumlah": quantity}],
            "metode_bayar": "midtrans_snap",
        }
        response = client.post(
            "/api/transaksi",
            headers=headers,
            json=payload,
        )
        assert response.status_code == 201, response.text
        transaction = response.json()
        return {
            "id": transaction["id"],
            "order_id": transaction["pembayaran"]["provider_order_id"],
            "amount": quantity * 1000,
            "product_id": product["id"],
            "headers": headers,
            "payload": payload,
        }

    yield create
    for product_id in produk_dibuat:
        client.delete(f"/api/produk/{product_id}", headers=admin)


def _notification(
    order, transaction_status="settlement", gross_amount=None, status_code="200", fraud_status=None
):
    amount = str(gross_amount if gross_amount is not None else order["amount"])
    payload = {
        "order_id": order["order_id"],
        "status_code": status_code,
        "gross_amount": amount,
        "transaction_status": transaction_status,
        "payment_type": "qris",
        "transaction_id": "provider-transaction-1",
    }
    if fraud_status is not None:
        payload["fraud_status"] = fraud_status
    payload["signature_key"] = hashlib.sha512(
        f"{payload['order_id']}{status_code}{amount}{SERVER_KEY}".encode()
    ).hexdigest()
    return payload


def _set_provider_status(monkeypatch, status, order_id, amount):
    monkeypatch.setattr(
        pembayaran_midtrans,
        "ambil_status",
        lambda _order_id: pembayaran_midtrans.ProviderStatus(
            status, "qris", order_id, Decimal(str(amount)), "provider-transaction-1"
        ),
    )


def _produk(client, kasir, product_id):
    return next(
        product for product in client.get("/api/produk", headers=kasir).json()
        if product["id"] == product_id
    )


def test_invalid_signature_does_not_change_payment(client, kasir, buat_order_snap):
    order = buat_order_snap()
    payload = _notification(order)
    payload["signature_key"] = "0" * 128

    response = client.post("/api/pembayaran/midtrans/notifikasi", json=payload)

    assert response.status_code == 401
    assert _produk(client, kasir, order["product_id"])["tertahan"] == 2
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        assert payment.status == "menunggu"


def test_malformed_notification_is_rejected(client):
    response = client.post(
        "/api/pembayaran/midtrans/notifikasi",
        json={"order_id": "KV-missing-fields"},
    )

    assert response.status_code == 422


def test_non_ascii_signature_is_rejected_without_server_error(
    client, buat_order_snap
):
    order = buat_order_snap()
    payload = _notification(order)
    payload["signature_key"] = "é" * 128

    response = client.post("/api/pembayaran/midtrans/notifikasi", json=payload)

    assert response.status_code == 401


def test_unknown_order_is_rejected(client):
    payload = _notification({"order_id": "KV-unknown", "amount": 2000})

    response = client.post("/api/pembayaran/midtrans/notifikasi", json=payload)

    assert response.status_code == 404


def test_notification_order_and_amount_must_match(client, kasir, buat_order_snap):
    order = buat_order_snap()
    payload = _notification(order, gross_amount=order["amount"] + 1)

    response = client.post("/api/pembayaran/midtrans/notifikasi", json=payload)

    assert response.status_code == 409
    assert _produk(client, kasir, order["product_id"])["tertahan"] == 2


def test_success_status_requires_status_code_200(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    _set_provider_status(monkeypatch, "menunggu", order["order_id"], order["amount"])

    response = client.post(
        "/api/pembayaran/midtrans/notifikasi",
        json=_notification(order, status_code="201"),
    )

    assert response.status_code == 200
    assert _produk(client, kasir, order["product_id"])["stok"] == 10
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        assert payment.status == "menunggu"


def test_success_status_requires_accepted_fraud_status_when_present(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    _set_provider_status(monkeypatch, "menunggu", order["order_id"], order["amount"])

    response = client.post(
        "/api/pembayaran/midtrans/notifikasi",
        json=_notification(order, fraud_status="deny"),
    )

    assert response.status_code == 200
    assert _produk(client, kasir, order["product_id"])["stok"] == 10
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        assert payment.status == "menunggu"


def test_capture_without_fraud_status_is_successful(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    _set_provider_status(monkeypatch, "berhasil", order["order_id"], order["amount"])

    response = client.post(
        "/api/pembayaran/midtrans/notifikasi",
        json=_notification(order, transaction_status="capture"),
    )

    assert response.status_code == 200
    assert _produk(client, kasir, order["product_id"])["stok"] == 8
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        assert payment.status == "berhasil"


def test_success_notification_is_verified_with_provider_status(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    _set_provider_status(monkeypatch, "menunggu", order["order_id"], order["amount"])

    response = client.post(
        "/api/pembayaran/midtrans/notifikasi",
        json=_notification(order),
    )

    assert response.status_code == 200
    assert _produk(client, kasir, order["product_id"])["stok"] == 10
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        assert payment.status == "menunggu"


@pytest.mark.parametrize("mismatch", ["order_id", "gross_amount"])
def test_provider_status_mismatch_keeps_hold(client, kasir, buat_order_snap, monkeypatch, mismatch):
    order = buat_order_snap()
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        payment.kedaluwarsa_pada = datetime.now() - timedelta(seconds=1)
        db.commit()
    provider_order_id = "KV-different-order" if mismatch == "order_id" else order["order_id"]
    provider_amount = order["amount"] + 1 if mismatch == "gross_amount" else order["amount"]
    _set_provider_status(monkeypatch, "kedaluwarsa", provider_order_id, provider_amount)

    response = client.get(f"/api/pembayaran/{order['id']}/status", headers=kasir)

    assert response.status_code == 503
    assert _produk(client, kasir, order["product_id"])["tertahan"] == 2
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        assert payment.status == "menunggu"


def test_status_endpoint_surfaces_provider_failure_without_releasing_hold(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    monkeypatch.setattr(
        pembayaran_midtrans,
        "ambil_status",
        lambda _order_id: (_ for _ in ()).throw(
            pembayaran_midtrans.MidtransProviderError("provider-test-secret")
        ),
    )

    response = client.get(f"/api/pembayaran/{order['id']}/status", headers=kasir)

    assert response.status_code == 503
    assert "provider-test-secret" not in response.text
    assert _produk(client, kasir, order["product_id"])["tertahan"] == 2


def test_checkout_continues_with_unheld_stock_when_reconciliation_fails(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        payment.kedaluwarsa_pada = datetime.now() - timedelta(seconds=1)
        db.commit()
    monkeypatch.setattr(
        pembayaran_midtrans,
        "ambil_status",
        lambda _order_id: (_ for _ in ()).throw(
            pembayaran_midtrans.MidtransProviderError("provider-test-secret")
        ),
    )

    response = client.post(
        "/api/transaksi",
        headers=kasir,
        json={"item": [{"produk_id": order["product_id"], "jumlah": 8}], "uang_diterima": 8000},
    )

    assert response.status_code == 201, response.text
    product = _produk(client, kasir, order["product_id"])
    assert product["stok"] == 2
    assert product["tertahan"] == 2


def test_status_endpoint_requires_owner_or_admin(client, admin, kasir, buat_order_snap, monkeypatch):
    order = buat_order_snap()
    _set_provider_status(monkeypatch, "menunggu", order["order_id"], order["amount"])
    owner_response = client.get(f"/api/pembayaran/{order['id']}/status", headers=kasir)
    admin_response = client.get(f"/api/pembayaran/{order['id']}/status", headers=admin)

    created = client.post(
        "/api/pengguna",
        headers=admin,
        json={
            "nama": "Kasir lain",
            "nama_pengguna": f"other_{uuid.uuid4().hex[:10]}",
            "kata_sandi": "rahasia1",
        },
    )
    assert created.status_code == 201, created.text
    login = client.post(
        "/api/auth/login",
        json={
            "nama_pengguna": created.json()["nama_pengguna"],
            "kata_sandi": "rahasia1",
        },
    )
    assert login.status_code == 200
    other_response = client.get(
        f"/api/pembayaran/{order['id']}/status",
        headers={"Authorization": f"Bearer {login.json()['token']}"},
    )

    assert owner_response.status_code == 200
    assert admin_response.status_code == 200
    assert owner_response.json() == {
        "id": order["id"],
        "status": "menunggu_pembayaran",
        "payment_status": "menunggu",
    }
    assert other_response.status_code == 404


def test_success_notification_decrements_stock_once(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    _set_provider_status(monkeypatch, "berhasil", order["order_id"], order["amount"])

    response = client.post(
        "/api/pembayaran/midtrans/notifikasi",
        json=_notification(order),
    )

    assert response.status_code == 200
    assert _produk(client, kasir, order["product_id"])["stok"] == 8
    assert _produk(client, kasir, order["product_id"])["tertahan"] == 0
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        assert payment.status == "berhasil"
        assert payment.transaksi.status == "selesai"


def test_duplicate_success_notification_is_idempotent(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    _set_provider_status(monkeypatch, "berhasil", order["order_id"], order["amount"])
    payload = _notification(order)

    first = client.post("/api/pembayaran/midtrans/notifikasi", json=payload)
    duplicate = client.post("/api/pembayaran/midtrans/notifikasi", json=payload)

    assert first.status_code == duplicate.status_code == 200
    assert _produk(client, kasir, order["product_id"])["stok"] == 8
    with SessionLocal() as db:
        assert db.query(ReservasiStok).filter_by(transaksi_id=order["id"]).count() == 0


def test_late_failure_does_not_overwrite_settlement(
    client, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    _set_provider_status(monkeypatch, "berhasil", order["order_id"], order["amount"])
    success = client.post(
        "/api/pembayaran/midtrans/notifikasi",
        json=_notification(order),
    )
    _set_provider_status(monkeypatch, "berhasil", order["order_id"], order["amount"])
    late_failure = client.post(
        "/api/pembayaran/midtrans/notifikasi",
        json=_notification(order, transaction_status="expire"),
    )

    assert success.status_code == late_failure.status_code == 200
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        assert payment.status == "berhasil"
        assert payment.transaksi.status == "selesai"


def test_success_notification_rechecks_if_payment_turns_terminal_before_lock(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    apply_status = transaksi_svc.terapkan_status_midtrans
    terminal_applied = []

    def race_apply(db, order_id, status, **kwargs):
        if status.status == "berhasil" and not terminal_applied:
            apply_status(
                db,
                order_id,
                pembayaran_midtrans.ProviderStatus(
                    "kedaluwarsa",
                    "qris",
                    order_id,
                    Decimal(order["amount"]),
                    "provider-transaction-1",
                ),
            )
            terminal_applied.append(True)
        return apply_status(db, order_id, status, **kwargs)

    monkeypatch.setattr(transaksi_svc, "terapkan_status_midtrans", race_apply)
    statuses = iter(("berhasil", "kedaluwarsa"))

    def get_provider_status(_order_id):
        return pembayaran_midtrans.ProviderStatus(
            next(statuses),
            "qris",
            order["order_id"],
            Decimal(order["amount"]),
            "provider-transaction-1",
        )

    monkeypatch.setattr(pembayaran_midtrans, "ambil_status", get_provider_status)

    response = client.post(
        "/api/pembayaran/midtrans/notifikasi",
        json=_notification(order),
    )

    assert response.status_code == 200
    assert _produk(client, kasir, order["product_id"])["stok"] == 10
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        assert payment.status == "kedaluwarsa"


def test_expired_or_uncertain_hold_releases_only_after_provider_confirmation(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        payment.kedaluwarsa_pada = datetime.now() - timedelta(seconds=1)
        payment.snap_session_status = "perlu_verifikasi"
        db.commit()
    _set_provider_status(monkeypatch, "menunggu", order["order_id"], order["amount"])

    pending = client.get(f"/api/pembayaran/{order['id']}/status", headers=kasir)

    assert pending.status_code == 200
    assert pending.json()["payment_status"] == "menunggu"
    assert _produk(client, kasir, order["product_id"])["tertahan"] == 2

    _set_provider_status(monkeypatch, "kedaluwarsa", order["order_id"], order["amount"])
    expired = client.get(f"/api/pembayaran/{order['id']}/status", headers=kasir)

    assert expired.status_code == 200
    assert expired.json()["payment_status"] == "kedaluwarsa"
    assert _produk(client, kasir, order["product_id"])["tertahan"] == 0


def test_new_transaction_reconciles_expired_hold_before_stock_check(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap()
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        payment.kedaluwarsa_pada = datetime.now() - timedelta(seconds=1)
        db.commit()
    _set_provider_status(monkeypatch, "kedaluwarsa", order["order_id"], order["amount"])

    response = client.post(
        "/api/transaksi",
        headers=kasir,
        json={"item": [{"produk_id": order["product_id"], "jumlah": 9}], "uang_diterima": 9000},
    )

    assert response.status_code == 201, response.text
    assert _produk(client, kasir, order["product_id"])["stok"] == 1


def test_idempotent_checkout_retry_reconciles_uncertain_payment(
    client, kasir, buat_order_snap, monkeypatch
):
    order = buat_order_snap(idempotency_key="midtrans-uncertain-retry")
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        payment.kedaluwarsa_pada = datetime.now() - timedelta(seconds=1)
        payment.snap_session_status = "perlu_verifikasi"
        payment.snap_token = None
        payment.snap_redirect_url = None
        db.commit()
    _set_provider_status(monkeypatch, "kedaluwarsa", order["order_id"], order["amount"])

    retry = client.post(
        "/api/transaksi",
        headers=order["headers"],
        json=order["payload"],
    )

    assert retry.status_code == 409
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=order["order_id"]).one()
        assert payment.status == "kedaluwarsa"
        assert db.query(ReservasiStok).filter_by(transaksi_id=order["id"]).count() == 0
