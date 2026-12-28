"""Files built to hang or crash the parsers. Each took minutes or more (or crashed) before it was fixed."""

from __future__ import annotations

import json
import time

import pytest
import yaml

from app.engine import design_parsers as d
from app.engine.intake_formats import parse_json, parse_yaml

N = 200_000
TIMING = "WNS(ns)  TNS(ns)\n-------  -------\n1.0  0.0\n"
HLS = "== Vitis HLS Report for 'x'\n"
XML = "<profile><PerformanceEstimates>"

HOSTILE = {
    "unclosed modules": (d.parse_verilog, "module m;\n" * 40_000),
    "unclosed comments": (d.parse_verilog, "/* " * N),
    "escaped quotes": (d.parse_verilog, '"' + '\\"' * N),
    "vhdl words": (d.parse_verilog, "entity " * 30_000),
    "one long word": (d.parse_verilog, "module m;" + "a" * N + "; endmodule"),
    "open brackets": (d.parse_verilog, "module m;" + "parameter [" * 30_000 + "endmodule"),
    "open port brackets": (d.parse_verilog, "module m(" + "input [" * 30_000 + "); endmodule"),
    "blank lines": (d.parse_vivado_timing, TIMING + "\n" * N),
    "table header": (d.parse_hls, HLS + "| Name |" * 25_000),
    "xml spaces": (d.parse_hls, XML + "<Part>" + " " * N),
    "kicad quotes": (d.parse_kicad_sch, '(kicad_sch "' + '\\"' * N),
}


@pytest.mark.parametrize("name", HOSTILE)
def test_hostile_text_is_read_in_moments(name):
    parse, text = HOSTILE[name]
    t0 = time.perf_counter()
    try:
        parse(text)
    except d.DesignParseError:
        pass
    assert time.perf_counter() - t0 < 5


def test_yaml_references_cannot_unfold_into_gigabytes():
    bomb = "a0: &a0 [x,x,x,x,x,x,x,x,x]\n" + "".join(f"a{i}: &a{i} [{','.join([f'*a{i - 1}'] * 9)}]\n" for i in range(1, 9))
    with pytest.raises(yaml.YAMLError, match="references"):
        parse_yaml(bomb)


def test_deep_nesting_is_an_ordinary_error():
    with pytest.raises(yaml.YAMLError):
        parse_yaml("[" * 50_000)
    with pytest.raises(json.JSONDecodeError):
        parse_json("[" * 100_000)
    assert parse_yaml("a: {b: [1, 2]}") == {"a": {"b": [1, 2]}}


def test_ordinary_verilog_still_reads():
    src = """/* a "quoted" comment */
    module top #(parameter W = 8) (input clk, input [W-1:0] a, output reg [7:0] q); // end
      wire x; adder #(.N(W)) u1 (.a(a)); buffer u2 (x); endmodule
    module adder(input a); endmodule"""
    out = d.parse_verilog(src)
    assert [m["name"] for m in out["modules"]] == ["top", "adder"]
    assert out["modules"][0]["instances"] == [{"module": "adder", "name": "u1"}, {"module": "buffer", "name": "u2"}]
    assert out["modules"][0]["port_count"] == 3
