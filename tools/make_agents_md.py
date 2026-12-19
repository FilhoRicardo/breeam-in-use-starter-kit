"""Keeps AGENTS.md identical to CLAUDE.md in the same folder, for tools that read AGENTS.md.
Usage:  python tools/make_agents_md.py          write every AGENTS.md
        python tools/make_agents_md.py --check  only report folders where they differ (exit 1)
CLAUDE.md is the one you edit. Never edit AGENTS.md by hand.
"""
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
BUILDING_DATA_DIRS = {"evidence", "pictures", "specs", "_reference", "_exports", "_submitted", "_superseded", "archive"}
check = "--check" in sys.argv
bad = 0
for src in sorted(root.rglob("CLAUDE.md")):
    rel_parts = src.relative_to(root).parts[:-1]
    if (rel_parts and rel_parts[0] in BUILDING_DATA_DIRS) or any(p.startswith(".") for p in rel_parts):
        continue
    dst = src.with_name("AGENTS.md")
    same = dst.exists() and dst.read_bytes() == src.read_bytes()
    if check:
        if not same:
            bad += 1
            print("differs:", dst.relative_to(root).as_posix())
    elif not same:
        dst.write_bytes(src.read_bytes())
        print("written:", dst.relative_to(root).as_posix())
print("AGENTS.md files match CLAUDE.md." if not bad else f"{bad} folder(s) out of step.")
sys.exit(1 if bad else 0)
