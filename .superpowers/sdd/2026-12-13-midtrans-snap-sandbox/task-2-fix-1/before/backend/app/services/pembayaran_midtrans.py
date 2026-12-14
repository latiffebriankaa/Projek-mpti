"""Adapter Midtrans Snap untuk lingkungan Sandbox saja."""
from dataclasses import dataclass
from typing import Any

import midtransclient

from .. import config


class MidtransConfigurationError(RuntimeError):
    pass


class MidtransProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class SnapSession:
    token: str
    redirect_url: str


@dataclass(frozen=True)
class ProviderStatus:
    status: str
    payment_type: str | None


@dataclass(frozen=True)
class ProviderRefund:
    refund_id: str | None
    status: str


def _client():
    if config.MIDTRANS_IS_PRODUCTION:
        raise MidtransConfigurationError("Midtrans Live mode dinonaktifkan; gunakan Sandbox")
    if not config.MIDTRANS_SERVER_KEY:
        raise MidtransConfigurationError(
            "Midtrans Server Key (KV_MIDTRANS_SERVER_KEY) wajib diisi untuk checkout Snap"
        )
    return midtransclient.Snap(
        is_production=False,
        server_key=config.MIDTRANS_SERVER_KEY,
        client_key=config.MIDTRANS_CLIENT_KEY,
    )


def _provider_call(call):
    try:
        return call()
    except MidtransConfigurationError:
        raise
    except Exception:
        raise MidtransProviderError("Permintaan ke Midtrans gagal") from None


def buat_snap(order_id: str, gross_amount: int, item_details: list[dict[str, Any]]) -> SnapSession:
    if not isinstance(order_id, str) or not order_id:
        raise ValueError("order_id harus berupa teks yang tidak kosong")
    if isinstance(gross_amount, bool) or not isinstance(gross_amount, int) or gross_amount < 1:
        raise ValueError("gross_amount harus berupa bilangan bulat positif")
    response = _provider_call(lambda: _client().create_transaction({
        "transaction_details": {"order_id": order_id, "gross_amount": gross_amount},
        "item_details": item_details,
    }))
    try:
        token = response["token"]
        redirect_url = response["redirect_url"]
    except (KeyError, TypeError) as exc:
        raise MidtransProviderError("Midtrans mengembalikan respons checkout yang tidak valid") from exc
    if not isinstance(token, str) or not token or not isinstance(redirect_url, str) or not redirect_url:
        raise MidtransProviderError("Midtrans mengembalikan respons checkout yang tidak valid")
    return SnapSession(token=token, redirect_url=redirect_url)


def _status(response: Any) -> ProviderStatus:
    if not isinstance(response, dict):
        return ProviderStatus("menunggu", None)
    transaction_status = response.get("transaction_status")
    if transaction_status == "settlement":
        status = "berhasil"
    elif transaction_status == "capture":
        status = "berhasil" if response.get("fraud_status") == "accept" else "menunggu"
    elif transaction_status == "pending":
        status = "menunggu"
    elif transaction_status in ("deny", "cancel"):
        status = "gagal"
    elif transaction_status == "expire":
        status = "kedaluwarsa"
    else:
        status = "menunggu"
    payment_type = response.get("payment_type")
    return ProviderStatus(status, payment_type if isinstance(payment_type, str) else None)


def ambil_status(order_id: str) -> ProviderStatus:
    response = _provider_call(lambda: _client().transactions.status(order_id))
    return _status(response)


def minta_refund(order_id: str, amount: int, reason: str, refund_key: str) -> ProviderRefund:
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 1:
        raise ValueError("amount harus berupa bilangan bulat positif")
    response = _provider_call(lambda: _client().transactions.refund(order_id, {
        "amount": amount,
        "reason": reason,
        "refund_key": refund_key,
    }))
    if not isinstance(response, dict):
        raise MidtransProviderError("Midtrans mengembalikan respons refund yang tidak valid")
    refund_id = response.get("refund_key") or response.get("refund_id")
    refund_status = response.get("refund_status")
    if refund_status in ("success", "completed"):
        status = "berhasil"
    elif refund_status in ("failure", "failed"):
        status = "gagal"
    else:
        status = "menunggu"
    return ProviderRefund(str(refund_id) if refund_id else None, status)
