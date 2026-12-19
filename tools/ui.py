"""Local web dashboard for the BREEAM In-Use Starter Kit.

Run from the project folder:
  python tools/ui.py [--port 8765] [--no-browser]

Binds to 127.0.0.1 only. Uses Python standard library plus openpyxl.
"""
import argparse
import base64
import csv
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import openpyxl
except ImportError:
    sys.exit("Missing package 'openpyxl'. Run: pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "register.xlsx"
CREDITS_DIR = ROOT / "credits"
REF_DIR = ROOT / "_reference"
EVIDENCE_DIR = ROOT / "evidence"
PICTURES_DIR = ROOT / "pictures"
SPECS_DIR = ROOT / "specs"
DRAFTS_DIR = SPECS_DIR / "drafts"
EXPORTS_DIR = ROOT / "_exports"
SUPERSEDED_DIR = ROOT / "_superseded"

DEFAULT_BUILDING_KEYS = [
    "Site name",
    "Address",
    "Assessed area",
    "Scheme",
    "Parts",
    "Assessment ref",
    "Client",
    "Assessor",
    "Licence",
    "Reporting period",
]

DOUBT_WORDS = [
    "not verified",
    "to confirm",
    "pending",
    "likely",
    "assumed",
    "desk review",
    "TODO",
    "unclear",
    "doubt",
    "may be",
    "(verify)",
]

PHOTO_EXTS = {".jpeg", ".jpg", ".png", ".webp", ".tif", ".tiff"}
DOC_EXTS = {
    ".pdf", ".docx", ".doc", ".xlsx", ".xls", ".csv", ".txt", ".md",
    ".png", ".jpg", ".jpeg", ".zip", ".eml", ".msg", ".rtf",
}


def compact(code: str) -> str:
    return re.sub(r"\s+", "", str(code or "")).upper()


def spaced(code: str) -> str:
    c = compact(code)
    m = re.match(r"^([A-Z]{3})(.+)$", c)
    return f"{m.group(1)} {m.group(2)}" if m else c


def safe_filename(name: str) -> str:
    base = Path(name or "file").name
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return base or "file"


def safe_token(text: str, upper: bool = False) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "_", str(text or "")).strip("_")
    cleaned = cleaned[:32] or "ITEM"
    return cleaned.upper() if upper else cleaned.lower()


def find_manual_files() -> list[str]:
    if not REF_DIR.exists():
        return []
    hits = sorted(
        p.relative_to(ROOT).as_posix()
        for p in REF_DIR.glob("*manual_text*.txt")
        if p.is_file()
    )
    return hits


def load_credit_index() -> dict[str, dict]:
    """Return compact_code -> {part, path, data} for all credits."""
    out: dict[str, dict] = {}
    for part in (1, 2):
        pdir = CREDITS_DIR / f"part{part}"
        if not pdir.exists():
            continue
        for cj in sorted(pdir.glob("*/credit.json")):
            try:
                data = json.loads(cj.read_text(encoding="utf-8"))
            except Exception:
                continue
            code = data.get("code") or cj.parent.name
            cid = compact(code)
            out[cid] = {
                "part": part,
                "folder": cj.parent,
                "path": cj.relative_to(ROOT).as_posix(),
                "data": data,
            }
    return out


def credits_int(val) -> int:
    s = str(val or "").strip()
    return int(s) if s.isdigit() else 0


def read_register() -> dict:
    if not REG.exists():
        return {
            "exists": False,
            "Building": {k: "" for k in DEFAULT_BUILDING_KEYS},
            "BuildingOrder": list(DEFAULT_BUILDING_KEYS),
            "Issues": [],
            "Facts": [],
            "Links": [],
        }
    wb = openpyxl.load_workbook(REG, data_only=True)
    result = {"exists": True, "Building": {}, "BuildingOrder": [], "Issues": [], "Facts": [], "Links": []}

    if "Building" in wb.sheetnames:
        ws = wb["Building"]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row and row[0] not in (None, ""):
                k = str(row[0]).strip()
                v = "" if len(row) < 2 or row[1] is None else str(row[1])
                result["Building"][k] = v
                if k not in result["BuildingOrder"]:
                    result["BuildingOrder"].append(k)
    for k in DEFAULT_BUILDING_KEYS:
        if k not in result["Building"]:
            result["Building"][k] = ""
            result["BuildingOrder"].append(k)

    for sheet, cols in (
        ("Issues", ["Issue", "Title", "Max", "Credits", "Answer", "Comment", "Open doubts", "Status"]),
        ("Facts", ["Fact", "Value", "Source", "Issues", "Wrong forms"]),
        ("Links", ["A", "B", "Kind", "Title", "Why", "Quote A", "Quote B"]),
    ):
        rows = []
        if sheet in wb.sheetnames:
            ws = wb[sheet]
            it = ws.iter_rows(values_only=True)
            head = [str(h or "") for h in next(it, [])]
            for r in it:
                if r and any(v not in (None, "") for v in r):
                    d = dict(zip(head, ["" if v is None else v for v in r]))
                    rows.append({c: str(d.get(c, "")) for c in cols})
        result[sheet] = rows
    wb.close()
    return result


def run_cmd(args: list[str], timeout: int = 120) -> dict:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run(
            [sys.executable] + args,
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return {
            "ok": proc.returncode == 0,
            "code": proc.returncode,
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "command": "python " + " ".join(args),
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "code": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout}s.",
            "command": "python " + " ".join(args),
        }
    except Exception as exc:
        return {
            "ok": False,
            "code": -1,
            "stdout": "",
            "stderr": str(exc),
            "command": "python " + " ".join(args),
        }


def ensure_standard_dirs() -> None:
    for d in (REF_DIR, EVIDENCE_DIR, PICTURES_DIR, SPECS_DIR, DRAFTS_DIR, EXPORTS_DIR, SUPERSEDED_DIR):
        d.mkdir(parents=True, exist_ok=True)


def list_evidence_files(cid: str) -> list[dict]:
    edir = EVIDENCE_DIR / cid
    items = []
    if edir.exists():
        for p in sorted(edir.iterdir()):
            if p.is_file():
                items.append({
                    "name": p.name,
                    "rel": p.relative_to(ROOT).as_posix(),
                    "size": p.stat().st_size,
                    "is_zip": p.name.endswith("_credit_justification.zip"),
                })
    return items


def list_photos(cid: str) -> list[dict]:
    items = []
    if PICTURES_DIR.exists():
        prefix = cid.lower() + "_"
        for p in sorted(PICTURES_DIR.iterdir()):
            if p.is_file() and p.name.lower().startswith(prefix):
                items.append({
                    "name": p.name,
                    "rel": p.relative_to(ROOT).as_posix(),
                    "size": p.stat().st_size,
                })
    return items


def next_photo_number(cid: str) -> int:
    max_n = 0
    pat = re.compile(rf"^{re.escape(cid)}_(\d{{3}})_", re.IGNORECASE)
    if PICTURES_DIR.exists():
        for p in PICTURES_DIR.iterdir():
            m = pat.match(p.name)
            if m:
                max_n = max(max_n, int(m.group(1)))
    return max_n + 1


def find_doubt_words(text: str) -> list[str]:
    if not text:
        return []
    hits = []
    low = text.lower()
    for w in DOUBT_WORDS:
        if w == "TODO":
            if re.search(r"\bTODO\b", text):
                hits.append(w)
        elif w.startswith("("):
            if w.lower() in low:
                hits.append(w)
        else:
            if re.search(r"\b" + re.escape(w.lower()) + r"\b", low):
                hits.append(w)
    return hits


def check_cited_files(comment: str, spec: dict | None) -> list[str]:
    missing = []
    spec_names = set()
    if spec and isinstance(spec.get("files"), list):
        for f in spec["files"]:
            if isinstance(f, dict) and f.get("path"):
                rel = f["path"]
                p = Path(rel) if Path(rel).is_absolute() else (ROOT / rel)
                spec_names.add(p.name.lower())
                if not p.exists():
                    missing.append(f"Spec file missing on disk: {rel}")
    if comment and "Evidence:" in comment:
        tail = comment.split("Evidence:", 1)[1]
        for token in re.findall(r"[A-Za-z0-9._-]+\.(?:pdf|docx|xlsx|csv|txt|jpeg|jpg|png|zip)", tail, re.IGNORECASE):
            if spec_names and token.lower() not in spec_names:
                missing.append(f"Comment cites '{token}' not listed in spec.json files[]")
    return missing


def build_ai_prompt(cid: str, info: dict) -> str:
    data = info["data"]
    part = info["part"]
    code = data.get("code", spaced(cid))
    title = data.get("title", "")
    manual_files = find_manual_files()
    manual_path = manual_files[0] if manual_files else "_reference/SD6063_manual_text.txt"
    pages = (data.get("manual") or {}).get("manual_pages", "")
    part_dir = f"credits/part{part}/{cid}"
    return (
        f"Act as the BREEAM In-Use {code} ({title}) specialist (Part {part}).\n"
        f"Read:\n"
        f"- CLAUDE.md (orchestrator rules)\n"
        f"- {part_dir}/CLAUDE.md\n"
        f"- {part_dir}/credit.json\n"
        f"- specs/drafts/{cid}/handoff.md\n"
        f"- {manual_path} (section for {code}, pages {pages})\n"
        f"- All files in evidence/{cid}/ and matching photos {cid}_* in pictures/\n\n"
        f"Write the three draft files inside specs/drafts/{cid}/:\n"
        f"1. spec.json (structured pack builder input; relative paths from project root)\n"
        f"2. comment.txt (portal comment ending with 'Evidence: ...', zero doubt words)\n"
        f"3. notes.md (all open doubts, missing items, and questions for the assessor)\n\n"
        f"Rules: lower option wins when evidence is thin; never invent facts; keep every doubt in notes.md only; "
        f"never copy manual sentences into comment.txt or spec.json."
    )


def build_batch_prompt(cid: str, info: dict, idx: dict[str, dict]) -> str:
    codes = [cid]
    for lk in info["data"].get("linked_credits") or []:
        lc = compact(lk.get("code", ""))
        if lc and lc in idx and lc not in codes:
            codes.append(lc)
    lines = [
        "Run a linked batch of BREEAM In-Use specialists, checking consistency across all shared facts and reporting periods.",
        f"Anchor credit: {spaced(cid)}",
        "Credits in this batch: " + ", ".join(spaced(c) for c in codes),
        "",
        "For each credit above:",
        "1. Read its credits/part<1|2>/<CODE>/CLAUDE.md, credit.json, and specs/drafts/<CODE>/handoff.md.",
        "2. Check evidence/<CODE>/, matching pictures/<CODE>_*, and _reference/*manual_text*.txt.",
        "3. Write specs/drafts/<CODE>/{spec.json,comment.txt,notes.md}.",
        "4. After all drafts are written, compare shared facts, fixture/plant counts, and reporting periods across the batch.",
        "   Where a shared_facts entry names an owner credit, align all other credits to the owner's wording.",
        "5. Keep all doubts in notes.md only; never put doubt words in comment.txt or spec.json.",
    ]
    return "\n".join(lines)


def build_state() -> dict:
    reg = read_register()
    idx = load_credit_index()
    manual_files = find_manual_files()
    issues_by_id = {compact(r["Issue"]): r for r in reg["Issues"]}

    credits_list = []
    part1_credits = 0
    part2_credits = 0
    open_doubts_count = 0
    packs_count = 0

    for cid, info in sorted(idx.items(), key=lambda kv: (kv[1]["part"], kv[0])):
        d = info["data"]
        row = issues_by_id.get(cid, {})
        got = credits_int(row.get("Credits", ""))
        max_c = row.get("Max")
        if max_c in (None, ""):
            max_c = d.get("max_credits", 0)
        doubts = row.get("Open doubts", "").strip()
        if doubts:
            open_doubts_count += 1
        if info["part"] == 1:
            part1_credits += got
        else:
            part2_credits += got

        zip_path = EVIDENCE_DIR / cid / f"{cid}_credit_justification.zip"
        has_zip = zip_path.exists()
        if has_zip:
            packs_count += 1
        has_draft = (DRAFTS_DIR / cid / "spec.json").exists() or (DRAFTS_DIR / cid / "comment.txt").exists()
        has_handoff = (DRAFTS_DIR / cid / "handoff.md").exists()
        ev_count = len(list_evidence_files(cid))
        ph_count = len(list_photos(cid))

        credits_list.append({
            "id": cid,
            "code": d.get("code", spaced(cid)),
            "title": d.get("title", row.get("Title", "")),
            "part": info["part"],
            "category": d.get("category", cid[:3]),
            "stub": bool(d.get("stub", False)),
            "max_credits": max_c,
            "credits": got,
            "answer": row.get("Answer", ""),
            "status": row.get("Status", ""),
            "has_doubts": bool(doubts),
            "open_doubts": doubts,
            "has_zip": has_zip,
            "has_draft": has_draft,
            "has_handoff": has_handoff,
            "evidence_count": ev_count,
            "photo_count": ph_count,
            "links_count": len(d.get("linked_credits") or []),
            "linked_codes": [compact(x.get("code", "")) for x in (d.get("linked_credits") or []) if x.get("code")],
        })

    return {
        "root": str(ROOT),
        "root_name": ROOT.name,
        "manual_present": bool(manual_files),
        "manual_files": manual_files,
        "register_exists": reg["exists"],
        "register_issues_count": len(reg["Issues"]),
        "breeam_tool_present": (ROOT / "tools" / "breeam.py").exists(),
        "builder_tool_present": (ROOT / ".claude" / "skills" / "breeam-credit-justification" / "build_credit_doc.py").exists(),
        "part1_credits": part1_credits,
        "part2_credits": part2_credits,
        "total_credits": part1_credits + part2_credits,
        "open_doubts_count": open_doubts_count,
        "packs_count": packs_count,
        "building": reg["Building"],
        "building_order": reg["BuildingOrder"],
        "facts": reg["Facts"],
        "credits": credits_list,
    }


def build_credit_detail(raw_code: str) -> dict | None:
    cid = compact(raw_code)
    idx = load_credit_index()
    if cid not in idx:
        return None
    info = idx[cid]
    d = info["data"]
    reg = read_register()
    row = next((r for r in reg["Issues"] if compact(r["Issue"]) == cid), {})

    draft_dir = DRAFTS_DIR / cid
    handoff_file = draft_dir / "handoff.md"
    comment_file = draft_dir / "comment.txt"
    notes_file = draft_dir / "notes.md"
    spec_draft_file = draft_dir / "spec.json"
    spec_final_file = SPECS_DIR / f"{cid}.json"
    zip_file = EVIDENCE_DIR / cid / f"{cid}_credit_justification.zip"

    comment_text = comment_file.read_text(encoding="utf-8") if comment_file.exists() else ""
    notes_text = notes_file.read_text(encoding="utf-8") if notes_file.exists() else ""
    spec_raw = spec_draft_file.read_text(encoding="utf-8") if spec_draft_file.exists() else ""
    spec_obj = None
    spec_error = ""
    if spec_raw:
        try:
            spec_obj = json.loads(spec_raw)
        except Exception as exc:
            spec_error = f"Invalid JSON in draft spec.json: {exc}"

    doubt_hits_comment = find_doubt_words(comment_text)
    doubt_hits_spec = find_doubt_words(spec_raw)
    file_warnings = check_cited_files(comment_text, spec_obj)

    zip_info = None
    if zip_file.exists():
        try:
            with zipfile.ZipFile(zip_file, "r") as zf:
                names = zf.namelist()
        except Exception:
            names = []
        zip_info = {
            "rel": zip_file.relative_to(ROOT).as_posix(),
            "size": zip_file.stat().st_size,
            "files": names,
        }

    facts_for_credit = []
    for f in reg["Facts"]:
        listed = [compact(x) for x in f.get("Issues", "").split(",") if x.strip()]
        if cid in listed:
            facts_for_credit.append(f)

    return {
        "id": cid,
        "part": info["part"],
        "credit": d,
        "register_row": row,
        "facts": facts_for_credit,
        "evidence": list_evidence_files(cid),
        "photos": list_photos(cid),
        "draft": {
            "has_handoff": handoff_file.exists(),
            "handoff": handoff_file.read_text(encoding="utf-8") if handoff_file.exists() else "",
            "comment": comment_text,
            "notes": notes_text,
            "spec_raw": spec_raw,
            "spec_error": spec_error,
            "has_final_spec": spec_final_file.exists(),
            "doubt_hits_comment": doubt_hits_comment,
            "doubt_hits_spec": doubt_hits_spec,
            "file_warnings": file_warnings,
        },
        "zip": zip_info,
        "ai_prompt": build_ai_prompt(cid, info),
        "batch_prompt": build_batch_prompt(cid, info, idx),
    }


def save_workbook_safely(wb: openpyxl.Workbook, path: Path) -> None:
    try:
        wb.save(path)
    except PermissionError:
        raise RuntimeError(f"{path.name} is open in Excel or another program. Close it and try again.")


def do_init() -> dict:
    ensure_standard_dirs()
    logs = []
    if not REG.exists():
        breeam_py = ROOT / "tools" / "breeam.py"
        if not breeam_py.exists():
            return {"ok": False, "error": "tools/breeam.py not found in this project folder."}
        res = run_cmd(["tools/breeam.py", "init", "--part", "1"])
        logs.append(res["stdout"].strip() or res["stderr"].strip())
        if not res["ok"]:
            return {"ok": False, "error": res["stderr"] or res["stdout"], "logs": logs}

    wb = openpyxl.load_workbook(REG)
    # Ensure Reporting period key exists on Building sheet
    if "Building" in wb.sheetnames:
        ws_b = wb["Building"]
        keys = {str(r[0]).strip() for r in ws_b.iter_rows(min_row=2, values_only=True) if r and r[0]}
        for k in DEFAULT_BUILDING_KEYS:
            if k not in keys:
                ws_b.append([k, ""])

    # Idempotently append Part 2 issues from CSV
    added_p2 = 0
    csv_p2 = ROOT / "tools" / "issues_commercial_v6_part2.csv"
    if "Issues" in wb.sheetnames and csv_p2.exists():
        ws_i = wb["Issues"]
        existing = {
            compact(r[0])
            for r in ws_i.iter_rows(min_row=2, values_only=True)
            if r and r[0]
        }
        idx = load_credit_index()
        with csv_p2.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                code = (row.get("Issue") or "").strip()
                title = (row.get("Title") or "").strip()
                if not code:
                    continue
                cid = compact(code)
                if cid not in existing:
                    max_c = idx.get(cid, {}).get("data", {}).get("max_credits", "")
                    ws_i.append([code, title, max_c, "", "", "", "", ""])
                    existing.add(cid)
                    added_p2 += 1
        if added_p2:
            logs.append(f"Appended {added_p2} Part 2 issue rows from tools/issues_commercial_v6_part2.csv.")
        else:
            logs.append("All Part 2 issue rows already present.")

    save_workbook_safely(wb, REG)
    wb.close()
    st = build_state()
    return {
        "ok": True,
        "added_part2": added_p2,
        "total_issues": st["register_issues_count"],
        "logs": logs,
    }


def do_save_building(payload: dict) -> dict:
    if not REG.exists():
        raise RuntimeError("register.xlsx does not exist yet. Click 'Init Register' first.")
    wb = openpyxl.load_workbook(REG)
    ws = wb["Building"]
    row_by_key = {}
    for idx_r in range(2, ws.max_row + 1):
        val = ws.cell(row=idx_r, column=1).value
        if val not in (None, ""):
            row_by_key[str(val).strip()] = idx_r
    for k, v in payload.items():
        ks = str(k).strip()
        if not ks:
            continue
        vs = "" if v is None else str(v)
        if ks in row_by_key:
            ws.cell(row=row_by_key[ks], column=2, value=vs)
        else:
            ws.append([ks, vs])
            row_by_key[ks] = ws.max_row
    save_workbook_safely(wb, REG)
    wb.close()
    return {"ok": True}


def do_save_fact(payload: dict) -> dict:
    if not REG.exists():
        raise RuntimeError("register.xlsx does not exist yet. Click 'Init Register' first.")
    fact = str(payload.get("Fact") or "").strip()
    value = str(payload.get("Value") or "").strip()
    source = str(payload.get("Source") or "").strip()
    issues = str(payload.get("Issues") or "").strip()
    wrong = str(payload.get("Wrong forms") or "").strip()
    if not fact:
        raise RuntimeError("Fact name is required.")
    wb = openpyxl.load_workbook(REG)
    ws = wb["Facts"]
    updated = False
    for r_i in range(2, ws.max_row + 1):
        cur = ws.cell(row=r_i, column=1).value
        if cur and str(cur).strip().lower() == fact.lower():
            ws.cell(row=r_i, column=1, value=fact)
            ws.cell(row=r_i, column=2, value=value)
            ws.cell(row=r_i, column=3, value=source)
            ws.cell(row=r_i, column=4, value=issues)
            ws.cell(row=r_i, column=5, value=wrong)
            updated = True
            break
    if not updated:
        ws.append([fact, value, source, issues, wrong])
    save_workbook_safely(wb, REG)
    wb.close()
    return {"ok": True, "updated": updated}


def do_upload(payload: dict) -> dict:
    ensure_standard_dirs()
    kind = str(payload.get("kind") or "").strip().lower()
    raw_name = str(payload.get("filename") or "").strip()
    b64 = str(payload.get("content_base64") or "")
    if not b64:
        raise RuntimeError("No file content received.")
    if "," in b64 and b64.startswith("data:"):
        b64 = b64.split(",", 1)[1]
    data = base64.b64decode(b64)

    if kind == "manual":
        fname = safe_filename(raw_name or "SD6063_manual_text.txt")
        if "manual_text" not in fname.lower():
            fname = "SD6063_manual_text.txt"
        target = (REF_DIR / fname).resolve()
        if REF_DIR.resolve() not in target.parents:
            raise RuntimeError("Invalid target path.")
        target.write_bytes(data)
        return {"ok": True, "saved": target.relative_to(ROOT).as_posix(), "size": len(data)}

    cid = compact(payload.get("code") or "")
    if not cid or not re.match(r"^[A-Z]{3}\d{2}[A-Z]?$", cid):
        raise RuntimeError("Valid credit code is required.")

    if kind == "evidence":
        edir = (EVIDENCE_DIR / cid).resolve()
        edir.mkdir(parents=True, exist_ok=True)
        fname = safe_filename(raw_name)
        target = (edir / fname).resolve()
        if edir not in target.parents:
            raise RuntimeError("Invalid target path.")
        target.write_bytes(data)
        return {"ok": True, "saved": target.relative_to(ROOT).as_posix(), "size": len(data)}

    if kind == "photo":
        orig_ext = Path(raw_name).suffix.lower()
        if orig_ext not in PHOTO_EXTS:
            orig_ext = ".jpeg"
        area = safe_token(payload.get("area") or "SITE", upper=True)
        label = safe_token(payload.get("label") or "photo", upper=False)
        seq = next_photo_number(cid)
        fname = f"{cid}_{seq:03d}_{area}_{label}{orig_ext}"
        target = (PICTURES_DIR / fname).resolve()
        if PICTURES_DIR.resolve() not in target.parents:
            raise RuntimeError("Invalid target path.")
        target.write_bytes(data)
        return {"ok": True, "saved": target.relative_to(ROOT).as_posix(), "size": len(data)}

    raise RuntimeError(f"Unknown upload kind: {kind}")


def do_handoff(payload: dict) -> dict:
    cid = compact(payload.get("code") or "")
    idx = load_credit_index()
    if cid not in idx:
        raise RuntimeError(f"Unknown credit code: {cid}")
    res = run_cmd(["tools/make_handoff.py", cid])
    handoff_file = DRAFTS_DIR / cid / "handoff.md"
    handoff_text = handoff_file.read_text(encoding="utf-8") if handoff_file.exists() else ""
    return {
        "ok": res["ok"],
        "command": res["command"],
        "stdout": res["stdout"],
        "stderr": res["stderr"],
        "handoff_path": handoff_file.relative_to(ROOT).as_posix() if handoff_file.exists() else "",
        "handoff_text": handoff_text,
        "ai_prompt": build_ai_prompt(cid, idx[cid]),
        "batch_prompt": build_batch_prompt(cid, idx[cid], idx),
    }


def do_approve(payload: dict) -> dict:
    cid = compact(payload.get("code") or "")
    idx = load_credit_index()
    if cid not in idx:
        raise RuntimeError(f"Unknown credit code: {cid}")
    if not REG.exists():
        raise RuntimeError("register.xlsx not found. Initialise the register first.")

    draft_dir = DRAFTS_DIR / cid
    spec_draft = draft_dir / "spec.json"
    comment_file = draft_dir / "comment.txt"
    notes_file = draft_dir / "notes.md"

    if not spec_draft.exists():
        raise RuntimeError(f"Missing draft spec: {spec_draft.relative_to(ROOT).as_posix()}")
    spec_raw = spec_draft.read_text(encoding="utf-8")
    try:
        spec = json.loads(spec_raw)
    except Exception as exc:
        raise RuntimeError(f"Draft spec.json is invalid JSON: {exc}")

    comment = comment_file.read_text(encoding="utf-8").strip() if comment_file.exists() else ""
    notes = notes_file.read_text(encoding="utf-8").strip() if notes_file.exists() else ""

    if not payload.get("allow_doubts", False):
        bad_c = find_doubt_words(comment)
        bad_s = find_doubt_words(spec_raw)
        if bad_c or bad_s:
            raise RuntimeError(
                f"Doubt words found (comment: {bad_c}; spec: {bad_s}). "
                "Move doubts to notes.md first, or fix the draft."
            )

    missing_files = check_cited_files(comment, spec)
    if missing_files and not payload.get("allow_missing", False):
        raise RuntimeError("Evidence check failed: " + "; ".join(missing_files))

    SPECS_DIR.mkdir(parents=True, exist_ok=True)
    spec_final = SPECS_DIR / f"{cid}.json"
    shutil.copy2(spec_draft, spec_final)

    builder = ROOT / ".claude" / "skills" / "breeam-credit-justification" / "build_credit_doc.py"
    if not builder.exists():
        raise RuntimeError("Pack builder .claude/skills/breeam-credit-justification/build_credit_doc.py not found.")

    res = run_cmd([".claude/skills/breeam-credit-justification/build_credit_doc.py", f"specs/{cid}.json"])
    if not res["ok"]:
        return {
            "ok": False,
            "error": res["stderr"] or res["stdout"] or "Pack builder failed.",
            "stdout": res["stdout"],
            "stderr": res["stderr"],
        }

    # Update register.xlsx Issues row
    wb = openpyxl.load_workbook(REG)
    ws = wb["Issues"]
    open_doubts_val = str(payload.get("open_doubts") if payload.get("open_doubts") is not None else "").strip()
    target_row = None
    for r_i in range(2, ws.max_row + 1):
        val = ws.cell(row=r_i, column=1).value
        if val and compact(val) == cid:
            target_row = r_i
            break
    if target_row is None:
        ws.append([
            spec.get("issue_code", spaced(cid)),
            spec.get("title", idx[cid]["data"].get("title", "")),
            spec.get("credits_max", idx[cid]["data"].get("max_credits", "")),
            spec.get("credits_expected", 0),
            spec.get("answer_label", ""),
            comment,
            open_doubts_val,
            spec.get("status", "Claimed" if spec.get("credits_expected") else "Not claimed"),
        ])
    else:
        ws.cell(row=target_row, column=3, value=spec.get("credits_max", ws.cell(row=target_row, column=3).value))
        ws.cell(row=target_row, column=4, value=spec.get("credits_expected", 0))
        ws.cell(row=target_row, column=5, value=spec.get("answer_label", ""))
        ws.cell(row=target_row, column=6, value=comment)
        if payload.get("open_doubts") is not None:
            ws.cell(row=target_row, column=7, value=open_doubts_val)
        ws.cell(row=target_row, column=8, value=spec.get("status", "Claimed" if spec.get("credits_expected") else "Not claimed"))
    save_workbook_safely(wb, REG)
    wb.close()

    zip_file = EVIDENCE_DIR / cid / f"{cid}_credit_justification.zip"
    zfiles = []
    zsize = 0
    if zip_file.exists():
        zsize = zip_file.stat().st_size
        with zipfile.ZipFile(zip_file, "r") as zf:
            zfiles = zf.namelist()

    return {
        "ok": True,
        "stdout": res["stdout"],
        "stderr": res["stderr"],
        "spec_final": spec_final.relative_to(ROOT).as_posix(),
        "zip_path": zip_file.relative_to(ROOT).as_posix() if zip_file.exists() else "",
        "zip_size": zsize,
        "zip_files": zfiles,
        "notes_present": bool(notes),
    }


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>BREEAM In-Use V6 Workspace</title>
<style>
  :root {
    --bg: #f4f6f5;
    --surface: #ffffff;
    --surface-2: #edf2f0;
    --ink: #1b2a24;
    --muted: #5a6c64;
    --line: #d5dfda;
    --accent: #1f7a3d;
    --accent-2: #155c2d;
    --accent-soft: #e6f3eb;
    --warn: #b45309;
    --warn-soft: #fef3c7;
    --bad: #b91c1c;
    --bad-soft: #fee2e2;
    --blue: #1d4ed8;
    --blue-soft: #dbeafe;
    --radius: 10px;
    --shadow: 0 2px 10px rgba(20, 38, 30, 0.06);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    background: var(--bg);
    color: var(--ink);
    font-size: 14px;
    line-height: 1.45;
  }
  header {
    background: var(--surface);
    border-bottom: 1px solid var(--line);
    padding: 12px 20px;
    position: sticky;
    top: 0;
    z-index: 20;
    box-shadow: var(--shadow);
  }
  .top-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .brand-badge {
    width: 34px;
    height: 34px;
    border-radius: 8px;
    background: var(--accent);
    color: #fff;
    display: grid;
    place-items: center;
    font-weight: 700;
    font-size: 13px;
  }
  .brand h1 {
    margin: 0;
    font-size: 17px;
    font-weight: 700;
  }
  .brand small {
    display: block;
    color: var(--muted);
    font-size: 12px;
  }
  .pills {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  .pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    background: var(--surface-2);
    color: var(--ink);
    border: 1px solid var(--line);
  }
  .pill.ok { background: var(--accent-soft); color: var(--accent-2); border-color: #b7dcc4; }
  .pill.warn { background: var(--warn-soft); color: var(--warn); border-color: #f6d38b; }
  .pill.bad { background: var(--bad-soft); color: var(--bad); border-color: #f5b4b4; }
  .pill.blue { background: var(--blue-soft); color: var(--blue); border-color: #bfdbfe; }
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 10px;
    align-items: center;
  }
  button, .btn {
    border: 1px solid var(--line);
    background: var(--surface);
    color: var(--ink);
    padding: 6px 12px;
    border-radius: 7px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: background 0.12s, border-color 0.12s;
  }
  button:hover { background: var(--surface-2); }
  button.primary { background: var(--accent); color: #fff; border-color: var(--accent); }
  button.primary:hover { background: var(--accent-2); }
  button.sm { padding: 4px 9px; font-size: 12px; }
  button:disabled { opacity: 0.55; cursor: not-allowed; }
  .tabs {
    display: flex;
    gap: 4px;
    margin-left: auto;
  }
  .tab {
    border: none;
    background: transparent;
    padding: 6px 12px;
    border-radius: 7px;
    color: var(--muted);
    font-weight: 600;
    cursor: pointer;
  }
  .tab.active { background: var(--accent-soft); color: var(--accent-2); }
  main {
    max-width: 1440px;
    margin: 0 auto;
    padding: 16px 20px 36px;
  }
  .banner {
    background: var(--warn-soft);
    border: 1px solid #f6d38b;
    color: #7c3804;
    border-radius: var(--radius);
    padding: 12px 16px;
    margin-bottom: 14px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  .split {
    display: grid;
    grid-template-columns: 440px 1fr;
    gap: 16px;
    align-items: start;
  }
  @media (max-width: 980px) {
    .split { grid-template-columns: 1fr; }
  }
  .card {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: var(--radius);
    box-shadow: var(--shadow);
    overflow: hidden;
  }
  .card-head {
    padding: 12px 14px;
    border-bottom: 1px solid var(--line);
    background: #fbfdfc;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .card-head h2, .card-head h3 { margin: 0; font-size: 14px; font-weight: 700; }
  .card-body { padding: 14px; }
  .filters {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin-bottom: 10px;
  }
  .filters input, .filters select, input[type=text], input[type=search], textarea, select {
    width: 100%;
    padding: 7px 9px;
    border: 1px solid var(--line);
    border-radius: 6px;
    font-family: inherit;
    font-size: 13px;
    background: #fff;
    color: var(--ink);
  }
  .credit-list {
    max-height: calc(100vh - 280px);
    overflow-y: auto;
  }
  .credit-item {
    padding: 10px 12px;
    border-bottom: 1px solid var(--line);
    cursor: pointer;
    display: flex;
    justify-content: space-between;
    gap: 10px;
    align-items: flex-start;
  }
  .credit-item:hover { background: #f6faf8; }
  .credit-item.active { background: var(--accent-soft); border-left: 3px solid var(--accent); }
  .credit-code { font-weight: 700; font-size: 13px; }
  .credit-title { font-size: 12px; color: var(--muted); margin-top: 2px; }
  .credit-meta { display: flex; flex-direction: column; align-items: flex-end; gap: 4px; flex-shrink: 0; }
  .chip {
    display: inline-block;
    padding: 2px 7px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 600;
    background: var(--surface-2);
    color: var(--ink);
    border: 1px solid var(--line);
    text-decoration: none;
    cursor: pointer;
  }
  .chip.ok { background: var(--accent-soft); color: var(--accent-2); border-color: #b7dcc4; }
  .chip.warn { background: var(--warn-soft); color: var(--warn); border-color: #f6d38b; }
  .chip.stub { background: #eef2ff; color: #3730a3; border-color: #c7d2fe; }
  .section {
    border-top: 1px solid var(--line);
    padding: 12px 14px;
  }
  .section:first-child { border-top: none; }
  .section h4 {
    margin: 0 0 8px;
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: var(--muted);
  }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td {
    text-align: left;
    padding: 6px 8px;
    border-bottom: 1px solid var(--line);
    vertical-align: top;
  }
  th { background: var(--surface-2); font-weight: 600; }
  pre {
    background: #141e1a;
    color: #e6f2ea;
    padding: 10px 12px;
    border-radius: 8px;
    overflow-x: auto;
    font-size: 12px;
    white-space: pre-wrap;
    margin: 6px 0;
  }
  .code-box {
    background: #f8faf9;
    border: 1px solid var(--line);
    border-radius: 7px;
    padding: 9px 11px;
    font-family: Consolas, monospace;
    font-size: 12px;
    white-space: pre-wrap;
    max-height: 220px;
    overflow-y: auto;
  }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  @media (max-width: 780px) { .grid-2 { grid-template-columns: 1fr; } }
  .form-row { margin-bottom: 10px; }
  .form-row label { display: block; font-size: 12px; font-weight: 600; color: var(--muted); margin-bottom: 3px; }
  .upload-box {
    border: 1px dashed #9fb3a8;
    border-radius: 8px;
    padding: 10px;
    background: #fafcfb;
  }
  .file-list { margin: 8px 0 0; padding: 0; list-style: none; font-size: 12px; }
  .file-list li {
    padding: 4px 0;
    border-bottom: 1px solid #edf2f0;
    display: flex;
    justify-content: space-between;
    gap: 8px;
  }
  .muted { color: var(--muted); font-size: 12px; }
  .hidden { display: none !important; }
  .toast {
    position: fixed;
    bottom: 18px;
    right: 18px;
    background: #1b2a24;
    color: #fff;
    padding: 10px 14px;
    border-radius: 8px;
    box-shadow: 0 6px 20px rgba(0,0,0,0.2);
    font-size: 13px;
    z-index: 100;
    max-width: 420px;
  }
  .toast.err { background: var(--bad); }
  .toast.ok { background: var(--accent-2); }
</style>
</head>
<body>
<header>
  <div class="top-row">
    <div class="brand">
      <div class="brand-badge">BIU</div>
      <div>
        <h1>BREEAM In-Use V6 Workspace</h1>
        <small id="rootLabel">Loading folder...</small>
      </div>
    </div>
    <div class="pills" id="statusPills"></div>
  </div>
  <div class="actions">
    <button class="primary" onclick="initRegister()">Init Register (Part 1 + Part 2)</button>
    <button onclick="runTool('check')">Run Check</button>
    <button onclick="runTool('validate')">Validate Kit</button>
    <button onclick="promptSnapshot()">Snapshot</button>
    <div class="tabs">
      <button class="tab active" data-tab="credits" onclick="switchTab('credits')">Credits</button>
      <button class="tab" data-tab="building" onclick="switchTab('building')">Building &amp; Period</button>
      <button class="tab" data-tab="facts" onclick="switchTab('facts')">Facts</button>
      <button class="tab" data-tab="output" onclick="switchTab('output')">Tool Output</button>
    </div>
  </div>
</header>

<main>
  <div id="manualBanner" class="banner hidden">
    <div>
      <strong>SD6063 manual text not found.</strong>
      Save your licensed manual plain text as <code>_reference/SD6063_manual_text.txt</code>, or upload it here.
    </div>
    <div style="display:flex;gap:8px;align-items:center;">
      <input type="file" id="manualFileInput" accept=".txt" />
      <button class="primary sm" onclick="uploadManual()">Upload Manual .txt</button>
    </div>
  </div>

  <!-- Credits Tab -->
  <section id="tab-credits">
    <div class="split">
      <div class="card">
        <div class="card-head">
          <h2>Credits (<span id="creditCount">0</span>)</h2>
          <div style="display:flex;gap:4px;">
            <button class="sm primary" id="partBtnAll" onclick="setPartFilter('all')">All</button>
            <button class="sm" id="partBtn1" onclick="setPartFilter('1')">P1</button>
            <button class="sm" id="partBtn2" onclick="setPartFilter('2')">P2</button>
          </div>
        </div>
        <div class="card-body" style="padding-bottom:8px;">
          <div class="filters">
            <input type="search" id="searchInput" placeholder="Search code or title..." oninput="renderCredits()" />
            <select id="catFilter" onchange="renderCredits()">
              <option value="">All categories</option>
            </select>
          </div>
        </div>
        <div class="credit-list" id="creditList"></div>
      </div>

      <div class="card" id="creditDetail">
        <div class="card-body muted">Select any Part 1 or Part 2 credit on the left to inspect its rules, upload evidence or auto-named photos, generate a VS Code AI prompt, review drafts, and build the justification zip.</div>
      </div>
    </div>
  </section>

  <!-- Building Tab -->
  <section id="tab-building" class="hidden">
    <div class="card" style="max-width:760px;">
      <div class="card-head">
        <h2>Building Details &amp; Reporting Period</h2>
        <button class="primary sm" onclick="saveBuilding()">Save to register.xlsx</button>
      </div>
      <div class="card-body" id="buildingForm"></div>
    </div>
  </section>

  <!-- Facts Tab -->
  <section id="tab-facts" class="hidden">
    <div class="card" style="margin-bottom:14px;">
      <div class="card-head"><h2>Add or Update a Shared Fact</h2></div>
      <div class="card-body">
        <div class="grid-2">
          <div class="form-row"><label>Fact name</label><input type="text" id="fName" placeholder="e.g. Reporting period" /></div>
          <div class="form-row"><label>Value (keep concise)</label><input type="text" id="fValue" placeholder="e.g. 2025-01-01 to 2025-12-31" /></div>
          <div class="form-row"><label>Source</label><input type="text" id="fSource" placeholder="e.g. Utility bills folder" /></div>
          <div class="form-row"><label>Issues (comma-separated)</label><input type="text" id="fIssues" placeholder="e.g. ENE19, WAT11, MAN04" /></div>
        </div>
        <div class="form-row"><label>Wrong forms (semicolon-separated, optional)</label><input type="text" id="fWrong" placeholder="e.g. 2024 calendar year; FY24" /></div>
        <button class="primary" onclick="saveFactFromTab()">Save Fact</button>
      </div>
    </div>
    <div class="card">
      <div class="card-head"><h2>Recorded Facts (<span id="factsCount">0</span>)</h2></div>
      <div class="card-body" style="padding:0;overflow-x:auto;">
        <table>
          <thead><tr><th>Fact</th><th>Value</th><th>Source</th><th>Issues</th><th>Wrong forms</th></tr></thead>
          <tbody id="factsTable"></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- Tool Output Tab -->
  <section id="tab-output" class="hidden">
    <div class="card">
      <div class="card-head">
        <h2 id="outputTitle">Tool Output</h2>
        <span class="muted" id="outputMeta"></span>
      </div>
      <div class="card-body">
        <pre id="outputPre">Run Init Register, Run Check, Validate Kit, or Snapshot to see output here.</pre>
      </div>
    </div>
  </section>
</main>

<div id="toast" class="toast hidden"></div>

<script>
let STATE = null;
let ACTIVE_TAB = "credits";
let PART_FILTER = "all";
let SELECTED_CREDIT = null;
let DETAIL = null;

function esc(s) {
  return String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

function toast(msg, kind="ok") {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = "toast " + (kind === "err" ? "err" : "ok");
  el.classList.remove("hidden");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.add("hidden"), 4000);
}

async function api(url, opts={}) {
  const res = await fetch(url, opts);
  const data = await res.json().catch(() => ({ ok: false, error: "Invalid server response" }));
  if (!res.ok || data.ok === false) {
    throw new Error(data.error || data.stderr || ("HTTP " + res.status));
  }
  return data;
}

function switchTab(name) {
  ACTIVE_TAB = name;
  document.querySelectorAll(".tab").forEach(b => b.classList.toggle("active", b.dataset.tab === name));
  ["credits", "building", "facts", "output"].forEach(t => {
    document.getElementById("tab-" + t).classList.toggle("hidden", t !== name);
  });
}

function setPartFilter(p) {
  PART_FILTER = p;
  document.getElementById("partBtnAll").classList.toggle("primary", p === "all");
  document.getElementById("partBtn1").classList.toggle("primary", p === "1");
  document.getElementById("partBtn2").classList.toggle("primary", p === "2");
  renderCredits();
}

async function loadState() {
  try {
    STATE = await api("/api/state");
    document.getElementById("rootLabel").textContent = STATE.root;
    const pills = [
      STATE.manual_present ? `<span class="pill ok">Manual: OK</span>` : `<span class="pill warn">Manual: missing</span>`,
      STATE.register_exists ? `<span class="pill ok">Register: ${STATE.register_issues_count} issues</span>` : `<span class="pill warn">Register: not created</span>`,
      `<span class="pill blue">Credits: ${STATE.total_credits} (P1: ${STATE.part1_credits} | P2: ${STATE.part2_credits})</span>`,
      `<span class="pill">Packs: ${STATE.packs_count}</span>`,
      STATE.open_doubts_count ? `<span class="pill warn">Open doubts: ${STATE.open_doubts_count}</span>` : `<span class="pill ok">Open doubts: 0</span>`,
    ];
    document.getElementById("statusPills").innerHTML = pills.join("");
    document.getElementById("manualBanner").classList.toggle("hidden", STATE.manual_present);

    const catSel = document.getElementById("catFilter");
    const curCat = catSel.value;
    const cats = [...new Set(STATE.credits.map(c => c.category))].sort();
    catSel.innerHTML = `<option value="">All categories</option>` + cats.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join("");
    catSel.value = curCat;

    renderCredits();
    renderBuilding();
    renderFacts();
  } catch (err) {
    toast("Failed to load state: " + err.message, "err");
  }
}

function renderCredits() {
  if (!STATE) return;
  const q = document.getElementById("searchInput").value.trim().toLowerCase();
  const cat = document.getElementById("catFilter").value;
  const list = STATE.credits.filter(c => {
    if (PART_FILTER !== "all" && String(c.part) !== PART_FILTER) return false;
    if (cat && c.category !== cat) return false;
    if (q && !(c.code.toLowerCase().includes(q) || c.id.toLowerCase().includes(q) || c.title.toLowerCase().includes(q))) return false;
    return true;
  });
  document.getElementById("creditCount").textContent = list.length;
  const el = document.getElementById("creditList");
  el.innerHTML = list.map(c => `
    <div class="credit-item ${SELECTED_CREDIT === c.id ? 'active' : ''}" onclick="selectCredit('${esc(c.id)}')">
      <div>
        <div class="credit-code">${esc(c.code)} <span class="muted">P${c.part}</span></div>
        <div class="credit-title">${esc(c.title)}</div>
        <div style="margin-top:4px;display:flex;flex-wrap:wrap;gap:4px;">
          ${c.stub ? `<span class="chip stub">stub</span>` : ""}
          ${c.has_zip ? `<span class="chip ok">zip</span>` : ""}
          ${!c.has_zip && c.has_draft ? `<span class="chip warn">draft</span>` : ""}
          ${c.evidence_count ? `<span class="chip">${c.evidence_count} doc</span>` : ""}
          ${c.photo_count ? `<span class="chip">${c.photo_count} photo</span>` : ""}
          ${c.has_doubts ? `<span class="chip warn">doubt</span>` : ""}
        </div>
      </div>
      <div class="credit-meta">
        <span class="chip ${c.credits > 0 ? 'ok' : ''}">${c.credits} / ${esc(c.max_credits)}</span>
      </div>
    </div>
  `).join("") || `<div class="card-body muted">No matching credits.</div>`;
}

function renderBuilding() {
  if (!STATE) return;
  const el = document.getElementById("buildingForm");
  el.innerHTML = STATE.building_order.map(k => `
    <div class="form-row">
      <label>${esc(k)}</label>
      <input type="text" data-bkey="${esc(k)}" value="${esc(STATE.building[k] || "")}" />
    </div>
  `).join("");
}

function renderFacts() {
  if (!STATE) return;
  document.getElementById("factsCount").textContent = STATE.facts.length;
  const el = document.getElementById("factsTable");
  el.innerHTML = STATE.facts.map(f => `
    <tr>
      <td><strong>${esc(f.Fact)}</strong></td>
      <td>${esc(f.Value)}</td>
      <td class="muted">${esc(f.Source)}</td>
      <td>${esc(f.Issues)}</td>
      <td class="muted">${esc(f["Wrong forms"])}</td>
    </tr>
  `).join("") || `<tr><td colspan="5" class="muted">No facts recorded yet.</td></tr>`;
}

async function selectCredit(cid) {
  SELECTED_CREDIT = cid;
  switchTab("credits");
  renderCredits();
  try {
    DETAIL = await api("/api/credit/" + encodeURIComponent(cid));
    renderCreditDetail();
  } catch (err) {
    toast("Failed to load credit: " + err.message, "err");
  }
}

function renderCreditDetail() {
  if (!DETAIL) return;
  const c = DETAIL.credit;
  const d = DETAIL.draft;
  const cid = DETAIL.id;
  const answersHtml = (c.answers || []).map(a => `
    <tr><td><strong>${esc(a.letter)}</strong></td><td>${esc(a.label)}</td><td>${esc(a.credits)}${a.exemplary ? " (ex)" : ""}</td></tr>
  `).join("");
  const inputsHtml = (c.inputs_required || []).map(i => `<li><strong>${esc(i.item)}</strong><br><span class="muted">If missing: ${esc(i.if_missing)}</span></li>`).join("");
  const docsHtml = (c.documents_required || []).map(i => `<li><strong>${esc(i.document)}</strong>: ${esc(i.must_show)}</li>`).join("");
  const intvHtml = (c.interview_questions || []).map(q => `<li>${esc(q)}</li>`).join("");
  const trapsHtml = (c.traps || []).map(t => `<li>${esc(t.trap || t)} ${t.source ? `<span class="muted">(${esc(t.source)})</span>` : ""}</li>`).join("");
  const linksHtml = (c.linked_credits || []).map(l => `
    <button class="chip" onclick="selectCredit('${esc((l.code||'').replace(/\s+/g,''))}')">${esc(l.code)} · ${esc(l.kind)}</button>
  `).join(" ");

  const evHtml = DETAIL.evidence.map(f => `<li><span>${esc(f.name)} ${f.is_zip ? '<span class="chip ok">pack</span>' : ''}</span><span class="muted">${(f.size/1024).toFixed(1)} KB</span></li>`).join("") || `<li class="muted">No files in evidence/${esc(cid)}/ yet.</li>`;
  const phHtml = DETAIL.photos.map(f => `<li><span>${esc(f.name)}</span><span class="muted">${(f.size/1024).toFixed(1)} KB</span></li>`).join("") || `<li class="muted">No matching photos in pictures/ yet.</li>`;

  const doubtWarn = (d.doubt_hits_comment.length || d.doubt_hits_spec.length || d.file_warnings.length)
    ? `<div class="banner" style="margin:8px 0;"><div>
        ${d.doubt_hits_comment.length ? `<div><strong>Doubt words in comment.txt:</strong> ${esc(d.doubt_hits_comment.join(", "))}</div>` : ""}
        ${d.doubt_hits_spec.length ? `<div><strong>Doubt words in spec.json:</strong> ${esc(d.doubt_hits_spec.join(", "))}</div>` : ""}
        ${d.file_warnings.map(w => `<div>${esc(w)}</div>`).join("")}
      </div></div>`
    : (d.comment ? `<span class="pill ok">Draft checks clean (0 doubt words)</span>` : "");

  const zipHtml = DETAIL.zip
    ? `<div style="margin-top:8px;"><span class="pill ok">Built: ${esc(DETAIL.zip.rel)} (${(DETAIL.zip.size/1024).toFixed(1)} KB)</span>
       <div class="muted" style="margin-top:4px;">Contains: ${esc(DETAIL.zip.files.join(", "))}</div></div>`
    : "";

  document.getElementById("creditDetail").innerHTML = `
    <div class="card-head">
      <div>
        <h2 style="font-size:16px;">${esc(c.code)} — ${esc(c.title)}</h2>
        <div class="muted">Part ${DETAIL.part} · ${esc(c.category)} · Max ${esc(c.max_credits)} · Manual pp. ${esc((c.manual||{}).manual_pages || "n/a")}</div>
      </div>
      <div style="display:flex;gap:6px;align-items:center;">
        <span class="pill ${DETAIL.register_row.Credits > 0 ? 'ok' : ''}">Register: ${esc(DETAIL.register_row.Credits || 0)} / ${esc(c.max_credits)}</span>
      </div>
    </div>

    <div class="section">
      <p style="margin:0 0 6px;"><strong>Aim:</strong> ${esc(c.aim || c.stub_reason || "")}</p>
      ${c.question ? `<p style="margin:0 0 6px;"><strong>Question:</strong> ${esc(c.question)}</p>` : ""}
      ${linksHtml ? `<div style="margin-top:6px;"><span class="muted">Linked:</span> ${linksHtml}</div>` : ""}
    </div>

    ${c.stub ? `<div class="section"><div class="banner" style="margin:0;">This is a stub credit. Use the linked parent credit specialist instead.</div></div>` : `
    <div class="section">
      <h4>VS Code AI Bridge</h4>
      <div style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
        <button class="primary sm" onclick="runHandoff()">Generate Hand-off &amp; Copy AI Prompt</button>
        <button class="sm" onclick="copyText(DETAIL.batch_prompt, 'Batch prompt copied')">Copy Batch Prompt (linked)</button>
        <button class="sm" onclick="copyText(DETAIL.ai_prompt, 'AI prompt copied')">Copy Single Prompt</button>
      </div>
      <div class="code-box" id="promptBox">${esc(DETAIL.ai_prompt)}</div>
      <div class="muted" style="margin-top:4px;">Paste into VS Code AI chat open on this same folder. When the AI writes <code>specs/drafts/${esc(cid)}/</code>, click Refresh Draft below.</div>
    </div>

    <div class="section">
      <h4>Evidence &amp; Auto-Named Photos</h4>
      <div class="grid-2">
        <div class="upload-box">
          <strong>Evidence Document</strong>
          <div class="muted" style="margin-bottom:6px;">Saves to <code>evidence/${esc(cid)}/</code></div>
          <input type="file" id="evFileInput" />
          <button class="sm primary" style="margin-top:6px;" onclick="uploadEvidence()">Upload Document</button>
          <ul class="file-list">${evHtml}</ul>
        </div>
        <div class="upload-box">
          <strong>Site Photo (auto-renamed)</strong>
          <div class="muted" style="margin-bottom:6px;">Saves as <code>pictures/${esc(cid)}_nnn_AREA_label.ext</code></div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:6px;">
            <input type="text" id="phArea" placeholder="Area (e.g. ROOF)" />
            <input type="text" id="phLabel" placeholder="Label (e.g. nameplate)" />
          </div>
          <input type="file" id="phFileInput" accept="image/*" />
          <button class="sm primary" style="margin-top:6px;" onclick="uploadPhoto()">Upload Photo</button>
          <ul class="file-list">${phHtml}</ul>
        </div>
      </div>
    </div>

    <div class="section">
      <h4>Quick Add Fact for ${esc(c.code)}</h4>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:6px;align-items:end;">
        <input type="text" id="qfName" placeholder="Fact name" />
        <input type="text" id="qfValue" placeholder="Exact value" />
        <input type="text" id="qfSource" placeholder="Source / date" />
        <button class="sm" onclick="saveQuickFact()">Add Fact</button>
      </div>
      ${DETAIL.facts.length ? `<ul class="file-list" style="margin-top:8px;">${DETAIL.facts.map(f => `<li><span><strong>${esc(f.Fact)}:</strong> ${esc(f.Value)}</span><span class="muted">${esc(f.Source)}</span></li>`).join("")}</ul>` : ""}
    </div>

    <div class="section">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
        <h4 style="margin:0;">Draft Review &amp; Approve</h4>
        <div style="display:flex;gap:6px;">
          <button class="sm" onclick="selectCredit('${esc(cid)}')">Refresh Draft</button>
          <button class="sm" onclick="copyText(DETAIL.draft.comment, 'Portal comment copied')" ${d.comment ? "" : "disabled"}>Copy Comment</button>
          <button class="sm primary" onclick="approveDraft()" ${d.spec_raw ? "" : "disabled"}>Approve &amp; Build Zip</button>
        </div>
      </div>
      ${doubtWarn}
      ${d.spec_error ? `<div class="banner" style="margin:6px 0;">${esc(d.spec_error)}</div>` : ""}
      <div class="grid-2" style="margin-top:8px;">
        <div>
          <strong style="font-size:12px;">comment.txt</strong>
          <div class="code-box">${esc(d.comment || "(not written yet)")}</div>
        </div>
        <div>
          <strong style="font-size:12px;">notes.md (doubts stay here)</strong>
          <div class="code-box">${esc(d.notes || "(no notes.md yet)")}</div>
        </div>
      </div>
      <div style="margin-top:8px;">
        <label class="muted">Open doubts to record in register.xlsx (optional)</label>
        <input type="text" id="approveDoubts" value="${esc(DETAIL.register_row["Open doubts"] || "")}" placeholder="Leave blank if no unresolved doubts" />
      </div>
      ${zipHtml}
    </div>

    <div class="section">
      <h4>Answers Table</h4>
      <table><thead><tr><th>Letter</th><th>Label</th><th>Credits</th></tr></thead><tbody>${answersHtml}</tbody></table>
    </div>

    <div class="section">
      <h4>Inputs Required${DETAIL.part === 2 ? " / Documents &amp; Interviews" : ""}</h4>
      <ul style="margin:0;padding-left:18px;font-size:12.5px;">${inputsHtml}</ul>
      ${docsHtml ? `<h4 style="margin-top:10px;">Part 2 Documents Required</h4><ul style="margin:0;padding-left:18px;font-size:12.5px;">${docsHtml}</ul>` : ""}
      ${intvHtml ? `<h4 style="margin-top:10px;">Part 2 Interview Questions</h4><ul style="margin:0;padding-left:18px;font-size:12.5px;">${intvHtml}</ul>` : ""}
      ${c.dating_rules ? `<h4 style="margin-top:10px;">Dating Rules</h4><div class="muted"><strong>How dated:</strong> ${esc(c.dating_rules.how_dated)}<br><strong>Period:</strong> ${esc(c.dating_rules.period_covered)}<br><strong>Out of date:</strong> ${esc(c.dating_rules.out_of_date)}</div>` : ""}
      ${trapsHtml ? `<h4 style="margin-top:10px;">Traps</h4><ul style="margin:0;padding-left:18px;font-size:12.5px;">${trapsHtml}</ul>` : ""}
    </div>
    `}
  `;
}

function showOutput(title, text, meta="") {
  document.getElementById("outputTitle").textContent = title;
  document.getElementById("outputMeta").textContent = meta;
  document.getElementById("outputPre").textContent = text || "(no output)";
  switchTab("output");
}

async function copyText(text, msg="Copied") {
  try {
    await navigator.clipboard.writeText(text);
    toast(msg);
  } catch {
    const ta = document.createElement("textarea");
    ta.value = text;
    document.body.appendChild(ta);
    ta.select();
    document.execCommand("copy");
    document.body.removeChild(ta);
    toast(msg);
  }
}

async function initRegister() {
  try {
    const res = await api("/api/init", { method: "POST", headers: {"Content-Type":"application/json"}, body: "{}" });
    toast(`Register ready: ${res.total_issues} issues`);
    showOutput("Init Register", (res.logs || []).join("\n") + `\nTotal issues in register: ${res.total_issues}`, "OK");
    await loadState();
  } catch (err) {
    toast(err.message, "err");
  }
}

async function runTool(which) {
  try {
    const res = await api("/api/" + which, { method: "POST", headers: {"Content-Type":"application/json"}, body: "{}" });
    showOutput(which === "check" ? "breeam.py check" : "validate_credits.py", (res.stdout || "") + (res.stderr ? "\n" + res.stderr : ""), res.ok ? "EXIT 0" : "EXIT " + res.code);
    toast(which + " finished");
  } catch (err) {
    showOutput(which, err.message, "ERROR");
    toast(err.message, "err");
  }
}

async function promptSnapshot() {
  const label = window.prompt("Snapshot label (e.g. submission_1):", "submission_1");
  if (!label) return;
  try {
    const res = await api("/api/snapshot", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({ label, all: true }),
    });
    showOutput("breeam.py snapshot", (res.stdout || "") + (res.stderr ? "\n" + res.stderr : ""), "OK");
    toast("Snapshot saved");
  } catch (err) {
    toast(err.message, "err");
  }
}

async function saveBuilding() {
  const payload = {};
  document.querySelectorAll("[data-bkey]").forEach(el => payload[el.dataset.bkey] = el.value);
  try {
    await api("/api/building", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(payload) });
    toast("Building sheet saved");
    await loadState();
  } catch (err) {
    toast(err.message, "err");
  }
}

async function saveFactFromTab() {
  try {
    await api("/api/fact", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({
        Fact: document.getElementById("fName").value,
        Value: document.getElementById("fValue").value,
        Source: document.getElementById("fSource").value,
        Issues: document.getElementById("fIssues").value,
        "Wrong forms": document.getElementById("fWrong").value,
      }),
    });
    toast("Fact saved");
    ["fName","fValue","fSource","fIssues","fWrong"].forEach(id => document.getElementById(id).value = "");
    await loadState();
  } catch (err) {
    toast(err.message, "err");
  }
}

async function saveQuickFact() {
  try {
    await api("/api/fact", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({
        Fact: document.getElementById("qfName").value,
        Value: document.getElementById("qfValue").value,
        Source: document.getElementById("qfSource").value,
        Issues: DETAIL.id,
        "Wrong forms": "",
      }),
    });
    toast("Fact added to " + DETAIL.id);
    await loadState();
    await selectCredit(DETAIL.id);
  } catch (err) {
    toast(err.message, "err");
  }
}

function readAsBase64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result));
    r.onerror = reject;
    r.readAsDataURL(file);
  });
}

async function uploadManual() {
  const f = document.getElementById("manualFileInput").files[0];
  if (!f) return toast("Select a manual .txt file first", "err");
  try {
    const b64 = await readAsBase64(f);
    const res = await api("/api/upload", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({ kind: "manual", filename: f.name, content_base64: b64 }),
    });
    toast("Saved " + res.saved);
    await loadState();
  } catch (err) {
    toast(err.message, "err");
  }
}

async function uploadEvidence() {
  const f = document.getElementById("evFileInput").files[0];
  if (!f) return toast("Select a document first", "err");
  try {
    const b64 = await readAsBase64(f);
    const res = await api("/api/upload", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({ kind: "evidence", code: DETAIL.id, filename: f.name, content_base64: b64 }),
    });
    toast("Saved " + res.saved);
    await loadState();
    await selectCredit(DETAIL.id);
  } catch (err) {
    toast(err.message, "err");
  }
}

async function uploadPhoto() {
  const f = document.getElementById("phFileInput").files[0];
  if (!f) return toast("Select a photo first", "err");
  try {
    const b64 = await readAsBase64(f);
    const res = await api("/api/upload", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({
        kind: "photo",
        code: DETAIL.id,
        filename: f.name,
        area: document.getElementById("phArea").value || "SITE",
        label: document.getElementById("phLabel").value || "photo",
        content_base64: b64,
      }),
    });
    toast("Saved " + res.saved);
    await loadState();
    await selectCredit(DETAIL.id);
  } catch (err) {
    toast(err.message, "err");
  }
}

async function runHandoff() {
  try {
    const res = await api("/api/handoff", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({ code: DETAIL.id }),
    });
    document.getElementById("promptBox").textContent = res.ai_prompt;
    await copyText(res.ai_prompt, "Hand-off generated & AI prompt copied!");
    await loadState();
  } catch (err) {
    toast(err.message, "err");
  }
}

async function approveDraft() {
  try {
    const res = await api("/api/approve", {
      method: "POST",
      headers: {"Content-Type":"application/json"},
      body: JSON.stringify({
        code: DETAIL.id,
        open_doubts: document.getElementById("approveDoubts").value,
      }),
    });
    toast("Pack built: " + res.zip_path);
    await loadState();
    await selectCredit(DETAIL.id);
  } catch (err) {
    toast(err.message, "err");
  }
}

loadState();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def _send_json(self, code: int, obj: dict) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, html: str) -> None:
        raw = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/" or path == "/index.html":
            self._send_html(HTML_PAGE)
            return
        if path == "/api/state":
            self._send_json(200, build_state())
            return
        if path.startswith("/api/credit/"):
            code = urllib.parse.unquote(path[len("/api/credit/"):])
            detail = build_credit_detail(code)
            if detail is None:
                self._send_json(404, {"ok": False, "error": f"Credit not found: {code}"})
            else:
                self._send_json(200, detail)
            return
        self._send_json(404, {"ok": False, "error": "Not found"})

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            payload = self._read_json()
            if path == "/api/init":
                self._send_json(200, do_init())
            elif path == "/api/building":
                self._send_json(200, do_save_building(payload))
            elif path == "/api/fact":
                self._send_json(200, do_save_fact(payload))
            elif path == "/api/upload":
                self._send_json(200, do_upload(payload))
            elif path == "/api/handoff":
                self._send_json(200, do_handoff(payload))
            elif path == "/api/approve":
                self._send_json(200, do_approve(payload))
            elif path == "/api/check":
                self._send_json(200, run_cmd(["tools/breeam.py", "check"]))
            elif path == "/api/validate":
                self._send_json(200, run_cmd(["tools/validate_credits.py"]))
            elif path == "/api/snapshot":
                label = re.sub(r"[^A-Za-z0-9._-]+", "_", str(payload.get("label") or "").strip())
                if not label:
                    raise RuntimeError("Snapshot label is required.")
                args = ["tools/breeam.py", "snapshot", label]
                if payload.get("all"):
                    args.append("--all")
                self._send_json(200, run_cmd(args))
            else:
                self._send_json(404, {"ok": False, "error": f"Unknown endpoint: {path}"})
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})


def main():
    ap = argparse.ArgumentParser(description="BREEAM In-Use V6 Local Workspace UI")
    ap.add_argument("--port", type=int, default=8765, help="Local port (default: 8765)")
    ap.add_argument("--no-browser", action="store_true", help="Do not open a browser window automatically")
    args = ap.parse_args()

    url = f"http://127.0.0.1:{args.port}/"
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"BREEAM In-Use V6 Workspace running at {url}")
    print(f"Project folder: {ROOT}")
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
