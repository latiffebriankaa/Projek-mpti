"""Adapter Midtrans Snap untuk lingkungan Sandbox saja."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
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
    order_id: str | None = None
    gross_amount: Decimal | None = None
    provider_transaction_id: str | None = None
    refund_status: str | None = None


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


def normalisasi_status(response: Any, is_notification: bool = False) -> ProviderStatus:
    if not isinstance(response, dict):
        return ProviderStatus("menunggu", None)
    transaction_status = response.get("transaction_status")
    fraud_status = response.get("fraud_status")
    success_status_valid = (
        (not is_notification or response.get("status_code") == "200")
        and (fraud_status is None or fraud_status == "accept")
    )
    if transaction_status == "settlement":
        status = "berhasil" if success_status_valid else "menunggu"
    elif transaction_status == "capture":
        status = "berhasil" if success_status_valid else "menunggu"
    elif transaction_status == "refund":
        status = "berhasil" if (not is_notification or response.get("status_code") == "200") else "menunggu"
    elif transaction_status == "pending":
        status = "menunggu"
    elif transaction_status in ("deny", "cancel"):
        status = "gagal"
    elif transaction_status == "expire":
        status = "kedaluwarsa"
    else:
        status = "menunggu"
    refund_status = None
    refunds = response.get("refunds")
    if isinstance(refunds, list):
        for entry in refunds:
            if isinstance(entry, dict):
                entry_status = entry.get("refund_status")
                if entry_status in ("success", "completed"):
                    refund_status = "berhasil"
                    break
                if entry_status in ("failure", "failed"):
                    refund_status = "gagal"
    if refund_status is None and transaction_status == "refund" and (
        not is_notification or response.get("status_code") == "200"
    ):
        refund_status = "berhasil"
    payment_type = response.get("payment_type")
    order_id = response.get("order_id")
    transaction_id = response.get("transaction_id")
    raw_amount = response.get("gross_amount")
    gross_amount = None
    if isinstance(raw_amount, (str, int)) and not isinstance(raw_amount, bool):
        try:
            parsed_amount = Decimal(str(raw_amount))
        except InvalidOperation:
            pass
        else:
            if parsed_amount.is_finite():
                gross_amount = parsed_amount
    return ProviderStatus(
        status=status,
        payment_type=payment_type if isinstance(payment_type, str) else None,
        order_id=order_id if isinstance(order_id, str) else None,
        gross_amount=gross_amount,
        provider_transaction_id=transaction_id if isinstance(transaction_id, str) else None,
        refund_status=refund_status,
    )


def ambil_status(order_id: str) -> ProviderStatus:
    response = _provider_call(lambda: _client().transactions.status(order_id))
    return normalisasi_status(response)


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
