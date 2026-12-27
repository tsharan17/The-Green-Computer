"""Build the ZIP that the ChatGPT and Codex plugin portal asks for.

    python scripts/plugin_zip.py          writes the-green-computer-plugin.zip at the repository root

The two OpenAI files come from openai-plugin/; the skill, icon, README and license come from plugin/.
The Claude and Cursor manifests stay out, so there is one manifest.
"""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugin"
OPENAI = ROOT / "openai-plugin"


def files() -> list[tuple[str, Path]]:
    """Name in the ZIP and where the file is."""
    skills = sorted(p for p in (PLUGIN / "skills").rglob("*") if p.is_file())
    return [(n, OPENAI / n) for n in ("plugin.json", "mcp.json")] + [
        (p.relative_to(PLUGIN).as_posix(), p) for p in [PLUGIN / n for n in ("icon.png", "README.md", "LICENSE")] + skills
    ]


def build(out: Path) -> Path:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, f in files():
            # A fixed date, so the same files always give the same ZIP.
            info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, f.read_bytes())
    return out


if __name__ == "__main__":
    print(build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "the-green-computer-plugin.zip"))
