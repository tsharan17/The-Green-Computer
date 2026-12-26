"""The Claude plugin in plugin/ must match the MCP server it describes."""

from __future__ import annotations

import json
import re
from pathlib import Path

import anyio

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
