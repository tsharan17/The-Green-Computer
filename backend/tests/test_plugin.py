"""The packages for AI apps (Claude, ChatGPT, Codex, Cursor, Gemini CLI, MCP Registry) must match the MCP server."""

from __future__ import annotations

import importlib.util
import json
import re
import zipfile
from pathlib import Path

import anyio

from app import __version__
from app.mcp_server import build_server
from app.schemas.metrics import Feasibility

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugin"
SKILL = (PLUGIN / "skills" / "predict-hardware-fit" / "SKILL.md").read_text(encoding="utf-8")


def _json(path: str, base: Path = PLUGIN) -> dict:
    return json.loads((base / path).read_text(encoding="utf-8"))


def test_the_manifest_the_marketplace_and_the_server_address_agree():
    manifest, market = _json(".claude-plugin/plugin.json"), _json(".claude-plugin/marketplace.json", ROOT)
    assert [p["name"] for p in market["plugins"]] == [manifest["name"]] == ["the-green-computer"]
    assert ROOT / market["plugins"][0]["source"] == PLUGIN
    assert (PLUGIN / manifest["icon"]).is_file()
    assert (PLUGIN / "LICENSE").read_text(encoding="utf-8") == (ROOT / "LICENSE").read_text(encoding="utf-8")
    server = _json(".mcp.json")["mcpServers"]["green-computer"]
    assert server == {"type": "http", "url": "https://thegreencomputer.com/mcp"}


def test_the_skill_names_every_tool_and_no_other():
    tools = {t.name for t in anyio.run(build_server().list_tools)}
    table = SKILL.split("## Choose the tool")[1].split("## Set the inputs")[0]
    named = set(re.findall(r"`([a-z]+_[a-z_]+)`", table))
    assert named == tools


def test_the_skill_describes_outcomes_and_defaults_as_they_are():
    for outcome in (Feasibility.PREDICTED_FEASIBLE, Feasibility.UNCERTAIN, Feasibility.INFEASIBLE):
        assert f"`{outcome.value}`" in SKILL
    tools = {t.name: t.input_schema["properties"] for t in anyio.run(build_server().list_tools)}
    assert tools["analyse_deployment"]["fps"]["default"] == 30 and "30 inputs per second" in SKILL
    assert tools["analyse_deployment"]["price_per_kwh"]["default"] == 0.15 and "0.15 per kWh" in SKILL
    assert "int4" not in tools["estimate_llm"]["precision"]["enum"] and "no 4-bit option" in SKILL


def test_line_endings_are_fixed_as_the_directory_requires():
    rules = [ln.split() for ln in (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")]
    for _, *attrs in rules:
        assert attrs == ["-text"] or "eol=lf" in attrs
        assert not {a.split("=")[0] for a in attrs} & {"filter", "export-ignore", "export-subst", "ident", "working-tree-encoding"}


URL = "https://thegreencomputer.com/mcp"
OPENAI = ROOT / "openai-plugin"


def test_every_app_gets_the_same_server_name_and_version():
    claude, openai, cursor = _json(".claude-plugin/plugin.json"), _json("plugin.json", OPENAI), _json(".cursor-plugin/plugin.json")
    gemini, registry = _json("gemini-extension.json", ROOT), _json("server.json", ROOT)
    assert {m["name"] for m in (claude, openai, cursor, gemini)} == {"the-green-computer"}
    assert len({m["version"] for m in (claude, openai, cursor, gemini)}) == 1
    assert claude["description"] == openai["description"] == cursor["description"]
    assert _json("mcp.json", OPENAI)["mcpServers"]["green-computer"]["url"] == URL
    assert cursor["mcpServers"] == {"green-computer": {"url": URL}}
    assert gemini["mcpServers"] == {"green-computer": {"httpUrl": URL}}
    assert registry["remotes"] == [{"type": "streamable-http", "url": URL}] and registry["version"] == __version__
    assert len(registry["description"]) <= 100
    market = _json(".cursor-plugin/marketplace.json", ROOT)["plugins"]
    assert [p["name"] for p in market] == [cursor["name"]] and ROOT / market[0]["source"] == PLUGIN
    assert (PLUGIN / cursor["logo"]).is_file()


def test_gemini_gets_the_same_skill():
    # Gemini CLI reads skills only from the top of the repository, so it needs its own copy.
    assert (ROOT / "skills" / "predict-hardware-fit" / "SKILL.md").read_text(encoding="utf-8") == SKILL


def test_the_chatgpt_listing_is_within_the_limits_and_names_real_tools():
    openai = _json("plugin.json", OPENAI)["extensions"]["com.openai"]
    ui, cases = openai["interface"], openai["review"]["test_cases"]
    assert len(ui["displayName"]) <= 30 and len(ui["shortDescription"]) <= 30 and len(ui["longDescription"]) <= 4000
    assert len(ui["defaultPrompt"]) <= 3 and all(len(p) <= 128 for p in ui["defaultPrompt"])
    assert (PLUGIN / ui["logo"]).is_file() and (PLUGIN / ui["composerIcon"]).is_file()
    assert (len(cases["positive"]), len(cases["negative"])) == (5, 3)
    assert {c["tools_triggered"] for c in cases["positive"]} <= {t.name for t in anyio.run(build_server().list_tools)}


def test_the_zip_has_one_manifest_at_the_top(tmp_path):
    spec = importlib.util.spec_from_file_location("plugin_zip", ROOT / "scripts" / "plugin_zip.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    first, second = mod.build(tmp_path / "a.zip"), mod.build(tmp_path / "b.zip")
    assert first.read_bytes() == second.read_bytes()
    assert set(zipfile.ZipFile(first).namelist()) == {
        "plugin.json", "mcp.json", "icon.png", "README.md", "LICENSE", "skills/predict-hardware-fit/SKILL.md",
    }  # fmt: skip
