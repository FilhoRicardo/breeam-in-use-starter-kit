"""Validate all Part 1 and Part 2 credit specialists under kit/credits/part1/ and kit/credits/part2/.

Usage:
  python kit/tools/validate_credits.py [--partial] [--manual PATH] [--issues PATH] [--issues-part2 PATH]

Checks:
  1. JSON schema compliance (schema_version 0.2, required fields, types, stub rules, Part 2 optional fields)
  2. Code and title match issues_commercial_v6_part1.csv or issues_commercial_v6_part2.csv
  3. Manual pages exist and contain the credit's section heading
  4. Answer letters, labels, and credits match the manual's answer table
  5. max_credits matches the highest achievable answer credits
  6. linked_credits and shared_facts reference existing part1/part2 credit folders (warn only with --partial)
  7. Links are bidirectional (including cross-part) unless marked one_way: true with one_way_reason
  8. CLAUDE.md and AGENTS.md are identical in every folder
  9. No word from kit/tools/banned_words.txt appears anywhere in kit/
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

REQUIRED_KEYS = [
    "schema_version",
    "scheme",
    "code",
    "title",
    "category",
    "max_credits",
    "minimum_standard",
    "exemplary_credit",
    "manual",
    "aim",
    "question",
    "answers",
    "answer_rule",
    "criteria",
    "evidence_required",
    "inputs_required",
    "method",
    "traps",
    "site_questions",
    "shared_facts",
    "linked_credits",
    "pack_spec_note",
    "outputs",
]

SCHEME_KEYS = ["name", "version", "manual", "part", "part_name"]
MANUAL_KEYS = ["section", "manual_pages", "find_in_text_file"]
VALID_LINK_KINDS = {"shared_fact", "distinguish", "feeds"}
BUILDING_DATA_DIRS = {"evidence", "pictures", "specs", "_reference", "_exports", "_submitted", "_superseded", "archive"}


def norm(s: str) -> str:
    s = (s or "").lower()
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def norm_alnum(s: str) -> str:
    s = norm(s)
    s = s.replace("≤", "<=").replace("≥", ">=")
    s = re.sub(r"[\s.,;:()]+", " ", s).strip()
    return s


def compact_code(c: str) -> str:
    return re.sub(r"\s+", "", (c or "").strip()).upper()


def parse_page_range(spec: str) -> list[int]:
    spec = str(spec).strip()
    pages = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            pages.extend(range(int(a.strip()), int(b.strip()) + 1))
        elif part.isdigit():
            pages.append(int(part))
    return pages


def load_manual_pages(manual_path: Path) -> dict[int, str]:
    text = manual_path.read_text(encoding="utf-8")
    parts = re.split(r"=== PAGE (\d+) ===", text)
    by_manual_page: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        body = parts[i + 1]
        m = re.search(r"Page (\d+) of 379", body)
        if m:
            mp = int(m.group(1))
            by_manual_page[mp] = body
    return by_manual_page


def extract_manual_answer_rows(section_text: str) -> tuple[str, list[tuple[str | None, str | None, str]]]:
    """Extract raw answer block and parsed (credits_token, letter_or_none, label) rows for standard tables."""
    m = re.search(
        r"\nCredits\s*\n(.*?)(?:\nAssessment criteria|\nSpecific notes|\nAdditional information|\nMethodology|\nEvidence|\Z)",
        section_text,
        re.S,
    )
    if not m:
        m = re.search(
            r"\nExemplary\s*\nCredits\s*\n(.*?)(?:\nAssessment criteria|\nSpecific notes|\nAdditional information|\nMethodology|\nEvidence|\Z)",
            section_text,
            re.S,
        )
    if not m:
        return "", []
    block = m.group(1)
    lines = [l.strip() for l in block.splitlines() if l.strip()]

    rows: list[tuple[str | None, str | None, str]] = []
    start_idx = 0
    for idx, line in enumerate(lines):
        nl = norm(line)
        if nl.startswith("select ") or nl.startswith("if b is not selected") or nl.startswith("enter volume"):
            start_idx = idx + 1
            break
    if start_idx == 0:
        return block, []

    cur_cred: str | None = None
    cur_letter: str | None = None
    cur_label_parts: list[str] = []

    def flush():
        nonlocal cur_cred, cur_letter, cur_label_parts
        if cur_cred is not None and cur_label_parts:
            rows.append((cur_cred, cur_letter, " ".join(cur_label_parts).strip()))
        cur_cred = None
        cur_letter = None
        cur_label_parts = []

    i = start_idx
    while i < len(lines):
        line = lines[i]
        # Skip page-break markers and footers from extracted sections
        if (
            line.startswith("--- MANUAL PAGE")
            or line.startswith("Version 6.0.0")
            or line.startswith("BREEAM In-Use International")
            or line.startswith("SD6063")
            or re.fullmatch(r"Page \d+ of 379", line)
        ):
            i += 1
            continue
        # Second sub-question header inside multi-question tables (e.g. ENE 16, RSL 06, RSC 06, RSL 09)
        if line.endswith("?") and i > start_idx:
            flush()
            j = i + 1
            while j < len(lines):
                nlj = norm(lines[j])
                if nlj.startswith("select ") or nlj.startswith("if answer ") or nlj.startswith("answer h "):
                    break
                j += 1
            i = j + 1
            continue
        if re.fullmatch(r"(?:\+?\d+|-|Exemplary)", line, re.I):
            # Ignore trailing sidebar credit/exemplary numbers (e.g., '8', '2' before page break)
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if not cur_label_parts and cur_cred is not None and re.fullmatch(r"\d+", cur_cred) and re.fullmatch(r"\d+", line):
                cur_cred = None
                i += 1
                continue
            if re.fullmatch(r"\d+", line) and (
                nxt.startswith(("BREEAM In-Use", "Version 6.0.0", "SD6063", "--- MANUAL PAGE"))
                or re.fullmatch(r"(?:\d+|Page \d+ of 379)", nxt)
            ):
                flush()
                i += 1
                continue
            flush()
            cur_cred = line
            i += 1
            if i < len(lines) and re.fullmatch(r"([A-Z])\.", lines[i]):
                cur_letter = lines[i][0]
                i += 1
            continue
        if line in ("Credits", "Answer", "Sub-question") or norm(line).startswith("select ") or norm(line).startswith("if answer ") or norm(line).startswith("answer h "):
            i += 1
            continue
        if cur_cred is not None:
            cur_label_parts.append(line)
        i += 1
    flush()
    return block, rows


def check_banned_words(kit_root: Path, errs: list[str]) -> None:
    bw_file = kit_root / "tools" / "banned_words.txt"
    if not bw_file.exists():
        errs.append("banned_words.txt missing in kit/tools/")
        return
    words = []
    for raw in bw_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        words.append(line)
    if not words:
        return
    for p in sorted(kit_root.rglob("*")):
        if not p.is_file() or p.resolve() == bw_file.resolve():
            continue
        rel_parts = p.relative_to(kit_root).parts
        if rel_parts and rel_parts[0] in BUILDING_DATA_DIRS:
            continue
        if any(part.startswith(".") or part == "__pycache__" for part in rel_parts):
            continue
        try:
            content = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        low = content.lower()
        for w in words:
            if w.lower() in low:
                rel = p.relative_to(kit_root).as_posix()
                errs.append(f"BANNED WORD '{w}' found in {rel}")


def check_agents_sync(kit_root: Path, errs: list[str]) -> None:
    for claude in sorted(kit_root.rglob("CLAUDE.md")):
        rel_parts = claude.relative_to(kit_root).parts[:-1]
        if (rel_parts and rel_parts[0] in BUILDING_DATA_DIRS) or any(part.startswith(".") for part in rel_parts):
            continue
        agents = claude.with_name("AGENTS.md")
        rel = claude.parent.relative_to(kit_root).as_posix()
        if not agents.exists():
            errs.append(f"{rel}: AGENTS.md missing")
        elif agents.read_bytes() != claude.read_bytes():
            errs.append(f"{rel}: CLAUDE.md and AGENTS.md differ")


def validate_part2_fields(data: dict, errs: list[str]) -> None:
    if "documents_required" in data:
        docs = data["documents_required"]
        if not isinstance(docs, list):
            errs.append("documents_required must be a list")
        else:
            for idx, d in enumerate(docs):
                if not isinstance(d, dict) or not d.get("document") or not d.get("must_show"):
                    errs.append(f"documents_required[{idx}] must have non-empty 'document' and 'must_show'")
    if "interview_questions" in data:
        iqs = data["interview_questions"]
        if not isinstance(iqs, list) or any(not isinstance(q, str) or not q.strip() for q in iqs):
            errs.append("interview_questions must be a list of non-empty strings")
    if "dating_rules" in data:
        dr = data["dating_rules"]
        if isinstance(dr, dict):
            for k in ("how_dated", "period_covered", "out_of_date"):
                if not dr.get(k):
                    errs.append(f"dating_rules.{k} missing or empty")
        elif not isinstance(dr, list) or not dr:
            errs.append("dating_rules must be a non-empty object or list")


def validate_one_credit(
    folder: Path,
    expected_part: int,
    issues_map: dict[str, str],
    manual_pages: dict[int, str],
    existing_folders: set[str],
    partial: bool,
) -> tuple[list[str], list[str], dict | None]:
    errs: list[str] = []
    warns: list[str] = []
    cj = folder / "credit.json"
    if not cj.exists():
        return [f"{folder.name}: credit.json missing"], warns, None

    try:
        data = json.loads(cj.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return [f"{folder.name}: invalid JSON ({e})"], warns, None

    # 1. Schema check
    if data.get("schema_version") != "0.2":
        errs.append(f"schema_version must be '0.2', got {data.get('schema_version')!r}")

    is_stub = bool(data.get("stub"))
    req_keys = (
        ["schema_version", "scheme", "code", "title", "category", "max_credits", "stub", "stub_reason", "linked_credits"]
        if is_stub
        else REQUIRED_KEYS
    )
    for k in req_keys:
        if k not in data:
            errs.append(f"missing required key '{k}'")

    scheme = data.get("scheme")
    if isinstance(scheme, dict):
        for sk in SCHEME_KEYS:
            if sk not in scheme:
                errs.append(f"scheme.{sk} missing")
        if scheme.get("part") != expected_part:
            errs.append(f"scheme.part is {scheme.get('part')!r}, expected {expected_part}")
        expected_pn = "Asset Performance" if expected_part == 1 else "Management Performance"
        if scheme.get("part_name") != expected_pn:
            errs.append(f"scheme.part_name is {scheme.get('part_name')!r}, expected {expected_pn!r}")
    else:
        errs.append("scheme must be an object")

    code = data.get("code", "")
    title = data.get("title", "")
    if compact_code(code) != folder.name.upper():
        errs.append(f"code {code!r} does not match folder name {folder.name!r}")

    # 2. Issue list check
    if code not in issues_map:
        errs.append(f"code {code!r} not in Part {expected_part} issue list CSV")
    elif re.sub(r"-\s+", "-", issues_map[code]) != re.sub(r"-\s+", "-", title):
        errs.append(f"title {title!r} != issue list {issues_map[code]!r}")

    if is_stub:
        if not isinstance(data.get("stub_reason"), str) or not data["stub_reason"].strip():
            errs.append("stub_reason must be a non-empty string")
        if data.get("max_credits") != 0:
            errs.append(f"stub credit max_credits must be 0, got {data.get('max_credits')!r}")
        section_pages_text = ""
    else:
        # Part 2 optional schema checks
        validate_part2_fields(data, errs)

        # 3. Manual pages and section heading check
        manual = data.get("manual")
        section_pages_text = ""
        if not isinstance(manual, dict):
            errs.append("manual must be an object")
        else:
            for mk in MANUAL_KEYS:
                if mk not in manual or not manual[mk]:
                    errs.append(f"manual.{mk} missing or empty")
            page_nums = parse_page_range(manual.get("manual_pages", ""))
            if not page_nums:
                errs.append(f"invalid manual_pages {manual.get('manual_pages')!r}")
            else:
                missing_pages = [p for p in page_nums if p not in manual_pages]
                if missing_pages:
                    errs.append(f"manual_pages {missing_pages} not found in manual text")
                else:
                    section_pages_text = "\n".join(manual_pages[p] for p in page_nums)
                    heading = manual.get("find_in_text_file") or manual.get("section", "")
                    if norm(heading) not in norm(section_pages_text):
                        alt = norm(heading).replace(" ", ".", 1)
                        if alt not in norm(section_pages_text):
                            errs.append(f"heading {heading!r} not found on manual pages {manual.get('manual_pages')}")

        # 4. Answers & max_credits check
        answers = data.get("answers")
        answer_mode = data.get("answer_mode", "single")
        if answer_mode not in ("single", "multi", "points", "calculator"):
            errs.append(f"unknown answer_mode {answer_mode!r}")

        if not isinstance(answers, list) or not answers:
            errs.append("answers must be a non-empty list")
        else:
            for idx, a in enumerate(answers):
                if not isinstance(a, dict):
                    errs.append(f"answers[{idx}] must be an object")
                    continue
                for ak in ("letter", "label", "credits"):
                    if ak not in a:
                        errs.append(f"answers[{idx}].{ak} missing")
                if "credits" in a and not isinstance(a["credits"], int):
                    errs.append(f"answers[{idx}].credits must be int")

            if not isinstance(data.get("max_credits"), int):
                errs.append("max_credits must be int")
            else:
                mx = data["max_credits"]
                non_ex = [a["credits"] for a in answers if isinstance(a.get("credits"), int) and not a.get("exemplary")]
                if answer_mode == "single":
                    if non_ex and mx != max(non_ex):
                        errs.append(f"max_credits ({mx}) != highest answer credit ({max(non_ex)})")
                elif answer_mode == "multi":
                    if non_ex and (mx < max(non_ex) or mx > sum(non_ex)):
                        errs.append(f"max_credits ({mx}) out of range for multi-select answers ({max(non_ex)}..{sum(non_ex)})")
                elif answer_mode == "calculator":
                    if mx != 0:
                        errs.append(f"calculator credit max_credits must be 0, got {mx}")

            if section_pages_text:
                block, parsed_rows = extract_manual_answer_rows(section_pages_text)
                if answer_mode in ("single", "multi") and parsed_rows:
                    norm_block = norm_alnum(block)
                    if len(parsed_rows) != len(answers):
                        errs.append(
                            f"answers count ({len(answers)}) != manual table rows ({len(parsed_rows)})"
                        )
                    else:
                        expected_letters = [chr(65 + i) for i in range(len(answers))]
                        for i, (ans, (m_cred, m_let, m_lbl)) in enumerate(zip(answers, parsed_rows)):
                            if ans.get("letter") != expected_letters[i]:
                                errs.append(
                                    f"answers[{i}].letter is {ans.get('letter')!r}, expected {expected_letters[i]!r}"
                                )
                            if m_let and ans.get("letter") != m_let:
                                errs.append(
                                    f"answers[{i}].letter is {ans.get('letter')!r}, manual explicitly says {m_let!r}"
                                )
                            if m_cred and m_cred.lower() == "exemplary":
                                if not ans.get("exemplary"):
                                    errs.append(f"answers[{i}] matches manual 'Exemplary' row but lacks exemplary: true")
                            elif m_cred and m_cred not in ("-", "*"):
                                m_val = int(m_cred.lstrip("+"))
                                if ans.get("credits") != m_val:
                                    errs.append(
                                        f"answers[{i}] ({ans.get('letter')}) credits={ans.get('credits')} != manual {m_val}"
                                    )
                            elif m_cred == "-":
                                if ans.get("credits") != 0:
                                    errs.append(
                                        f"answers[{i}] ({ans.get('letter')}) credits={ans.get('credits')} != manual '-' (0)"
                                    )
                            a_lbl = norm_alnum(ans.get("label", ""))
                            m_lbl_n = norm_alnum(m_lbl)
                            if a_lbl != m_lbl_n and a_lbl not in m_lbl_n and m_lbl_n not in norm_block:
                                errs.append(
                                    f"answers[{i}] ({ans.get('letter')}) label mismatch: {ans.get('label')!r} vs manual {m_lbl!r}"
                                )
                elif answer_mode in ("points", "calculator"):
                    sec_norm = norm_alnum(section_pages_text)
                    for i, ans in enumerate(answers):
                        lbl = norm_alnum(ans.get("label", ""))
                        if lbl and lbl not in sec_norm:
                            errs.append(f"answers[{i}] label {ans.get('label')!r} not found in manual section")

    # 5. Linked credits & shared_facts folder existence
    for lc in data.get("linked_credits", []):
        target = compact_code(lc.get("code", ""))
        if not target:
            errs.append("linked_credits entry missing code")
            continue
        if lc.get("kind") not in VALID_LINK_KINDS:
            errs.append(f"linked_credits {target} invalid kind {lc.get('kind')!r}")
        if not lc.get("why"):
            errs.append(f"linked_credits {target} missing 'why'")
        if lc.get("one_way") and not lc.get("one_way_reason"):
            errs.append(f"linked_credits {target} has one_way=true without one_way_reason")
        if target not in existing_folders:
            msg = f"linked_credits targets missing folder {target}"
            (warns if partial else errs).append(msg)

    for sf in data.get("shared_facts", []):
        refs = [sf.get("owner", "")] + list(sf.get("used_by", []))
        for ref in refs:
            rc = compact_code(ref)
            if rc and rc not in existing_folders:
                msg = f"shared_facts references missing folder {rc}"
                (warns if partial else errs).append(msg)

    # 6. Specialist CLAUDE.md / AGENTS.md existence
    if not (folder / "CLAUDE.md").exists():
        errs.append("CLAUDE.md missing")
    if not (folder / "AGENTS.md").exists():
        errs.append("AGENTS.md missing")

    return errs, warns, data


def load_issues_csv(path: Path) -> dict[str, str]:
    with open(path, encoding="utf-8") as f:
        return {r["Issue"].strip(): r["Title"].strip() for r in csv.DictReader(f)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--partial", action="store_true", help="Warn instead of failing when linked folders do not exist yet")
    ap.add_argument("--manual", help="Path to SD6063_manual_text.txt")
    ap.add_argument("--issues", help="Path to issues_commercial_v6_part1.csv")
    ap.add_argument("--issues-part2", help="Path to issues_commercial_v6_part2.csv")
    args = ap.parse_args()

    kit_root = Path(__file__).resolve().parents[1]
    ws_root = kit_root.parent

    if args.manual:
        manual_path = Path(args.manual)
    else:
        cands = list((kit_root / "_reference").glob("*manual_text*.txt")) if (kit_root / "_reference").exists() else []
        manual_path = cands[0] if cands else (ws_root / "scheme" / "SD6063_manual_text.txt")

    if args.issues:
        issues1_path = Path(args.issues)
    else:
        alt = kit_root / "tools" / "issues_commercial_v6_part1.csv"
        issues1_path = alt if alt.exists() else (ws_root / "scheme" / "issues_commercial_v6_part1.csv")

    issues2_path = Path(args.issues_part2) if args.issues_part2 else (kit_root / "tools" / "issues_commercial_v6_part2.csv")

    if not manual_path.exists():
        print(f"ERROR: manual text not found: {manual_path}", file=sys.stderr)
        return 2
    if not issues1_path.exists():
        print(f"ERROR: Part 1 issues CSV not found: {issues1_path}", file=sys.stderr)
        return 2
    if not issues2_path.exists():
        print(f"ERROR: Part 2 issues CSV not found: {issues2_path}", file=sys.stderr)
        return 2

    issues_p1 = load_issues_csv(issues1_path)
    issues_p2 = load_issues_csv(issues2_path)
    manual_pages = load_manual_pages(manual_path)

    part_dirs = [(1, kit_root / "credits" / "part1"), (2, kit_root / "credits" / "part2")]
    folder_items: list[tuple[int, Path]] = []
    for part_num, pdir in part_dirs:
        if pdir.exists():
            for p in sorted(pdir.iterdir()):
                if p.is_dir():
                    folder_items.append((part_num, p))

    existing_folders = {p.name.upper() for _, p in folder_items}

    global_errs: list[str] = []
    check_agents_sync(kit_root, global_errs)
    check_banned_words(kit_root, global_errs)

    loaded: dict[str, dict] = {}
    per_credit_errs: dict[str, list[str]] = {}
    per_credit_warns: dict[str, list[str]] = {}

    for part_num, folder in folder_items:
        issues_map = issues_p1 if part_num == 1 else issues_p2
        errs, warns, data = validate_one_credit(folder, part_num, issues_map, manual_pages, existing_folders, args.partial)
        key = f"part{part_num}/{folder.name}"
        per_credit_errs[key] = errs
        per_credit_warns[key] = warns
        if data is not None:
            loaded[folder.name.upper()] = data

    # Map compact code -> key for bidirectional link reporting
    code_to_key = {folder.name.upper(): f"part{part_num}/{folder.name}" for part_num, folder in folder_items}

    for src_code, src_data in loaded.items():
        for lc in src_data.get("linked_credits", []):
            if lc.get("one_way"):
                continue
            dst_code = compact_code(lc.get("code", ""))
            if dst_code in loaded:
                dst_links = {compact_code(x.get("code", "")) for x in loaded[dst_code].get("linked_credits", [])}
                if src_code not in dst_links:
                    per_credit_errs[code_to_key[src_code]].append(
                        f"one-way link to {dst_code} not marked one_way:true ({dst_code} does not list {src_code})"
                    )

    total_errs = len(global_errs) + sum(len(v) for v in per_credit_errs.values())
    total_warns = sum(len(v) for v in per_credit_warns.values())

    for part_num, folder in folder_items:
        key = f"part{part_num}/{folder.name}"
        errs = per_credit_errs[key]
        warns = per_credit_warns[key]
        status = "FAIL" if errs else ("WARN" if warns else "PASS")
        detail = f" ({len(errs)} err, {len(warns)} warn)" if (errs or warns) else ""
        print(f"{status:4s}  {key}{detail}")
        for e in errs:
            print(f"      ERR : {e}")
        for w in warns:
            print(f"      WARN: {w}")

    for ge in global_errs:
        print(f"FAIL  [GLOBAL] {ge}")

    p1_count = sum(1 for pn, _ in folder_items if pn == 1)
    p2_count = sum(1 for pn, _ in folder_items if pn == 2)
    passed_count = sum(1 for v in per_credit_errs.values() if not v)
    print(f"\nTotal: {len(folder_items)} credits checked ({p1_count} Part 1, {p2_count} Part 2), {passed_count} passed, {total_errs} error(s), {total_warns} warning(s).")
    return 1 if total_errs else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
