"""Public beta: feedback, the ₹90 coffee through Razorpay (a mocked Razorpay, never the real one),
the operator's admin view, and the production hardening that came with them."""

from __future__ import annotations

import hashlib
import hmac
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.data_loader import clear_custom_devices
from app.main import create_app
from app.services import payments
from tests.helpers import AuthedClient

P = "/api/v1"
H = {"X-GC-CSRF": "1"}
KEY_ID, SECRET, HOOK = "rzp_test_ABCDEFGH123456", "test_secret_value_only_for_tests", "test_webhook_secret_value"
ADMIN = "a" * 40


@pytest.fixture(autouse=True)
def _no_real_razorpay_keys(monkeypatch):
    """Start every test with payments off, whatever keys the developer's .env holds."""
    for name in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture()
def app(tmp_path):
    a = create_app(f"sqlite:///{tmp_path / 'beta.db'}", data_dir=str(tmp_path / "d"))
    yield a
    clear_custom_devices()


class FakeRazorpay:
    """Answers like Razorpay's REST API for the calls the server makes, and records them."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []
        self.orders: dict[str, dict] = {}
        self.payments: dict[str, dict] = {}
        self.fail = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else {}
        self.calls.append((request.method, request.url.path, body))
        assert request.headers["authorization"].startswith("Basic ")  # key id + secret, never in a URL
        if self.fail:
            return httpx.Response(500, json={"error": {"description": "down"}})
        path = request.url.path.removeprefix("/v1")
        if request.method == "POST" and path == "/orders":
            oid = f"order_T{len(self.orders):06d}abc"
            self.orders[oid] = {"id": oid, "amount": body["amount"], "currency": body["currency"], "notes": body["notes"], "status": "created"}
            return httpx.Response(200, json=self.orders[oid])
        if request.method == "GET" and path.startswith("/orders/"):
            o = self.orders.get(path.split("/")[-1])
            return httpx.Response(200 if o else 404, json=o or {"error": {}})
        if request.method == "GET" and path.startswith("/payments/"):
            pmt = self.payments.get(path.split("/")[-1])
            return httpx.Response(200 if pmt else 404, json=pmt or {"error": {}})
        if request.method == "POST" and path.endswith("/capture"):
            pmt = self.payments[path.split("/")[-2]]
            pmt["status"] = "captured"
            return httpx.Response(200, json=pmt)
        return httpx.Response(404, json={"error": {}})

    def pay(self, order_id: str, amount: int = 9000, status: str = "captured", currency: str = "INR") -> str:
        pid = f"pay_T{len(self.payments):06d}xyz"
        self.payments[pid] = {"id": pid, "order_id": order_id, "amount": amount, "currency": currency,
                              "status": status, "notes": {}}  # fmt: skip
        return pid


@pytest.fixture()
def razorpay(monkeypatch):
    fake = FakeRazorpay()
    monkeypatch.setenv("RAZORPAY_KEY_ID", KEY_ID)
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", SECRET)
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", HOOK)
    monkeypatch.setattr(payments, "TRANSPORT", httpx.MockTransport(fake))
    return fake


def sign(order_id: str, payment_id: str, secret: str = SECRET) -> str:
    return hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


def hook(c: TestClient, doc: dict, event_id: str = "evt_1", secret: str = HOOK):
    body = json.dumps(doc).encode()
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return c.post(f"{P}/support/coffee/webhook", content=body,
                  headers={"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": event_id, "Content-Type": "application/json"})  # fmt: skip


def admin(c: TestClient, what: str):
    return c.get(f"{P}/admin/{what}", headers={"Authorization": f"Bearer {ADMIN}"})


# ---- feedback ----------------------------------------------------------------------------


def test_feedback_is_stored_and_only_the_operator_can_read_it(app, monkeypatch):
    monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
    with TestClient(app) as c:
        r = c.post(f"{P}/feedback", headers=H, json={
            "kind": "bug", "message": "The memory map\x00 does not scroll on my phone.\nSteps: open it.",
            "rating": 4, "name": "  Ada  ", "email": "Ada@Example.org", "page": "#/p/3/memory"})  # fmt: skip
        assert r.status_code == 201, r.text
        assert r.json()["message"] == "Thank you for helping us improve Green Computer. Your feedback has been received!"
        fid = r.json()["id"]
        assert fid.startswith("FB-")
        assert c.get(f"{P}/admin/feedback").status_code == 401
        assert c.get(f"{P}/admin/feedback", headers={"Authorization": "Bearer " + "b" * 40}).status_code == 401
        items = admin(c, "feedback").json()["items"]
        assert items[0]["id"] == fid and items[0]["kind"] == "bug" and items[0]["rating"] == 4
        assert items[0]["message"] == "The memory map does not scroll on my phone.\nSteps: open it."  # control chars gone
        assert items[0]["name"] == "Ada" and items[0]["email"] == "ada@example.org" and items[0]["signed_in"] is False


def test_admin_endpoints_do_not_exist_without_a_strong_token(app, monkeypatch):
    with TestClient(app) as c:
        assert c.get(f"{P}/admin/feedback").status_code == 404
        monkeypatch.setenv("GC_ADMIN_TOKEN", "short")
        assert c.get(f"{P}/admin/feedback", headers={"Authorization": "Bearer short"}).status_code == 404


@pytest.mark.parametrize("bad", [
    {"kind": "bug", "message": "too short"},
    {"kind": "complaint", "message": "A perfectly long message here."},
    {"kind": "bug", "message": "A perfectly long message here.", "rating": 6},
    {"kind": "bug", "message": "A perfectly long message here.", "email": "not-an-email"},
    {"kind": "bug", "message": "x" * 4001},
    {"kind": "bug", "message": " ".join(["http://spam.example"] * 6)},
])  # fmt: skip
def test_feedback_validation(app, bad):
    with TestClient(app) as c:
        assert c.post(f"{P}/feedback", headers=H, json=bad).status_code == 422


def test_feedback_needs_the_csrf_header_and_is_rate_limited(app, monkeypatch):
    monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
    ok = {"kind": "general", "message": "Nice tool, keep going please."}
    with TestClient(app) as c:
        assert c.post(f"{P}/feedback", json=ok).status_code == 403
        codes = [c.post(f"{P}/feedback", headers=H, json=ok).status_code for _ in range(6)]
        assert codes[:5] == [201] * 5 and codes[5] == 429
        assert admin(c, "feedback").json()["total"] == 5


def test_honeypot_feedback_is_answered_but_not_kept(app, monkeypatch):
    monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
    with TestClient(app) as c:
        r = c.post(f"{P}/feedback", headers=H, json={"kind": "general", "message": "Buy cheap things now!!", "website": "http://x"})
        assert r.status_code == 201
        assert admin(c, "feedback").json()["total"] == 0


def test_signed_in_feedback_is_linked_and_unlinked_when_the_account_is_deleted(app, monkeypatch):
    monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
    with AuthedClient(app, email="fb@example.com") as c:
        assert c.post(f"{P}/feedback", json={"kind": "feature", "message": "Please add a Hailo-8 board."}).status_code == 201
        assert admin(c, "feedback").json()["items"][0]["signed_in"] is True
        from tests.helpers import TEST_PASSWORD

        r = c.post(f"{P}/auth/account/delete", json={"password": TEST_PASSWORD, "confirm": "DELETE"})
        assert r.status_code == 200, r.text
        items = admin(c, "feedback").json()["items"]
        assert len(items) == 1 and items[0]["signed_in"] is False


# ---- coffee: configuration and order -------------------------------------------------------


def test_coffee_is_off_without_keys_and_never_reveals_a_secret(app, monkeypatch):
    with TestClient(app) as c:
        assert c.get(f"{P}/support/coffee").json()["enabled"] is False
        assert c.post(f"{P}/support/coffee/order", headers=H).status_code == 404
    monkeypatch.setenv("RAZORPAY_KEY_ID", KEY_ID)
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", SECRET)
    with TestClient(app) as c:
        cfg = c.get(f"{P}/support/coffee").json()
        assert cfg == {"enabled": True, "key_id": KEY_ID, "amount_paise": 9000, "currency": "INR", "test_mode": True}
        assert SECRET not in c.get(f"{P}/support/coffee").text


def test_the_order_amount_is_set_by_the_server_whatever_the_browser_sends(app, razorpay):
    with TestClient(app) as c:
        r = c.post(f"{P}/support/coffee/order", headers=H, json={"amount": 1, "currency": "USD"})
        assert r.status_code == 200, r.text
        assert r.json()["amount_paise"] == 9000 and r.json()["currency"] == "INR" and r.json()["key_id"] == KEY_ID
        method, path, body = razorpay.calls[0]
        assert (method, path) == ("POST", "/v1/orders")
        assert body["amount"] == 9000 and body["currency"] == "INR" and body["notes"]["purpose"] == "coffee"


def test_order_creation_errors_are_plain_and_hide_razorpay_details(app, razorpay):
    razorpay.fail = True
    with TestClient(app) as c:
        r = c.post(f"{P}/support/coffee/order", headers=H)
        assert r.status_code == 502 and "down" not in r.text and "Razorpay" in r.json()["detail"]


# ---- coffee: verification ------------------------------------------------------------------


def _order(c) -> str:
    return c.post(f"{P}/support/coffee/order", headers=H).json()["order_id"]


def test_a_correctly_signed_payment_is_verified_with_razorpay_and_recorded_once(app, razorpay, monkeypatch):
    monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
    with TestClient(app) as c:
        oid = _order(c)
        pid = razorpay.pay(oid)
        body = {"razorpay_order_id": oid, "razorpay_payment_id": pid, "razorpay_signature": sign(oid, pid)}
        r = c.post(f"{P}/support/coffee/verify", headers=H, json=body)
        assert r.status_code == 200, r.text
        assert r.json()["message"] == "Thank you for supporting Green Computer!" and r.json()["status"] == "captured"
        assert ("GET", f"/v1/payments/{pid}", {}) in razorpay.calls and ("GET", f"/v1/orders/{oid}", {}) in razorpay.calls
        assert c.post(f"{P}/support/coffee/verify", headers=H, json=body).status_code == 200  # retry: no duplicate
        rows = admin(c, "contributions").json()
        assert len(rows["items"]) == 1 and rows["items"][0]["amount_inr"] == 90 and rows["items"][0]["live"] is False
        assert rows["live_captured_total_inr"] == 0  # test-mode money is never counted as real


def test_a_forged_signature_records_nothing(app, razorpay, monkeypatch):
    monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
    with TestClient(app) as c:
        oid = _order(c)
        pid = razorpay.pay(oid)
        for sig in (sign(oid, pid, "wrong-secret"), sign(oid, "pay_T999999xyz"), "0" * 64):
            r = c.post(f"{P}/support/coffee/verify", headers=H,
                       json={"razorpay_order_id": oid, "razorpay_payment_id": pid, "razorpay_signature": sig})  # fmt: skip
            assert r.status_code == 400
        assert admin(c, "contributions").json()["items"] == []


@pytest.mark.parametrize("amount,currency,status", [(100, "INR", "captured"), (9000, "USD", "captured"), (9000, "INR", "failed")])
def test_a_signed_payment_with_the_wrong_amount_currency_or_status_is_refused(app, razorpay, monkeypatch, amount, currency, status):
    monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
    with TestClient(app) as c:
        oid = _order(c)
        pid = razorpay.pay(oid, amount=amount, currency=currency, status=status)
        r = c.post(f"{P}/support/coffee/verify", headers=H,
                   json={"razorpay_order_id": oid, "razorpay_payment_id": pid, "razorpay_signature": sign(oid, pid)})  # fmt: skip
        assert r.status_code == 400
        assert admin(c, "contributions").json()["items"] == []


def test_a_payment_for_another_order_is_refused(app, razorpay):
    with TestClient(app) as c:
        oid, other = _order(c), _order(c)
        pid = razorpay.pay(other)
        r = c.post(f"{P}/support/coffee/verify", headers=H,
                   json={"razorpay_order_id": oid, "razorpay_payment_id": pid, "razorpay_signature": sign(oid, pid)})  # fmt: skip
        assert r.status_code == 400


def test_an_authorized_payment_is_captured_by_the_server(app, razorpay):
    with TestClient(app) as c:
        oid = _order(c)
        pid = razorpay.pay(oid, status="authorized")
        r = c.post(f"{P}/support/coffee/verify", headers=H,
                   json={"razorpay_order_id": oid, "razorpay_payment_id": pid, "razorpay_signature": sign(oid, pid)})  # fmt: skip
        assert r.status_code == 200 and r.json()["status"] == "captured"
        assert ("POST", f"/v1/payments/{pid}/capture", {"amount": 9000, "currency": "INR"}) in razorpay.calls


def test_malformed_ids_are_refused_before_any_razorpay_call(app, razorpay):
    with TestClient(app) as c:
        r = c.post(f"{P}/support/coffee/verify", headers=H,
                   json={"razorpay_order_id": "order_../../x", "razorpay_payment_id": "pay_1", "razorpay_signature": "zz"})  # fmt: skip
        assert r.status_code == 422 and razorpay.calls == []


# ---- coffee: webhooks ----------------------------------------------------------------------


def _captured_event(pid: str, oid: str, amount: int = 9000) -> dict:
    return {"event": "payment.captured", "payload": {"payment": {"entity": {
        "id": pid, "order_id": oid, "amount": amount, "currency": "INR", "status": "captured", "notes": {"purpose": "coffee"}}}}}


def test_a_signed_webhook_records_the_payment_once(app, razorpay, monkeypatch):
    monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
    with TestClient(app) as c:
        ev = _captured_event("pay_W000001abc", "order_W000001abc")
        assert hook(c, ev, "evt_A").status_code == 200
        assert hook(c, ev, "evt_A").status_code == 200  # Razorpay retries the same event
        assert hook(c, ev, "evt_B").status_code == 200  # or sends it again under a new id
        items = admin(c, "contributions").json()["items"]
        assert len(items) == 1 and items[0]["source"] == "webhook" and items[0]["status"] == "captured"


def test_webhooks_with_a_bad_signature_or_the_wrong_amount_record_nothing(app, razorpay, monkeypatch):
    monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
    with TestClient(app) as c:
        assert hook(c, _captured_event("pay_W000002abc", "order_W2abcdef"), secret="forged").status_code == 400
        assert hook(c, _captured_event("pay_W000003abc", "order_W3abcdef", amount=1), "evt_C").status_code == 200
        r = c.post(f"{P}/support/coffee/webhook", content=b"{}")
        assert r.status_code == 400
        assert admin(c, "contributions").json()["items"] == []


def test_a_refund_webhook_marks_the_contribution_refunded(app, razorpay, monkeypatch):
    monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
    with TestClient(app) as c:
        hook(c, _captured_event("pay_W000004abc", "order_W4abcdef"), "evt_D")
        refund = {"event": "refund.processed", "payload": {"refund": {"entity": {"id": "rfnd_1", "payment_id": "pay_W000004abc"}}}}
        assert hook(c, refund, "evt_E").status_code == 200  # only the refund entity: the payment id comes from it
        assert admin(c, "contributions").json()["items"][0]["status"] == "refunded"


def test_webhook_is_off_without_its_secret(app, razorpay, monkeypatch):
    monkeypatch.delenv("RAZORPAY_WEBHOOK_SECRET")
    with TestClient(app) as c:
        assert hook(c, _captured_event("pay_W000005abc", "order_W5abcdef")).status_code == 404


# ---- production hardening --------------------------------------------------------------------


def test_api_docs_are_off_in_production_unless_published(tmp_path, monkeypatch):
    monkeypatch.setenv("GC_ENV", "production")
    a = create_app(f"sqlite:///{tmp_path / 'prod.db'}", data_dir=str(tmp_path / "d"))
    with TestClient(a) as c:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert c.get(path).status_code == 404, path
    monkeypatch.setenv("GC_PUBLIC_API_DOCS", "1")
    b = create_app(f"sqlite:///{tmp_path / 'prod2.db'}", data_dir=str(tmp_path / "d2"))
    with TestClient(b) as c:
        assert c.get("/openapi.json").status_code == 200
    clear_custom_devices()


def test_headers_allow_razorpay_checkout_and_nothing_else(app, razorpay):
    """Only while payments are configured; tests/test_canonical_host.py checks that it is off otherwise."""
    with TestClient(app) as c:
        r = c.get(f"{P}/health")
        csp = r.headers["content-security-policy"]
        assert "script-src 'self' https://checkout.razorpay.com;" in csp and "frame-ancestors 'none'" in csp
        assert "camera=()" in r.headers["permissions-policy"]
        assert r.headers["cross-origin-opener-policy"] == "same-origin-allow-popups"


def test_onnx_library_errors_do_not_reach_the_user_raw():
    from app.engine.workload.onnx_parser import ModelParseError, parse_onnx

    with pytest.raises(ModelParseError) as e:
        parse_onnx(b"\x08\x01garbage-not-a-model" * 10)
    assert str(e.value) == "not a valid ONNX file: it could not be decoded"


# ---- capability report -------------------------------------------------------------------


def test_capability_report_is_operator_only_when_hosted(app, monkeypatch):
    """It names software versions, settings, paths and install steps, so on the hosted service a
    signed-in visitor cannot read it; the operator can with the admin token."""
    with AuthedClient(app, email="caps@example.com") as c:
        assert c.get(f"{P}/capabilities").status_code == 200  # self-hosted: any signed-in user
        monkeypatch.setenv("GC_HOSTED", "1")
        assert c.get(f"{P}/capabilities").status_code == 404  # hosted, no admin token configured
        monkeypatch.setenv("GC_ADMIN_TOKEN", ADMIN)
        assert c.get(f"{P}/capabilities").status_code == 401  # a session is not enough
        assert c.get(f"{P}/capabilities", headers={"Authorization": "Bearer " + "b" * 40}).status_code == 401
        r = c.get(f"{P}/capabilities", headers={"Authorization": f"Bearer {ADMIN}"})
        assert r.status_code == 200 and any(x["id"] == "engine" for x in r.json())
    with TestClient(app) as anon:
        monkeypatch.delenv("GC_HOSTED")
        assert anon.get(f"{P}/capabilities").status_code == 401  # self-hosted still needs a session
