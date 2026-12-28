"""Reads one untrusted file and prints the result as JSON. Started by app/execution/sandbox.py.

    python -m app.execution.parse_worker <kind>  < file

It runs in a process of its own so that a file built to loop for ever or eat memory costs one short-lived
process and not the web server. Everything it needs arrives on stdin: no settings, keys or database.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from typing import Any

MEMORY_BYTES = 1024 * 1024 * 1024
CPU_SECONDS = 30


def parsers() -> dict[str, Callable[[bytes], dict[str, Any]]]:
    from app.engine import design_parsers as d
    from app.engine.datasheet_scan import scan_datasheet

    def text(parse: Callable[[str], dict[str, Any]]) -> Callable[[bytes], dict[str, Any]]:
        return lambda data: parse(data.decode("utf-8", errors="replace"))

    return {"datasheet_pdf": scan_datasheet, "kicad_schematic": text(d.parse_kicad_sch), "kicad_pcb": text(d.parse_kicad_pcb),
            "verilog": text(d.parse_verilog), "hls_report": text(d.parse_hls), "vivado_timing": text(d.parse_vivado_timing)}  # fmt: skip


def _limit_resources() -> None:
    try:
        import resource
    except ImportError:  # Windows: the parent's time limit still applies
        return
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))  # type: ignore[attr-defined,unused-ignore]
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))  # type: ignore[attr-defined,unused-ignore]


def main() -> None:
    parse = parsers()[sys.argv[1]]
    _limit_resources()
    try:
        out: dict[str, Any] = {"ok": True, "result": parse(sys.stdin.buffer.read())}
    except (ValueError, RecursionError, MemoryError) as e:
        out = {"ok": False, "error": str(e) or "the file is too complex to read"}
    sys.stdout.buffer.write(json.dumps(out).encode())


if __name__ == "__main__":
    main()
