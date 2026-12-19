"""Generate specs/drafts/<CODE>/handoff.md for one Part 1 or Part 2 credit from register.xlsx and credit.json.

Usage:
  python kit/tools/make_handoff.py <CODE> [--root DIR] [--credits-root DIR]

Reads ONLY:
  - Building, Facts, and Issues sheets of register.xlsx (never photo-index tracker sheets)
  - credits/part1/<CODE>/credit.json or credits/part2/<CODE>/credit.json

Never includes:
  - The Facts sheet 'Wrong forms' column
  - This credit's own Issues row or earlier answer
"""
import argparse
import json
import re
import sys
from pathlib import Path

import openpyxl

CATEGORY_FOLDERS = {
    "MAN": "00_MAN",
    "HEA": "01_HEA",
    "ENE": "02_ENE",
    "TRA": "03_TRA",
    "WAT": "04_WAT",
    "RSC": "05_RSC",
    "RSL": "06_RSL",
    "LUE": "07_LUE",
    "POL": "08_POL",
}

STOPWORDS = {
    "from", "with", "that", "this", "what", "which", "each", "every", "assessor",
    "dated", "statement", "photo", "photos", "shows", "using", "asset", "building",
    "system", "systems", "facility", "facilities", "area", "areas", "equipment",
    "list", "copy", "evidence", "report", "schedule", "confirming", "confirmed",
    "whether", "date", "name", "floor", "type", "count", "total", "site", "have",
    "where", "used", "installed", "relevant", "provided", "present", "only",
    "policy", "policies", "procedure", "procedures", "plan", "plans", "records",
}
EVIDENCE_MARKERS = {
    "competence", "qualification", "qualifications", "calibration", "datasheet",
    "datasheets", "diagram", "diagrams", "maps", "maintenance", "commissioning",
    "interview", "audit", "survey", "logbook", "certificate", "certificates",
}


def compact_code(c: str) -> str:
    return re.sub(r"\s+", "", (c or "").strip()).upper()


def spaced_code(c: str) -> str:
    cc = compact_code(c)
    if len(cc) >= 4 and cc[:3].isalpha():
        return f"{cc[:3]} {cc[3:]}"
    return c.strip()


def read_register_safe(reg_path: Path) -> dict:
    """Read only Building, Issues, and Facts sheets; never read tracker/other sheets."""
    wb = openpyxl.load_workbook(reg_path, data_only=True, read_only=True)
    data = {"Building": [], "Issues": [], "Facts": []}
    for sheet in ("Building", "Issues", "Facts"):
        if sheet not in wb.sheetnames:
            continue
        it = wb[sheet].iter_rows(values_only=True)
        try:
            headers = [str(h).strip() if h is not None else "" for h in next(it)]
        except StopIteration:
            continue
        for row in it:
            if not any(v not in (None, "") for v in row):
                continue
            rec = {}
            for idx, h in enumerate(headers):
                if h:
                    val = row[idx] if idx < len(row) else ""
                    rec[h] = "" if val is None else str(val).strip()
            data[sheet].append(rec)
    wb.close()
    return data


def match_fact_for_input(item_text: str, facts: list[dict]) -> list[dict]:
    """Find Facts rows that specifically satisfy an inputs_required item."""
    raw_words = [w.lower() for w in re.findall(r"[a-zA-Z0-9]{4,}", item_text)]
    tokens = {w for w in raw_words if w not in STOPWORDS}
    req_markers = {w for w in raw_words if w in EVIDENCE_MARKERS}
    if not tokens:
        return []
    hits = []
    for f in facts:
        hay = f"{f.get('Fact', '')} {f.get('Value', '')} {f.get('Source', '')}".lower()
        if req_markers and not any(m in hay for m in req_markers):
            continue
        matched = sum(1 for t in tokens if t in hay)
        needed = 1 if len(tokens) == 1 else 2
        if matched >= needed:
            hits.append(f)
    return hits


def issue_mentions(issues_field: str, target_codes: set[str]) -> bool:
    parts = [compact_code(x) for x in re.split(r"[,;]+", issues_field or "") if x.strip()]
    return any(p in target_codes for p in parts)


def find_credit_json(credits_root: Path, cc: str) -> Path | None:
    """Locate <CODE>/credit.json under credits_root directly or under part1/ / part2/."""
    direct = credits_root / cc / "credit.json"
    if direct.exists():
        return direct
    for sub in ("part1", "part2"):
        cand = credits_root / sub / cc / "credit.json"
        if cand.exists():
            return cand
    if credits_root.name in ("part1", "part2"):
        other = "part2" if credits_root.name == "part1" else "part1"
        cand = credits_root.parent / other / cc / "credit.json"
        if cand.exists():
            return cand
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("code", help="Credit code, e.g. WAT09, MAN04, or 'WAT 09'")
    ap.add_argument("--root", help="Building folder containing register.xlsx (default: parent of kit/tools)")
    ap.add_argument("--credits-root", help="Folder containing credits/ or part1/part2 folders (default: <kit>/credits)")
    args = ap.parse_args()

    cc = compact_code(args.code)
    sc = spaced_code(args.code)

    script_dir = Path(__file__).resolve().parent
    kit_root = script_dir.parent
    building_root = Path(args.root).resolve() if args.root else kit_root
    credits_root = Path(args.credits_root).resolve() if args.credits_root else (kit_root / "credits")

    credit_json_path = find_credit_json(credits_root, cc)
    if credit_json_path is None:
        print(f"ERROR: credit.json not found for {cc} under {credits_root}", file=sys.stderr)
        return 1

    reg_path = building_root / "register.xlsx"
    if not reg_path.exists():
        print(f"ERROR: register.xlsx not found: {reg_path}", file=sys.stderr)
        return 1

    credit = json.loads(credit_json_path.read_text(encoding="utf-8"))
    reg = read_register_safe(reg_path)

    part_num = credit.get("scheme", {}).get("part", 1)
    is_part2 = part_num == 2

    linked = credit.get("linked_credits", [])
    linked_codes = {compact_code(lc.get("code", "")) for lc in linked if lc.get("code")}
    relevant_codes = {cc} | linked_codes

    # 1. Building lines
    lines = [
        f"# Hand-off: {credit.get('code', sc)} — {credit.get('title', '')} (Part {part_num})",
        "",
        "## Building",
    ]
    if reg["Building"]:
        for b in reg["Building"]:
            k, v = b.get("Key", ""), b.get("Value", "")
            if k:
                lines.append(f"- **{k}**: {v or 'not recorded'}")
    else:
        lines.append("- not recorded")

    # 2. Relevant Facts (explicitly excluding 'Wrong forms')
    relevant_facts = [f for f in reg["Facts"] if issue_mentions(f.get("Issues", ""), relevant_codes)]

    # 3. Inputs required
    lines += ["", "## Inputs required"]
    missing_items = []
    own_facts = [f for f in relevant_facts if issue_mentions(f.get("Issues", ""), {cc})]
    for req in credit.get("inputs_required", []):
        item = req.get("item", "")
        if_missing = req.get("if_missing", "")
        matches = match_fact_for_input(item, own_facts) or match_fact_for_input(item, relevant_facts)
        if matches:
            vals = "; ".join(
                f"{m.get('Fact')}: {m.get('Value')} (source: {m.get('Source') or 'not recorded'})"
                for m in matches
            )
            lines.append(f"- **Input**: {item}")
            lines.append(f"  - **Value**: {vals}")
        else:
            lines.append(f"- **Input**: {item}")
            lines.append("  - **Value**: not recorded")
            if if_missing:
                lines.append(f"  - **If missing**: {if_missing}")
            missing_items.append((item, if_missing))

    # 3b. Part 2 intake items (documents received with date/period, interviewee and date, dating rules)
    if is_part2:
        lines += ["", "## Part 2 intake (documents, dates, and interviews)"]
        docs_req = credit.get("documents_required", [])
        if docs_req:
            lines.append("### Documents required (collect date and period covered for each)")
            for doc in docs_req:
                d_name = doc.get("document", "")
                d_show = doc.get("must_show", "")
                matches = match_fact_for_input(d_name, own_facts) or match_fact_for_input(d_name, relevant_facts)
                if matches:
                    vals = "; ".join(f"{m.get('Fact')}: {m.get('Value')} (source: {m.get('Source') or 'not recorded'})" for m in matches)
                    lines.append(f"- **{d_name}** (must show: {d_show}) -> {vals}")
                else:
                    lines.append(f"- **{d_name}** (must show: {d_show}) -> not recorded (record document date and reporting/validity period)")
                    missing_items.append((f"Document: {d_name} (date and period covered)", "Record date and period or treat as unverified"))
        iqs = credit.get("interview_questions", [])
        if iqs:
            lines.append("### Interviewee and date")
            int_matches = [f for f in relevant_facts if any(w in f"{f.get('Fact', '')} {f.get('Source', '')}".lower() for w in ("interview", "fm", "manager", "assessor"))]
            if int_matches:
                for im in int_matches:
                    lines.append(f"- **Recorded contact/statement**: {im.get('Fact')}: {im.get('Value')} (source: {im.get('Source') or 'not recorded'})")
            else:
                lines.append("- **Interviewee name, role, and date**: not recorded")
                missing_items.append(("Interviewee name/role and interview date", "Confirm operational practice in writing or take lower option"))
            for q in iqs:
                lines.append(f"  - Question: {q}")
        dr = credit.get("dating_rules")
        if isinstance(dr, dict):
            lines.append("### Dating rules")
            lines.append(f"- **How dated**: {dr.get('how_dated', '')}")
            lines.append(f"- **Period covered**: {dr.get('period_covered', '')}")
            lines.append(f"- **Out of date**: {dr.get('out_of_date', '')}")

    # 4. Relevant Facts table (NO Wrong forms column)
    lines += ["", "## Facts (relevant rows)"]
    if relevant_facts:
        lines.append("| Fact | Value | Source | Issues |")
        lines.append("|---|---|---|---|")
        for f in relevant_facts:
            fact_s = f.get("Fact", "").replace("|", "/")
            val_s = f.get("Value", "").replace("|", "/")
            src_s = f.get("Source", "").replace("|", "/")
            iss_s = f.get("Issues", "").replace("|", "/")
            lines.append(f"| {fact_s} | {val_s} | {src_s} | {iss_s} |")
    else:
        lines.append("No Facts rows recorded for this credit or its linked credits.")

    # 5. Linked credit comments (NEVER include this credit's own row or earlier answer)
    issues_by_code = {compact_code(r.get("Issue", "")): r for r in reg["Issues"]}
    lines += ["", "## Linked credits (current register comments)"]
    if linked:
        for lc in linked:
            lc_code = compact_code(lc.get("code", ""))
            if lc_code == cc:
                continue
            lc_title = lc.get("title", "")
            kind = lc.get("kind", "")
            why = lc.get("why", "")
            row = issues_by_code.get(lc_code, {})
            comment = row.get("Comment", "") or "none recorded"
            lines.append(f"- **{spaced_code(lc_code)} ({lc_title})** [{kind}]: {why}")
            lines.append(f"  - **Register Comment**: {comment}")
    else:
        lines.append("No linked credits defined.")

    # 6. Evidence locations
    cat = credit.get("category", cc[:3])
    cat_dir = CATEGORY_FOLDERS.get(cat, cat)
    manual_info = credit.get("manual", {})
    lines += [
        "",
        "## Evidence locations",
        f"- **Evidence folder**: `evidence/{cc}/`",
        f"- **Photo naming pattern**: `pictures/{cc}_<nnn>_<AREA>_<what>.jpeg`",
        f"- **Manual path**: `_reference/*_manual_text.txt` — section `{manual_info.get('section', '')}`, pages `{manual_info.get('manual_pages', '')}`",
        f"- **Draft outputs**: `specs/drafts/{cc}/` (`spec.json`, `comment.txt`, `notes.md`)",
    ]

    # 7. Missing inputs summary
    lines += ["", "## Missing inputs"]
    if missing_items:
        for item, if_missing in missing_items:
            lines.append(f"- {item}" + (f" -> *{if_missing}*" if if_missing else ""))
    else:
        lines.append("- None (all inputs_required matched in Facts).")

    out_dir = building_root / "specs" / "drafts" / cc
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "handoff.md"
    out_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_file}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
