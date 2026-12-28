"""Read untrusted files away from the web server, and start child processes without the server's secrets."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from app.engine.design_parsers import DesignParseError
from app.execution.parse_worker import parsers
from app.security import _int_env, shared_server

BACKEND_DIR = Path(__file__).resolve().parents[2]
_SECRET_NAME = re.compile(r"KEY|SECRET|TOKEN|PASS|DSN|CREDENTIAL|DB_URL|DATABASE_URL|_USER$", re.I)
_ONE_AT_A_TIME = threading.BoundedSemaphore(1)


def child_env() -> dict[str, str]:
    """This process's environment without anything that looks like a credential."""
    env = {k: v for k, v in os.environ.items() if not _SECRET_NAME.search(k)}
    return {**env, "PYTHONPATH": str(BACKEND_DIR)}


def parse_untrusted(kind: str, data: bytes) -> dict[str, Any]:
    """The parser's result, or DesignParseError. On a shared server the file is read in a separate process
    that is stopped after GC_PARSE_TIMEOUT_S; a private install reads it directly."""
    if not shared_server():
        return parsers()[kind](data)
    limit = _int_env("GC_PARSE_TIMEOUT_S", 20)
    if not _ONE_AT_A_TIME.acquire(timeout=limit):
        raise DesignParseError("The service is reading other files. Try again in a moment.")
    try:
        p = subprocess.run(
            [sys.executable, "-m", "app.execution.parse_worker", kind], input=data, cwd=str(BACKEND_DIR),
            env=child_env(), capture_output=True, timeout=limit, check=False,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        raise DesignParseError(f"This file took longer than {limit} seconds to read, so it was stopped.") from None
    finally:
        _ONE_AT_A_TIME.release()
    try:
        out = json.loads(p.stdout)
    except ValueError:
        raise DesignParseError("This file could not be read.") from None
    if not out["ok"]:
        raise DesignParseError(out["error"])
    return out["result"]
