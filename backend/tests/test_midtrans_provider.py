import os
from pathlib import Path
import subprocess
import sys
from decimal import Decimal

import pytest

from app.database import SessionLocal
from app.models import Pembayaran, Pengguna, ReservasiStok, Transaksi
from app.schemas import TransaksiIn
from app.services import pembayaran_midtrans
from app.services import transaksi as transaksi_svc


BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_sdk_selects_the_sandbox_snap_url(monkeypatch):
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_SERVER_KEY", "sandbox-secret")
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_CLIENT_KEY", "sandbox-client")

    client = pembayaran_midtrans._client()

    assert client.api_config.is_production is False
    assert client.api_config.get_snap_base_url() == "https://app.sandbox.midtrans.com/snap/v1"


class FakeSnap:
    def __init__(self, response=None, error=None):
        self.response = response or {"token": "snap-token", "redirect_url": "https://sandbox.example/checkout"}
        self.error = error
        self.parameters = None

    def create_transaction(self, parameters):
        self.parameters = parameters
        if self.error:
            raise self.error
        return self.response


def test_snap_uses_sandbox_configuration_and_integer_amount(monkeypatch):
    instances = []

    class Snap(FakeSnap):
        def __init__(self, **kwargs):
            super().__init__()
            self.config = kwargs
            instances.append(self)

    monkeypatch.setattr(pembayaran_midtrans.midtransclient, "Snap", Snap)
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_SERVER_KEY", "sandbox-secret")
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_CLIENT_KEY", "sandbox-client")
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_IS_PRODUCTION", False)

    session = pembayaran_midtrans.buat_snap(
        "KV-42-stable", 4200, [{"id": "p1", "price": 1400, "quantity": 3, "name": "Produk"}]
    )

    assert instances[0].config == {
        "is_production": False,
        "server_key": "sandbox-secret",
        "client_key": "sandbox-client",
    }
    assert instances[0].parameters["transaction_details"] == {
        "order_id": "KV-42-stable",
        "gross_amount": 4200,
    }
    assert isinstance(instances[0].parameters["transaction_details"]["gross_amount"], int)
    assert session.token == "snap-token"
    assert session.redirect_url == "https://sandbox.example/checkout"


def test_snap_rejects_live_mode_at_startup():
    env = os.environ.copy()
    env["KV_MIDTRANS_IS_PRODUCTION"] = "1"
    result = subprocess.run(
        [sys.executable, "-c", "import app.config"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )

    assert result.returncode != 0
    assert "Sandbox" in result.stderr


def test_missing_server_key_fails_only_when_snap_is_requested(monkeypatch):
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_SERVER_KEY", "")

    with pytest.raises(pembayaran_midtrans.MidtransConfigurationError, match="Server Key"):
        pembayaran_midtrans.buat_snap("KV-42-stable", 4200, [])


def test_provider_failure_is_reported_without_echoing_provider_details(monkeypatch):
    secret = "sandbox-secret"
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_SERVER_KEY", secret)
    monkeypatch.setattr(
        pembayaran_midtrans.midtransclient,
        "Snap",
        lambda **_kwargs: FakeSnap(error=RuntimeError(f"request failed with {secret}")),
    )

    with pytest.raises(pembayaran_midtrans.MidtransProviderError) as error:
        pembayaran_midtrans.buat_snap("KV-42-stable", 4200, [])

    assert secret not in str(error.value)


@pytest.mark.parametrize(
    ("response", "expected"),
    [
        ({"transaction_status": "settlement", "payment_type": "qris"}, "berhasil"),
        ({"transaction_status": "capture", "fraud_status": "accept"}, "berhasil"),
        ({"transaction_status": "capture", "fraud_status": "challenge"}, "menunggu"),
        ({"transaction_status": "pending"}, "menunggu"),
        ({"transaction_status": "deny"}, "gagal"),
        ({"transaction_status": "cancel"}, "gagal"),
        ({"transaction_status": "expire"}, "kedaluwarsa"),
        ({"transaction_status": "unexpected"}, "menunggu"),
        (None, "menunggu"),
    ],
)
def test_provider_status_maps_conservatively(monkeypatch, response, expected):
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_SERVER_KEY", "sandbox-secret")

    class Transactions:
        def status(self, order_id):
            assert order_id == "KV-42-stable"
            return response

    monkeypatch.setattr(
        pembayaran_midtrans.midtransclient,
        "Snap",
        lambda **_kwargs: type("Client", (), {"transactions": Transactions()})(),
    )

    status = pembayaran_midtrans.ambil_status("KV-42-stable")

    assert status.status == expected
    expected_type = response.get("payment_type") if isinstance(response, dict) else None
    assert status.payment_type == expected_type


def test_provider_status_preserves_order_amount_and_provider_transaction_id(monkeypatch):
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_SERVER_KEY", "sandbox-secret")

    class Transactions:
        def status(self, order_id):
            assert order_id == "KV-42-stable"
            return {
                "order_id": order_id,
                "gross_amount": "4200.00",
                "transaction_status": "settlement",
                "payment_type": "qris",
                "transaction_id": "provider-transaction-42",
            }

    monkeypatch.setattr(
        pembayaran_midtrans.midtransclient,
        "Snap",
        lambda **_kwargs: type("Client", (), {"transactions": Transactions()})(),
    )

    status = pembayaran_midtrans.ambil_status("KV-42-stable")

    assert status.order_id == "KV-42-stable"
    assert status.gross_amount == Decimal("4200.00")
    assert status.provider_transaction_id == "provider-transaction-42"


def test_refund_request_returns_identifier_and_pending_state(monkeypatch):
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_SERVER_KEY", "sandbox-secret")
    calls = []

    class Transactions:
        def refund(self, order_id, parameters):
            calls.append((order_id, parameters))
            return {"refund_key": "refund-42", "status_code": "200"}

    monkeypatch.setattr(
        pembayaran_midtrans.midtransclient,
        "Snap",
        lambda **_kwargs: type("Client", (), {"transactions": Transactions()})(),
    )

    refund = pembayaran_midtrans.minta_refund("KV-42-stable", 4200, "return", "refund-42")

    assert calls == [
        ("KV-42-stable", {"amount": 4200, "reason": "return", "refund_key": "refund-42"})
    ]
    assert refund.refund_id == "refund-42"
    assert refund.status == "menunggu"


@pytest.fixture
def buat_produk(client, admin):
    dibuat = []

    def create_product(nama, harga):
        response = client.post(
            "/api/produk",
            headers=admin,
            json={"nama": nama, "nama_kelas": nama, "harga": harga, "stok": 8},
        )
        assert response.status_code == 201, response.text
        product = response.json()
        dibuat.append(product["id"])
        return product

    yield create_product
    for product_id in dibuat:
        client.delete(f"/api/produk/{product_id}", headers=admin)


def test_snap_checkout_retry_reuses_persisted_session_and_never_exposes_server_key(
    client, kasir, buat_produk, monkeypatch
):
    product_id = buat_produk("uji_midtrans_retry", 1400)["id"]
    calls = []

    def buat_snap(order_id, gross_amount, item_details):
        calls.append((order_id, gross_amount, item_details))
        return pembayaran_midtrans.SnapSession(
            token="snap-token",
            redirect_url="https://sandbox.example/checkout",
        )

    monkeypatch.setattr(pembayaran_midtrans, "buat_snap", buat_snap)
    monkeypatch.setattr(pembayaran_midtrans.config, "MIDTRANS_SERVER_KEY", "sandbox-secret")
    headers = {**kasir, "Idempotency-Key": "midtrans-retry-key-1"}
    payload = {"item": [{"produk_id": product_id, "jumlah": 3}], "metode_bayar": "midtrans_snap"}

    first = client.post("/api/transaksi", headers=headers, json=payload)
    retry = client.post("/api/transaksi", headers=headers, json=payload)

    assert first.status_code == retry.status_code == 201
    assert first.json()["payment_status"] == retry.json()["payment_status"] == "menunggu"
    assert first.json()["token"] == retry.json()["token"] == "snap-token"
    assert first.json()["redirect_url"] == retry.json()["redirect_url"] == "https://sandbox.example/checkout"
    assert first.json()["pembayaran"]["status"] == retry.json()["pembayaran"]["status"] == "menunggu"
    assert len(calls) == 1
    assert "sandbox-secret" not in first.text
    assert "server_key" not in first.text.lower()


def test_zero_total_snap_order_is_rejected_before_creating_pending_payment(client, kasir, buat_produk):
    product_id = buat_produk("uji_midtrans_zero", 0)["id"]

    response = client.post(
        "/api/transaksi",
        headers=kasir,
        json={
            "item": [{"produk_id": product_id, "jumlah": 1}],
            "metode_bayar": "midtrans_snap",
        },
    )

    assert response.status_code == 400
    assert "lebih besar dari nol" in response.json()["detail"]


def test_provider_checkout_failure_keeps_pending_transaction_and_hold(client, kasir, buat_produk, monkeypatch):
    product_id = buat_produk("uji_midtrans_failure", 1400)["id"]
    monkeypatch.setattr(
        pembayaran_midtrans,
        "buat_snap",
        lambda *_args: (_ for _ in ()).throw(pembayaran_midtrans.MidtransProviderError("Snap gagal")),
    )

    response = client.post(
        "/api/transaksi",
        headers=kasir,
        json={"item": [{"produk_id": product_id, "jumlah": 2}], "metode_bayar": "midtrans_snap"},
    )

    assert response.status_code == 502
    transactions = client.get("/api/transaksi?status=menunggu_pembayaran", headers=kasir).json()
    pending = next(transaction for transaction in transactions if transaction["item"][0]["produk_id"] == product_id)
    assert pending["pembayaran"]["status"] == "menunggu"
    product = next(item for item in client.get("/api/produk", headers=kasir).json() if item["id"] == product_id)
    assert product["stok"] == 8
    assert product["tertahan"] == 2


def test_timeout_marks_checkout_for_verification_and_retry_does_not_call_provider(
    client, kasir, buat_produk, monkeypatch
):
    product_id = buat_produk("uji_midtrans_timeout", 1400)["id"]
    calls = []

    def timeout(order_id, *_args):
        calls.append(order_id)
        raise pembayaran_midtrans.MidtransProviderError("timeout fake-server-secret")

    monkeypatch.setattr(pembayaran_midtrans, "buat_snap", timeout)
    headers = {**kasir, "Idempotency-Key": "midtrans-timeout-key-1"}
    payload = {"item": [{"produk_id": product_id, "jumlah": 2}], "metode_bayar": "midtrans_snap"}

    first = client.post("/api/transaksi", headers=headers, json=payload)
    retry = client.post("/api/transaksi", headers=headers, json=payload)

    assert first.status_code == 502
    assert "fake-server-secret" not in first.text
    assert "verifikasi" in first.json()["detail"].lower()
    assert retry.status_code == 409
    assert calls and len(calls) == 1
    with SessionLocal() as db:
        payment = db.query(Pembayaran).filter_by(provider_order_id=calls[0]).one()
        assert payment.snap_session_status == "perlu_verifikasi"
        assert payment.transaksi.status == "menunggu_pembayaran"
        assert db.query(ReservasiStok).filter_by(transaksi_id=payment.transaksi_id).count() == 1


def test_requesting_checkout_after_process_crash_refuses_a_second_provider_call(
    client, kasir, buat_produk, monkeypatch
):
    product_id = buat_produk("uji_midtrans_crash", 1400)["id"]
    key = "midtrans-crash-key-1"
    payload = {"item": [{"produk_id": product_id, "jumlah": 1}], "metode_bayar": "midtrans_snap"}
    with SessionLocal() as db:
        cashier = db.query(Pengguna).filter_by(nama_pengguna="kasir").one()
        transaction = transaksi_svc.buat(db, cashier, TransaksiIn.model_validate(payload), key)
        payment = transaction.pembayaran
        payment.snap_session_status = "meminta"
        db.commit()

    calls = []
    monkeypatch.setattr(
        pembayaran_midtrans,
        "buat_snap",
        lambda *args: calls.append(args) or pembayaran_midtrans.SnapSession("token", "https://sandbox.example"),
    )

    response = client.post(
        "/api/transaksi",
        headers={**kasir, "Idempotency-Key": key},
        json=payload,
    )

    assert response.status_code == 409
    assert calls == []
    with SessionLocal() as db:
        payment = db.get(Pembayaran, payment.id)
        assert payment.snap_session_status == "meminta"


def test_concurrent_retry_during_provider_call_cannot_claim_again(
    client, kasir, buat_produk, monkeypatch
):
    product_id = buat_produk("uji_midtrans_concurrent", 1400)["id"]
    calls = []
    concurrent_responses = []
    headers = {**kasir, "Idempotency-Key": "midtrans-concurrent-key"}
    payload = {"item": [{"produk_id": product_id, "jumlah": 1}], "metode_bayar": "midtrans_snap"}

    def create_snap(*args):
        calls.append(args)
        if len(calls) == 1:
            concurrent_responses.append(client.post("/api/transaksi", headers=headers, json=payload))
        return pembayaran_midtrans.SnapSession("snap-token", "https://sandbox.example/checkout")

    monkeypatch.setattr(pembayaran_midtrans, "buat_snap", create_snap)

    response = client.post("/api/transaksi", headers=headers, json=payload)

    assert response.status_code == 201
    assert len(calls) == 1
    assert concurrent_responses[0].status_code == 409
