"""The attacks tried in the December 2026 security audit, kept so they stay closed."""

from __future__ import annotations

import subprocess

import pytest
from fastapi.testclient import TestClient

from app.engine.design_parsers import DesignParseError
from app.execution import sandbox
from app.main import create_app
from app.security import csv_safe
from tests.helpers import TEST_PASSWORD, AuthedClient

P = "/api/v1"


@pytest.fixture()
def c(tmp_path):
    with AuthedClient(create_app(db_url=f"sqlite:///{tmp_path / 't.db'}", data_dir=str(tmp_path / "d"))) as client:
        yield client


@pytest.fixture()
def shared(monkeypatch):
    monkeypatch.setenv("GC_HOSTED", "1")
    monkeypatch.setenv("GC_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("GC_AGENT_SIGNING_SECRET", "s" * 40)


def _bearer(c, scope):
    token = c.post(f"{P}/auth/tokens", json={"label": "t", "scope": scope}).json()["token"]
    return TestClient(c.app, headers={"Authorization": f"Bearer {token}"})


def test_a_read_only_token_changes_nothing(c):
    team = c.post(f"{P}/workspaces", json={"name": "Team"}).json()["id"]
    t = _bearer(c, "read")
    t.headers["X-GC-Workspace"] = str(team)
    tries = [
        ("POST", "/workspaces", {"name": "x"}), ("PATCH", "/workspaces/current", {"name": "x"}),
        ("POST", "/workspaces/current/members", {"email": "thief@example.com", "role": "owner"}),
        ("PUT", "/workspaces/current/retention", {"exports_days": 1}),
        ("POST", "/workspaces/current/retention/apply?dry_run=false", None),
        ("PUT", "/auth/preferences", {"mode": "simple"}), ("POST", "/auth/terms/accept", None),
    ]  # fmt: skip
    for method, path, body in tries:
        assert t.request(method, P + path, json=body).status_code == 403, path
    assert t.get(f"{P}/projects").status_code == 200
    assert t.post(f"{P}/reproduce/verify", json={}).status_code == 200  # a calculation: allowed
    assert t.post(f"{P}/auth/signout").status_code == 200


def test_a_full_token_cannot_touch_the_account_itself(c):
    t = _bearer(c, "full")
    sid = c.get(f"{P}/auth/sessions").json()[-1]["id"]
    for path, body in (("password/change", {"current_password": TEST_PASSWORD, "new_password": "another long one 9"}),
                       ("account/delete", {"password": TEST_PASSWORD, "confirm": "DELETE"}),
                       ("mfa/setup", None), ("mfa/disable", {"password": TEST_PASSWORD}), (f"sessions/{sid}/revoke", None)):  # fmt: skip
        assert t.post(f"{P}/auth/{path}", json=body).status_code == 403, path
    assert c.get(f"{P}/auth/me").status_code == 200


def test_the_password_cannot_be_guessed_from_a_stolen_session(c):
    codes = [c.post(f"{P}/auth/password/change", json={"current_password": f"guess {i}", "new_password": "another long one 9"}).status_code
             for i in range(8)]  # fmt: skip
    codes += [c.post(f"{P}/auth/account/delete", json={"password": f"guess {i}", "confirm": "DELETE"}).status_code for i in range(4)]
    assert codes == [403] * 10 + [429] * 2


def test_the_owner_is_told_about_a_new_password_and_a_full_token(c):
    outbox = c.app.state.email_sender.outbox
    c.post(f"{P}/auth/tokens", json={"label": "t", "scope": "read"})
    n = len(outbox)
    c.post(f"{P}/auth/tokens", json={"label": "t", "scope": "full"})
    c.post(f"{P}/auth/password/change", json={"current_password": TEST_PASSWORD, "new_password": "another long one 9"})
    assert [m.subject.split(":")[0] for m in list(outbox)[n:]] == ["A new API token was created", "Your password was changed"]


def test_an_invitation_cannot_carry_a_link(c):
    ws = c.post(f"{P}/workspaces", json={"name": "Prize! https://evil.example/win"}).json()["id"]
    c.post(f"{P}/workspaces/current/members", json={"email": "new@example.com"}, headers={"X-GC-Workspace": str(ws)})
    body = c.app.state.email_sender.outbox[-1].body
    assert "evil.example" not in body and "https://evil" not in body and "Prize" in body


def test_spreadsheet_cells_never_start_a_formula():
    assert csv_safe('=HYPERLINK("https://evil.example")').startswith("'=")
    assert (csv_safe("conv1"), csv_safe(-1.5), csv_safe(None)) == ("conv1", -1.5, None)


def test_saved_records_are_capped_on_a_shared_server(c, shared, monkeypatch):
    monkeypatch.setenv("GC_MAX_ROWS_PER_KIND", "2")
    monkeypatch.setenv("GC_MAX_CUSTOM_ITEMS", "1")
    pid = c.get(f"{P}/projects").json()[0]["id"]
    assert [c.post(f"{P}/projects/{pid}/traces").status_code for _ in range(3)] == [201, 201, 503]
    dev = c.get(f"{P}/hardware/library").json()[0]
    assert [c.post(f"{P}/hardware/profile", json={**dev, "id": f"custom-z{i}"}).status_code for i in range(2)] == [201, 503]


def test_saved_analyses_are_capped_on_a_shared_server(c, shared, monkeypatch):
    monkeypatch.setenv("GC_MAX_SAVED_ANALYSES", "2")
    pid = c.get(f"{P}/projects").json()[0]["id"]
    assert [c.post(f"{P}/projects/{pid}/evaluate").status_code for _ in range(3)] == [200, 200, 503]


def test_requests_per_account_are_limited_on_a_shared_server(c, shared, monkeypatch):
    monkeypatch.setenv("GC_USER_REQUESTS_PER_MIN", "3")
    assert [c.get(f"{P}/projects").status_code for _ in range(4)][-1] == 429


def test_untrusted_files_are_read_in_a_process_without_secrets(shared, monkeypatch):
    monkeypatch.setenv("GC_DB_URL", "postgresql://user:hunter2@db/x")
    monkeypatch.setenv("GC_BREVO_API_KEY", "xkey")
    env = sandbox.child_env()
    assert not {"GC_DB_URL", "GC_BREVO_API_KEY", "GC_SECRET_KEY", "GC_AGENT_SIGNING_SECRET"} & env.keys()
    assert "hunter2" not in str(env)
    out = sandbox.parse_untrusted("verilog", b"module a(input clk); endmodule")
    assert out["modules"][0]["name"] == "a"
    with pytest.raises(DesignParseError, match="no Verilog module"):
        sandbox.parse_untrusted("verilog", b"nothing here")


def test_a_file_that_never_finishes_is_stopped(shared, monkeypatch):
    def hang(*a, timeout, **k):
        raise subprocess.TimeoutExpired("x", timeout)

    monkeypatch.setattr(sandbox.subprocess, "run", hang)
    for _ in range(2):  # and the next file is still accepted
        with pytest.raises(DesignParseError, match="stopped"):
            sandbox.parse_untrusted("verilog", b"module a; endmodule")
