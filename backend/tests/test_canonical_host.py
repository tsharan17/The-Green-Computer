"""One address for pages, the content policy with and without payments, and security.txt."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.data_loader import clear_custom_devices
from app.main import create_app

WWW, BARE = "https://www.example.org", "https://example.org"
RPC = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
ACCEPT = {"accept": "application/json, text/event-stream"}


@pytest.fixture()
def make(tmp_path, monkeypatch):
    for k in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET"):
        monkeypatch.setenv(k, "")

    def build(public_url: str = WWW):
        monkeypatch.setenv("GC_PUBLIC_URL", public_url)
        monkeypatch.setenv("GC_ALLOWED_ORIGINS", BARE)
        return create_app(f"sqlite:///{tmp_path / 'c.db'}", data_dir=str(tmp_path / "d"))

    yield build
    clear_custom_devices()


def _client(app, base: str) -> TestClient:
    return TestClient(app, base_url=base, follow_redirects=False)


@pytest.mark.parametrize("path", ["/", "/robots.txt", "/?a=1&b=2", "/some%20page"])
def test_pages_on_the_bare_domain_go_to_www_in_one_step(make, path):
    with _client(make(), BARE) as c:
        for r in (c.get(path), c.head(path)):
            assert r.status_code == 301 and r.headers["location"] == WWW + path
            assert r.headers["strict-transport-security"] and r.headers["x-content-type-options"] == "nosniff"


def test_www_never_redirects_so_there_is_no_loop(make):
    with _client(make(), WWW) as c:
        assert c.get("/").status_code == 200


def test_programs_keep_working_on_the_bare_domain(make):
    with _client(make(), BARE) as c:
        assert c.get("/api/v1/health").status_code == 200
        assert c.get("/.well-known/openai-apps-challenge").status_code == 404
        for origin in (None, BARE, WWW):
            headers = ACCEPT | ({"origin": origin} if origin else {})
            assert c.post("/mcp", json=RPC, headers=headers).status_code == 200, origin
        assert c.post("/mcp", json=RPC, headers=ACCEPT | {"origin": "https://evil.example"}).status_code == 403


@pytest.mark.parametrize("path", ["//evil.example/", "/%2F%2Fevil.example", "/?next=https://evil.example", "/%0d%0aSet-Cookie:x=1"])
def test_the_redirect_cannot_leave_the_site(make, path):
    with _client(make(), BARE) as c:
        r = c.get(BARE + path)
        assert r.status_code == 301 and r.headers["location"].startswith(WWW + "/") and "set-cookie" not in r.headers


@pytest.mark.parametrize("host", ["evil.example", "example.org.evil.example", "example.org:8443"])
def test_an_unknown_host_is_not_redirected(make, host):
    with _client(make(), WWW) as c:
        assert c.get("/", headers={"host": host}).status_code == 200


@pytest.mark.parametrize("url", [BARE, "http://localhost:8000"])
def test_no_redirect_unless_the_public_address_starts_with_www(make, url):
    with _client(make(url), BARE) as c:
        assert c.get("/").status_code == 200


def test_the_payment_provider_is_allowed_only_when_payments_are_on(make, monkeypatch):
    with _client(make(), WWW) as c:
        h = c.get("/").headers
        assert "razorpay" not in h["content-security-policy"] and "payment=()" in h["permissions-policy"]
        monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_x")
        monkeypatch.setenv("RAZORPAY_KEY_SECRET", "y")
        h = c.get("/").headers
        scripts = next(d for d in h["content-security-policy"].split("; ") if d.startswith("script-src"))
        assert scripts.split() == ["script-src", "'self'", "https://checkout.razorpay.com"] and "razorpay" in h["permissions-policy"]


def test_security_txt_names_the_contact_or_is_absent(make, monkeypatch):
    with _client(make(), WWW) as c:
        monkeypatch.setenv("GC_CONTACT_EMAIL", "")
        assert c.get("/.well-known/security.txt").status_code == 404
        monkeypatch.setenv("GC_CONTACT_EMAIL", "hello@example.org")
        r = c.get("/.well-known/security.txt")
        assert r.headers["content-type"].startswith("text/plain")
        assert "Contact: mailto:hello@example.org" in r.text and "Expires: 20" in r.text and f"Canonical: {WWW}/" in r.text
