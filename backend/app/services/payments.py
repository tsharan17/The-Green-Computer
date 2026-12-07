"""The optional "buy me a coffee": one fixed ₹90 contribution through Razorpay.

The server decides the amount (9000 paise, INR) and creates the Razorpay order with the secret key;
the browser only ever gets the order id and the public key id. A payment is recorded only after the
server has (1) checked Razorpay's signature over `order_id|payment_id` with the secret key, and
(2) fetched the order and the payment from Razorpay and found our purpose, the exact amount and
currency, and a successful status. Webhooks are checked with HMAC-SHA256 over the raw body and
handled once per event id. Card, UPI and bank details never reach this server.

Configuration (environment only): RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET, RAZORPAY_WEBHOOK_SECRET.
Without the first two the feature is off and the UI hides it.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import ContributionRow, PaymentEventRow

log = logging.getLogger("green_computer.payments")

AMOUNT_PAISE = 9000  # ₹90, fixed: nothing the browser sends can change it
CURRENCY = "INR"
PURPOSE = "coffee"
API = "https://api.razorpay.com/v1"
TIMEOUT_S = 10.0
# Tests replace this with httpx.MockTransport; production uses the real network.
TRANSPORT: httpx.BaseTransport | None = None

ORDER_ID = re.compile(r"^order_[A-Za-z0-9]{6,32}$")
PAYMENT_ID = re.compile(r"^pay_[A-Za-z0-9]{6,32}$")
SIGNATURE = re.compile(r"^[0-9a-f]{64}$")


class PaymentError(Exception):
    """Something the person can be told; `status` is the HTTP status to answer with."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


@dataclass(frozen=True)
class Keys:
    key_id: str
    key_secret: str
    webhook_secret: str

    @property
    def live(self) -> bool:
        return self.key_id.startswith("rzp_live_")


def keys() -> Keys | None:
    """The configured keys, or None when payments are off."""
    key_id = os.environ.get("RAZORPAY_KEY_ID", "").strip()
    key_secret = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
    if not key_id or not key_secret:
        return None
    return Keys(key_id, key_secret, os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip())


def public_config() -> dict[str, Any]:
    """What the browser may know. Never a secret."""
    k = keys()
    return {
        "enabled": k is not None,
        "key_id": k.key_id if k else None,
        "amount_paise": AMOUNT_PAISE,
        "currency": CURRENCY,
        "test_mode": bool(k and not k.live),
    }


def _client(k: Keys) -> httpx.Client:
    return httpx.Client(base_url=API, auth=(k.key_id, k.key_secret), timeout=TIMEOUT_S, transport=TRANSPORT)


def _call(k: Keys, method: str, path: str, **kw: Any) -> dict[str, Any]:
    try:
        with _client(k) as c:
            r = c.request(method, path, **kw)
    except httpx.HTTPError as e:
        log.warning("razorpay %s %s failed: %s", method, path, type(e).__name__)
        raise PaymentError(502, "Could not reach Razorpay just now. Please try again in a minute.") from e
    if r.status_code >= 400:
        # Razorpay's own error text can name account settings; it goes to the log, not the visitor.
        log.warning("razorpay %s %s answered %s: %s", method, path, r.status_code, r.text[:300])
        raise PaymentError(502, "Razorpay could not complete this step. No money has been taken by this step; please try again.")
    data = r.json()
    if not isinstance(data, dict):
        raise PaymentError(502, "Razorpay sent an unexpected answer. Please try again.")
    return data


def create_order(user_id: int | None) -> dict[str, Any]:
    k = keys()
    if k is None:
        raise PaymentError(404, "Contributions are not set up on this server.")
    order = _call(k, "POST", "/orders", json={
        "amount": AMOUNT_PAISE, "currency": CURRENCY, "receipt": f"coffee-{secrets.token_hex(8)}",
        "notes": {"purpose": PURPOSE, **({"account": str(user_id)} if user_id else {})},
    })  # fmt: skip
    if order.get("amount") != AMOUNT_PAISE or order.get("currency") != CURRENCY or not ORDER_ID.match(str(order.get("id", ""))):
        raise PaymentError(502, "Razorpay sent an unexpected order. Please try again.")
    return {"order_id": order["id"], "amount_paise": AMOUNT_PAISE, "currency": CURRENCY, "key_id": k.key_id,
            "test_mode": not k.live}  # fmt: skip


def checkout_signature_ok(secret: str, order_id: str, payment_id: str, signature: str) -> bool:
    want = hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(want, signature)


def webhook_signature_ok(secret: str, body: bytes, signature: str) -> bool:
    want = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(want, signature or "")


def _ours(payment: dict[str, Any], order: dict[str, Any] | None) -> bool:
    notes = [x.get("notes") for x in (payment, order) if x]
    return any(isinstance(n, dict) and n.get("purpose") == PURPOSE for n in notes)


def _right_amount(entity: dict[str, Any]) -> bool:
    return entity.get("amount") == AMOUNT_PAISE and entity.get("currency") == CURRENCY


def _record(db: Session, payment: dict[str, Any], status: str, source: str, live: bool, user_id: int | None) -> ContributionRow:
    """Insert or advance the one row for this payment id (a retry or a webhook after checkout is a no-op)."""
    row = db.scalar(select(ContributionRow).where(ContributionRow.payment_id == payment["id"]))
    now = datetime.now(UTC)
    if row is None:
        row = ContributionRow(payment_id=payment["id"], order_id=str(payment.get("order_id") or ""),
                              amount_paise=AMOUNT_PAISE, currency=CURRENCY, status=status, source=source,
                              livemode=live, user_id=user_id, created_at=now, updated_at=now)  # fmt: skip
        db.add(row)
        try:
            db.commit()
        except IntegrityError:  # recorded at the same moment by the other path
            db.rollback()
            row = db.scalar(select(ContributionRow).where(ContributionRow.payment_id == payment["id"]))
            assert row is not None
    order_rank = {"authorized": 0, "captured": 1, "refunded": 2}
    if order_rank.get(status, -1) > order_rank.get(row.status, -1):
        row.status, row.updated_at = status, now
        db.commit()
    return row


def verify_checkout(db: Session, order_id: str, payment_id: str, signature: str, user_id: int | None) -> ContributionRow:
    k = keys()
    if k is None:
        raise PaymentError(404, "Contributions are not set up on this server.")
    if not (ORDER_ID.match(order_id) and PAYMENT_ID.match(payment_id) and SIGNATURE.match(signature)):
        raise PaymentError(422, "These payment details are not in Razorpay's format.")
    if not checkout_signature_ok(k.key_secret, order_id, payment_id, signature):
        raise PaymentError(400, "The payment could not be verified. If money left your account, contact us with the payment id.")
    order = _call(k, "GET", f"/orders/{order_id}")
    payment = _call(k, "GET", f"/payments/{payment_id}")
    if payment.get("order_id") != order_id or not _right_amount(order) or not _right_amount(payment) or not _ours(payment, order):
        log.warning("razorpay payment %s does not match a coffee order", payment_id)
        raise PaymentError(400, "This payment does not match a ₹90 contribution order.")
    status = payment.get("status")
    if status == "authorized":
        # Normally Razorpay captures automatically; capture here too so the contribution completes.
        try:
            payment = _call(k, "POST", f"/payments/{payment_id}/capture", json={"amount": AMOUNT_PAISE, "currency": CURRENCY})
            status = payment.get("status", status)
        except PaymentError:
            log.warning("razorpay capture of %s failed; it stays authorized until Razorpay captures it", payment_id)
    if status not in ("authorized", "captured"):
        raise PaymentError(400, "Razorpay reports this payment as not completed.")
    return _record(db, {**payment, "id": payment_id, "order_id": order_id}, str(status), "checkout", k.live, user_id)


# Subscribe to payment.captured, order.paid and refund.processed in the Razorpay dashboard.
HANDLED = {"payment.captured": "captured", "order.paid": "captured", "payment.authorized": "authorized",
           "refund.processed": "refunded"}  # fmt: skip


def handle_webhook(db: Session, body: bytes, signature: str, event_id: str) -> str:
    """Check, de-duplicate and apply one webhook delivery. Returns what happened, for the log."""
    k = keys()
    if k is None or not k.webhook_secret:
        raise PaymentError(404, "Webhooks are not set up on this server.")
    if not webhook_signature_ok(k.webhook_secret, body, signature):
        raise PaymentError(400, "Invalid signature.")
    import json

    try:
        doc = json.loads(body)
    except ValueError as e:
        raise PaymentError(400, "Body is not JSON.") from e
    event = str(doc.get("event", ""))[:60]
    event_id = (event_id or "")[:64]
    if event_id:
        db.add(PaymentEventRow(event_id=event_id, event=event, received_at=datetime.now(UTC)))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return "duplicate"
    status = HANDLED.get(event)
    if status is None:
        return "ignored"
    payload = doc.get("payload") or {}
    payment = ((payload.get("payment") or {}).get("entity")) or {}
    order = ((payload.get("order") or {}).get("entity")) or None
    refund = ((payload.get("refund") or {}).get("entity")) or {}
    if status == "refunded" and not payment.get("id") and refund.get("payment_id"):
        payment = {"id": refund["payment_id"]}  # a refund event may carry only the refund entity
    if not PAYMENT_ID.match(str(payment.get("id", ""))):
        return "ignored"
    if status == "refunded":
        row = db.scalar(select(ContributionRow).where(ContributionRow.payment_id == payment["id"]))
        if row is not None:
            row.status, row.updated_at = "refunded", datetime.now(UTC)
            db.commit()
            return "refunded"
        return "ignored"
    if not _right_amount(payment) or not _ours(payment, order):
        return "not a coffee payment"
    _record(db, payment, status, "webhook", k.live, None)
    return status
