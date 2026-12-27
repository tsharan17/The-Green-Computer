"""The MCP server at /mcp: what an AI assistant sees, and what it must never see."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

import app.mcp_server as mcp_server
from app.data_loader import clear_custom_devices, get_device, load_devices, register_device
from app.main import create_app

HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json"}
CASE = {"model_id": "yolov8n", "device_id": "jetson-orin-nano", "fps": 30}


@pytest.fixture()
def client(tmp_path):
    mcp_server._CACHE.clear()
    with TestClient(create_app(f"sqlite:///{tmp_path / 'm.db'}", data_dir=str(tmp_path / "d"))) as c:
        yield c
    clear_custom_devices()


def rpc(c, method, params=None, **headers):
    return c.post("/mcp", headers={**HEADERS, **headers}, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})


def call(c, tool, **args):
    r = rpc(c, "tools/call", {"name": tool, "arguments": args})
    assert r.status_code == 200, r.text
    result = r.json()["result"]
    text = result["content"][0]["text"]
    return (text, True) if result.get("isError") else (json.loads(text), False)


def ok(c, tool, **args):
    data, failed = call(c, tool, **args)
    assert not failed, data
    return data


def fails(c, tool, **args):
    text, failed = call(c, tool, **args)
    assert failed
    return text


def _metrics(node):
    """Every metric anywhere in a result."""
    if isinstance(node, dict):
        if "value" in node:
            yield node
        for v in node.values():
            yield from _metrics(v)
    elif isinstance(node, list):
        for v in node:
            yield from _metrics(v)


def test_every_tool_is_listed_as_read_only_with_a_title(client):
    tools = rpc(client, "tools/list").json()["result"]["tools"]
    assert {t["name"] for t in tools} == {
        "search_hardware", "list_models", "analyse_deployment", "compare_devices", "check_requirements", "estimate_llm",
    }  # fmt: skip
    for t in tools:
        assert t["title"] and t["description"]
        # Claude's directory rule: a description says what the tool does and gives no instructions about other tools.
        words = json.dumps([t["description"], t["inputSchema"]])
        assert not [o["name"] for o in tools if o["name"] in words], t["name"]
        assert t["annotations"]["readOnlyHint"] is True and t["annotations"]["destructiveHint"] is False


def test_every_number_keeps_its_range_and_is_never_called_measured(client):
    results = [
        ok(client, "analyse_deployment", **CASE, max_power_w=10),
        ok(client, "compare_devices", model_id="yolov8n", device_ids=["jetson-orin-nano", "hailo-8"]),
        ok(client, "estimate_llm", device_id="jetson-orin-nano", parameters_million=3000),
    ]
    for r in results:
        found = list(_metrics(r))
        assert found
        for m in found:
            assert m["low"] <= m["value"] <= m["high"] and m["unit"]
            assert m["source"] in ("analytical", "assumed")
        assert "not measured" in r["basis"]


def test_analysis_matches_the_engine(client):
    from app.data_loader import get_model
    from app.engine.evaluator import evaluate
    from app.engine.optimise import baseline_config
    from app.schemas.project import Constraints, Workload

    hw = get_device("jetson-orin-nano")
    direct = evaluate(get_model("yolov8n"), hw, baseline_config(hw, None), Workload(fps=30, ambient_c=25), Constraints())
    got = ok(client, "analyse_deployment", **CASE)["current"]["metrics"]
    assert got["latency"]["value"] == pytest.approx(direct.metrics["latency"].value, rel=1e-3)
    assert got["average_power"]["high"] == pytest.approx(direct.metrics["power_avg"].high, rel=1e-3)


def test_requirements_answer_yes_no_and_uncertain(client):
    small = {"model_id": "mobilenet-v2", "device_id": "jetson-orin-nano", "power_mode": "7W", "fps": 5}
    assert ok(client, "check_requirements", **small, precision="fp16")["predicted_to_meet_all"] == "yes"
    # What int8 does to accuracy is a guess until someone measures it, so it is never a plain yes.
    int8 = ok(client, "check_requirements", **small, precision="int8")
    assert int8["predicted_to_meet_all"] == "uncertain" and "accuracy" in int8["notes"][0]
    maybe = ok(client, "check_requirements", **CASE, max_power_w=10)
    assert maybe["predicted_to_meet_all"] == "uncertain" and maybe["fixes"]
    no = ok(client, "check_requirements", model_id="yolov8m", device_id="esp32-s3", fps=30)
    assert no["predicted_to_meet_all"] == "no"


def test_a_power_limit_nobody_gave_is_not_reported(client):
    assert "power (average)" not in json.dumps(ok(client, "analyse_deployment", **CASE))
    assert "power (average)" in json.dumps(ok(client, "analyse_deployment", **CASE, max_power_w=10))


def test_comparison_says_which_device_falls_short(client):
    r = ok(client, "compare_devices", model_id="yolov8n", device_ids=["jetson-orin-nano", "esp32-s3"])
    good, bad = r["devices"]
    assert good["meets_limits"] and not bad["meets_limits"] and bad["problems"]
    assert r["lowest_energy_that_meets_limits"] == "jetson-orin-nano" and r["lower_energy_but_uncertain"] == []
    # A device that uses less energy but may miss a limit is named too, not silently passed over.
    r = ok(client, "compare_devices", model_id="yolov8n", device_ids=["raspberry-pi-5", "hailo-8", "jetson-orin-nano"])
    assert r["lowest_energy_that_meets_limits"] == "jetson-orin-nano"
    assert r["lower_energy_but_uncertain"] == ["hailo-8", "raspberry-pi-5"]
    assert "at least two different" in fails(client, "compare_devices", model_id="yolov8n", device_ids=["hailo-8", "hailo-8"])


def test_language_model_that_cannot_fit_gets_no_speed(client):
    r = ok(client, "estimate_llm", device_id="jetson-orin-nano", parameters_million=70000)
    assert r["predicted_to_fit_memory"] == "no" and set(r["metrics"]) == {"memory_gb"}
    edge = ok(client, "estimate_llm", device_id="jetson-orin-nano", parameters_million=6000)
    assert edge["predicted_to_fit_memory"] == "uncertain"


def test_search_filters(client):
    ids = [d["id"] for d in ok(client, "search_hardware", query="Jetson Orin", max_power_w=8)["devices"]]
    assert ids == ["jetson-orin-nano"]
    assert all(d["kind"] == "mcu" for d in ok(client, "search_hardware", kind="mcu")["devices"])


def test_mistakes_get_an_answer_that_helps(client):
    assert "Known ids" in fails(client, "analyse_deployment", model_id="nope", device_id="hailo-8")
    assert "supports: int8" in fails(client, "analyse_deployment", model_id="yolov8n", device_id="coral-edge-tpu", precision="fp32")
    assert "Known ids: 7W" in fails(client, "check_requirements", **CASE, power_mode="turbo")
    assert "greater than 0" in fails(client, "check_requirements", **{**CASE, "fps": 0})


@pytest.mark.parametrize("owner", [None, 1, 7])
def test_no_workspace_device_is_ever_visible(client, owner):
    secret = load_devices()["hailo-8"].model_copy(update={"id": "secret-board", "name": "Secret board"})
    register_device(secret, owner)
    seen = json.dumps(ok(client, "search_hardware")) + json.dumps(ok(client, "analyse_deployment", **CASE))
    seen += fails(client, "analyse_deployment", model_id="yolov8n", device_id="secret-board")
    assert "Secret board" not in seen and "secret-board" not in seen
    assert "host-cpu" not in seen and "This computer" not in seen


def test_requests_are_limited_per_address(client, monkeypatch):
    monkeypatch.setenv("GC_MCP_REQUESTS_PER_MIN", "2")
    assert [rpc(client, "tools/list").status_code for _ in range(3)] == [200, 200, 429]


@pytest.mark.parametrize("name", ["GC_MCP_RUNS_PER_MIN", "GC_MCP_TOTAL_RUNS_PER_MIN"])
def test_analyses_are_limited_and_repeats_are_free(client, monkeypatch, name):
    monkeypatch.setenv(name, "1")
    ok(client, "check_requirements", **CASE)
    ok(client, "check_requirements", **CASE)  # remembered, so it does not count
    assert "Too many analyses" in fails(client, "check_requirements", **{**CASE, "fps": 31})
    ok(client, "list_models")


def test_a_rush_is_refused_rather_than_holding_the_website(client, monkeypatch):
    monkeypatch.setattr(mcp_server, "_WAITING", mcp_server.threading.BoundedSemaphore(1))
    mcp_server._WAITING.acquire()
    assert "busy" in fails(client, "check_requirements", **CASE)


def test_other_websites_and_large_bodies_are_refused(client):
    assert rpc(client, "tools/list", origin="https://evil.example").status_code == 403
    assert rpc(client, "tools/list", origin="http://localhost:8000").status_code == 200
    assert rpc(client, "tools/list", {"x": "a" * 70_000}).status_code == 413
    assert client.get("/mcp").status_code == 405


def test_it_can_be_turned_off(tmp_path, monkeypatch):
    monkeypatch.setenv("GC_MCP", "0")
    with TestClient(create_app(f"sqlite:///{tmp_path / 'o.db'}", data_dir=str(tmp_path / "d"))) as c:
        assert rpc(c, "tools/list").status_code in (404, 405)


def test_openai_domain_check_is_plain_text_and_off_until_a_token_is_set(client, monkeypatch):
    path = "/.well-known/openai-apps-challenge"
    monkeypatch.delenv("GC_OPENAI_APPS_CHALLENGE", raising=False)
    assert client.get(path).status_code == 404
    monkeypatch.setenv("GC_OPENAI_APPS_CHALLENGE", " token-123 ")
    r = client.get(path)
    assert (r.status_code, r.text) == (200, "token-123") and r.headers["content-type"].startswith("text/plain")
