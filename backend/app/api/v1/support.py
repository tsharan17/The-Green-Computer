"""Public beta: feedback from the site, the optional ₹90 "buy me a coffee", and the operator's view.

Feedback and contributions are written by anyone (signed in or not), rate limited per address, and
read only by the operator with the admin token (GC_ADMIN_TOKEN, 32+ characters). There is no list
of other people's feedback or payments for anyone else.
"""

from __future__ import annotations

import hmac
import logging
import os
import re
import secrets
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.auth import _csrf
from app.auth.deps import Ctx, get_db, optional_ctx
from app.db.models import ContributionRow, FeedbackRow
from app.security import _int_env, _limit, raw_body
from app.services import payments

router = APIRouter(tags=["public beta"])
log = logging.getLogger("green_computer.support")

KINDS = ("bug", "feature", "performance", "ui", "general")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EMAIL = re.compile(r"^[^@\s<>\"']{1,64}@[^@\s<>\"']{1,190}\.[A-Za-z]{2,24}$")
_URL = re.compile(r"https?://|www\.", re.IGNORECASE)


def _clean(text: str, keep_newlines: bool) -> str:
    text = _CONTROL.sub("", text.replace("\r\n", "\n"))
    if not keep_newlines:
        text = " ".join(text.split())
    return text.strip()


class FeedbackIn(BaseModel):
    kind: Literal["bug", "feature", "performance", "ui", "general"]
    message: str = Field(max_length=4000)
    rating: int | None = Field(None, ge=1, le=5)
    name: str = Field("", max_length=80)
    email: str = Field("", max_length=254)
    page: str = Field("", max_length=200)
    website: str = Field("", max_length=200)  # left empty by people; bots fill every field


@router.post("/feedback", dependencies=[Depends(_csrf)], status_code=201)
def send_feedback(body: FeedbackIn, request: Request, ctx: Ctx | None = Depends(optional_ctx),
                  db: Session = Depends(get_db)) -> dict[str, Any]:  # fmt: skip
    _limit(request, "feedback", _int_env("GC_FEEDBACK_PER_10MIN", 5, 5), 600.0, "feedback messages")
    _limit(request, "feedback-day", _int_env("GC_FEEDBACK_PER_DAY", 20, 20), 86400.0, "feedback messages")
    thanks = "Thank you for helping us improve Green Computer. Your feedback has been received!"
    public_id = f"FB-{secrets.token_hex(4).upper()}"
    if body.website.strip():  # the hidden field: answer as usual, keep nothing
        return {"id": public_id, "message": thanks}
    message = _clean(body.message, keep_newlines=True)
    if len(message) < 10:
        raise HTTPException(422, "Please describe your feedback in at least 10 characters.")
    if len(_URL.findall(message)) > 5:
        raise HTTPException(422, "Please include at most 5 links.")
    email = _clean(body.email, keep_newlines=False).lower()
    if email and not _EMAIL.match(email):
        raise HTTPException(422, "That email address does not look right. Leave it empty if you prefer.")
    page = body.page.strip()
    page = page if re.fullmatch(r"[#/][\w\-/#?=&.%]*", page) else ""
    db.add(FeedbackRow(public_id=public_id, kind=body.kind, message=message, rating=body.rating,
                       name=_clean(body.name, keep_newlines=False), email=email, page=page,
                       user_id=ctx.user.id if ctx else None, created_at=datetime.now(UTC)))  # fmt: skip
    db.commit()
    return {"id": public_id, "message": thanks}


# ---- buy me a coffee ---------------------------------------------------------------------


@router.get("/support/coffee")
def coffee_config() -> dict[str, Any]:
    """Whether contributions are on, the fixed amount and the public key id. Never a secret."""
    return payments.public_config()


def _payment_error(e: payments.PaymentError) -> HTTPException:
    return HTTPException(e.status, e.message)


@router.post("/support/coffee/order", dependencies=[Depends(_csrf)])
def coffee_order(request: Request, ctx: Ctx | None = Depends(optional_ctx)) -> dict[str, Any]:
    """Create a Razorpay order for exactly ₹90. Takes no amount: the server sets it."""
    _limit(request, "coffee-order", _int_env("GC_COFFEE_ORDERS_PER_HOUR", 10, 10), 3600.0, "payment attempts")
    try:
        return payments.create_order(ctx.user.id if ctx else None)
    except payments.PaymentError as e:
        raise _payment_error(e) from e


class CoffeeVerifyIn(BaseModel):
    razorpay_order_id: str = Field(max_length=40)
    razorpay_payment_id: str = Field(max_length=40)
    razorpay_signature: str = Field(max_length=128)


@router.post("/support/coffee/verify", dependencies=[Depends(_csrf)])
def coffee_verify(body: CoffeeVerifyIn, request: Request, ctx: Ctx | None = Depends(optional_ctx),
                  db: Session = Depends(get_db)) -> dict[str, Any]:  # fmt: skip
    """Check what Checkout returned with Razorpay itself, then record the contribution."""
    _limit(request, "coffee-verify", 30, 3600.0, "payment checks")
    try:
        row = payments.verify_checkout(db, body.razorpay_order_id, body.razorpay_payment_id,
                                       body.razorpay_signature, ctx.user.id if ctx else None)  # fmt: skip
    except payments.PaymentError as e:
        raise _payment_error(e) from e
    return {"ok": True, "payment_id": row.payment_id, "status": row.status,
            "message": "Thank you for supporting Green Computer!"}  # fmt: skip


@router.post("/support/coffee/webhook", include_in_schema=False)
async def coffee_webhook(request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    """Razorpay's server calls this. Proven by the HMAC signature, so it needs no session or CSRF."""
    _limit(request, "coffee-webhook", 600, 3600.0, "webhook calls")
    body = await raw_body(request)
    if len(body) > 256 * 1024:
        raise HTTPException(413, "Too large.")
    try:
        outcome = payments.handle_webhook(db, body, request.headers.get("x-razorpay-signature", ""),
                                          request.headers.get("x-razorpay-event-id", ""))  # fmt: skip
    except payments.PaymentError as e:
        raise _payment_error(e) from e
    log.info("razorpay webhook: %s", outcome)
    return {"status": "ok"}


# ---- operator only ------------------------------------------------------------------------


def require_admin(request: Request) -> None:
    """Bearer GC_ADMIN_TOKEN. Off (404) until a token of 32+ characters is set; tries are limited."""
    token = os.environ.get("GC_ADMIN_TOKEN", "").strip()
    if len(token) < 32:
        raise HTTPException(404, "Not Found")
    _limit(request, "admin", 30, 900.0, "admin requests")
    given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not hmac.compare_digest(given.encode(), token.encode()):
        raise HTTPException(401, "unauthorised", headers={"WWW-Authenticate": "Bearer"})


@router.get("/admin/feedback", include_in_schema=False, dependencies=[Depends(require_admin)])
def admin_feedback(limit: int = 100, offset: int = 0, db: Session = Depends(get_db)) -> dict[str, Any]:
    limit, offset = max(1, min(limit, 500)), max(0, offset)
    rows = db.scalars(select(FeedbackRow).order_by(FeedbackRow.created_at.desc()).limit(limit).offset(offset)).all()
    return {
        "total": int(db.scalar(select(func.count()).select_from(FeedbackRow)) or 0),
        "items": [{"id": r.public_id, "created_at": r.created_at.isoformat(), "kind": r.kind, "rating": r.rating,
                   "message": r.message, "name": r.name, "email": r.email, "page": r.page,
                   "signed_in": r.user_id is not None} for r in rows],
    }  # fmt: skip


@router.get("/admin/contributions", include_in_schema=False, dependencies=[Depends(require_admin)])
def admin_contributions(limit: int = 100, offset: int = 0, db: Session = Depends(get_db)) -> dict[str, Any]:
    limit, offset = max(1, min(limit, 500)), max(0, offset)
    q = select(ContributionRow).order_by(ContributionRow.created_at.desc()).limit(limit).offset(offset)
    rows = db.scalars(q).all()
    paid = select(func.coalesce(func.sum(ContributionRow.amount_paise), 0)).where(
        ContributionRow.status == "captured", ContributionRow.livemode.is_(True))
    return {
        "live_captured_total_inr": int(db.scalar(paid) or 0) / 100,
        "items": [{"payment_id": r.payment_id, "order_id": r.order_id, "created_at": r.created_at.isoformat(),
                   "amount_inr": r.amount_paise / 100, "currency": r.currency, "status": r.status,
                   "source": r.source, "live": r.livemode} for r in rows],
    }  # fmt: skip
