"""Inspect and verify the linked_credits graph across Part 1 and Part 2 credit.json files.

Usage:
  python kit/tools/check_links.py

Prints:
  - Within-part links (Part 1 -> Part 1, Part 2 -> Part 2)
  - Cross-part links (Part 1 <-> Part 2) separately
  - One-way links (both unmarked and marked)
  - Credits with no links
  - Most linked credits (by unique neighbours)

Exits non-zero if any linked_credits target folder does not exist.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path


def compact_code(c: str) -> str:
    return re.sub(r"\s+", "", (c or "").strip()).upper()


def main() -> int:
    kit_root = Path(__file__).resolve().parents[1]
    credits: dict[str, dict] = {}
    credit_part: dict[str, int] = {}

    for part_num in (1, 2):
        pdir = kit_root / "credits" / f"part{part_num}"
        if not pdir.exists():
            continue
        for f in sorted(pdir.iterdir()):
            if f.is_dir() and (f / "credit.json").exists():
                code = f.name.upper()
                credits[code] = json.loads((f / "credit.json").read_text(encoding="utf-8"))
                credit_part[code] = part_num

    existing = set(credits.keys())
    missing_targets: list[tuple[str, str]] = []
    edges: list[tuple[str, str, str, str, bool, str]] = []
    outgoing: dict[str, set[str]] = {c: set() for c in credits}
    incoming: dict[str, set[str]] = {c: set() for c in credits}

    for src, data in sorted(credits.items()):
        for lc in data.get("linked_credits", []):
            dst = compact_code(lc.get("code", ""))
            kind = lc.get("kind", "")
            why = lc.get("why", "")
            one_way = bool(lc.get("one_way"))
            reason = lc.get("one_way_reason", "")
            edges.append((src, dst, kind, why, one_way, reason))
            if dst not in existing:
                missing_targets.append((src, dst))
            else:
                outgoing[src].add(dst)
                incoming[dst].add(src)

    within_edges = [e for e in edges if e[1] in credit_part and credit_part[e[0]] == credit_part[e[1]]]
    cross_edges = [e for e in edges if e[1] in credit_part and credit_part[e[0]] != credit_part[e[1]]]

    print("=== WITHIN-PART LINKS ===")
    for src, dst, kind, why, one_way, _ in within_edges:
        tag = " [one_way]" if one_way else ""
        print(f"  [P{credit_part[src]}] {src} -> {dst} [{kind}]{tag}: {why}")
    print(f"Total within-part links: {len(within_edges)}")

    print("\n=== CROSS-PART LINKS (PART 1 <-> PART 2) ===")
    if not cross_edges:
        print("  None")
    for src, dst, kind, why, one_way, _ in cross_edges:
        tag = " [one_way]" if one_way else ""
        print(f"  P{credit_part[src]}:{src} -> P{credit_part[dst]}:{dst} [{kind}]{tag}: {why}")
    print(f"Total cross-part links: {len(cross_edges)}")
    print(f"Total links: {len(edges)}")

    unmarked_one_way = []
    marked_one_way = []
    for src, dst, kind, _, one_way, reason in edges:
        if dst in outgoing and src not in outgoing[dst]:
            if one_way:
                marked_one_way.append((src, dst, reason))
            else:
                unmarked_one_way.append((src, dst))

    print("\n=== ONE-WAY LINKS ===")
    if not marked_one_way and not unmarked_one_way:
        print("  None")
    for src, dst in unmarked_one_way:
        print(f"  [UNMARKED] {src} -> {dst}")
    for src, dst, reason in marked_one_way:
        print(f"  [marked]   {src} -> {dst}: {reason}")

    isolated = [c for c in sorted(credits) if not outgoing[c] and not incoming[c]]
    print("\n=== CREDITS WITH NO LINKS ===")
    if isolated:
        for c in isolated:
            print(f"  {c}")
    else:
        print("  None")

    deg = Counter()
    for c in credits:
        deg[c] = len(outgoing[c] | incoming[c])
    print("\n=== MOST LINKED CREDITS (unique neighbours: out/in) ===")
    for c, d in deg.most_common(15):
        print(f"  P{credit_part[c]}:{c:6s}  total_neighbours={d:2d}  (out={len(outgoing[c]):2d}, in={len(incoming[c]):2d})")

    if missing_targets:
        print("\nERROR: links to non-existent credit folders:", file=sys.stderr)
        for src, dst in missing_targets:
            print(f"  {src} -> {dst}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
