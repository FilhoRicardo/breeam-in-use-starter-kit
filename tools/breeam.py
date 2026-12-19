"""BREEAM In-Use project tool. Run from anywhere: python tools/breeam.py <command>

  init [--export blank_export.pdf] [--part 1]   create register.xlsx and folders (never overwrites)
  show                                          building facts, score and open doubts
  map                                           build credit_map.html from the register and evidence zips
  check [--export portal_export.pdf]            check packs, comments, facts and (optionally) the portal export
  snapshot LABEL [--export file.pdf] [--all]    copy what was submitted into _submitted/
Only 'init', 'map' and 'snapshot' write files. 'check' never changes anything.
"""
import argparse, csv, datetime, hashlib, io, itertools, json, re, shutil, sys, zipfile
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "register.xlsx"
CATS = "MAN|HEA|ENE|TRA|WAT|RSC|RSL|LUE|POL"
SHEETS = {
    "Building": ["Key", "Value"],
    "Issues": ["Issue", "Title", "Max", "Credits", "Answer", "Comment", "Open doubts", "Status"],
    "Facts": ["Fact", "Value", "Source", "Issues", "Wrong forms"],
    "Links": ["A", "B", "Kind", "Title", "Why", "Quote A", "Quote B"],
}
BUILDING_KEYS = ["Site name", "Address", "Assessed area", "Scheme", "Parts", "Assessment ref",
                 "Client", "Assessor", "Licence"]
BANNED = ["not verified", "to confirm", "pending", "likely", "assumed", "desk review", "TODO", "(verify)"]

squash = lambda s: re.sub(r"\s+", "", s or "").replace("’", "'")
spaces = lambda s: re.sub(r"\s+", " ", s or "").strip()
compact = lambda c: c.replace(" ", "")
spaced = lambda c: c if " " in c else c[:3] + " " + c[3:]


# ---------------------------------------------------------------- register
def read_register():
    if not REG.exists():
        sys.exit("register.xlsx not found. Run: python tools/breeam.py init")
    wb = openpyxl.load_workbook(REG, data_only=True)
    out = {}
    for name, cols in SHEETS.items():
        rows = []
        if name in wb.sheetnames:
            it = wb[name].iter_rows(values_only=True)
            head = [str(h) for h in next(it)]
            for r in it:
                if any(v not in (None, "") for v in r):
                    d = dict(zip(head, ["" if v is None else v for v in r]))
                    rows.append({c: d.get(c, "") for c in cols})
        out[name] = rows
    out["Building"] = {r["Key"]: str(r["Value"]) for r in out["Building"]}
    return out


def credits_of(row):
    v = row["Credits"]
    return int(v) if str(v).strip().isdigit() else 0


# ---------------------------------------------------------------- evidence zips
def find_zips(code):
    hits = []
    for p in ROOT.rglob(f"{compact(code)}_credit_justification.zip"):
        if not any(part.startswith(("_", ".")) for part in p.relative_to(ROOT).parts[:-1]):
            hits.append(p)
    return hits


def docx_lines(data):
    x = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode("utf-8")
    t = re.sub("<[^>]+>", "", x.replace("</w:p>", "\n"))
    for a, b in (("&lt;", "<"), ("&gt;", ">"), ("&quot;", '"'), ("&apos;", "'"), ("&amp;", "&")):
        t = t.replace(a, b)
    return [l.strip() for l in t.split("\n") if l.strip()]


def read_pack(path, code):
    z = zipfile.ZipFile(path)
    doc = f"{compact(code)}_credit_justification.docx"
    data = z.read(doc) if doc in z.namelist() else None
    return {
        "lines": docx_lines(data) if data else [],
        "docx": data,
        "files": [n.split("/")[-1] for n in z.namelist() if not n.endswith(("/", ".docx"))],
        "zip": path.relative_to(ROOT).as_posix(),
    }


def listed_files(data):
    """File names in the 'FILES TO LOOK AT' table of a justification document."""
    from docx import Document
    for t in Document(io.BytesIO(data)).tables:
        if t.rows and t.rows[0].cells[0].text.strip() == "File":
            return [r.cells[0].text.strip() for r in t.rows[1:]]
    return []


def cited(comment):
    """Files and photo ids named after 'Evidence:' in a comment."""
    if "Evidence:" not in comment:
        return [], []
    tail = comment.split("Evidence:", 1)[1]
    files, photos = [], re.findall(r"\b[A-Z]{3}\d\d[ab]?_\d{3}\b", tail)
    for item in tail.split(";"):
        m = re.match(r"\s*(.+?\.(?:pdf|png|jpe?g|xlsx|docx))(?![\w.])", item, re.I)
        if m and not m.group(1).startswith("photos"):
            files.append(m.group(1).strip())
    return files, photos


# ---------------------------------------------------------------- portal export
def read_export(path):
    import pymupdf
    raw = "\n".join(p.get_text() for p in pymupdf.open(path))
    raw = re.sub(r"Page \d+ of \d+", "", raw)
    raw = "\n".join(l.rstrip() for l in raw.split("\n") if l.strip())
    head = re.compile(rf"^((?:{CATS}) \d{{1,2}}[ab]?) ([^\n]+)\n(?:[^\n]+\n){{0,2}}?Assessment [Cc]riteria", re.M)
    ms = list(head.finditer(raw))
    issues = {}
    for i, h in enumerate(ms):
        code = h.group(1)
        seg = raw[h.start(): ms[i + 1].start() if i + 1 < len(ms) else len(raw)]
        cr = re.search(r"Credits awarded : (\d+)", seg)
        before, _, after = seg.partition(f"Evidence linked to {code}\n")
        after = re.split(r"\nExemplary Credits|\nCategory ", after)[0]
        comments = []
        if "Comments :" in before:
            body = before.split("Comments :", 1)[1]
            comments = [spaces(t) for t in
                        re.split(r"Assessor comment\s*:[^\n]*\(\d\d/\d\d/\d{4}[^)]*\)", body) if t.strip()]
        zips = re.findall(rf"((?:{CATS})\d\d[ab]?)[\s_]+credit[\s_]+justification\.zip", after)
        issues[code] = {"title": h.group(2).strip(), "credits": int(cr.group(1)) if cr else 0,
                        "comments": comments, "zips": zips}
    maxes = {}
    for m in re.finditer(rf"^((?:{CATS}) \d{{1,2}}[ab]?)\n(?:(?!(?:{CATS}) \d)[^\n]*\n){{0,6}}?[^\n]*?(\d+)/(\d+)$",
                         raw, re.M):
        maxes.setdefault(m.group(1), int(m.group(3)))
    for c in issues:
        issues[c]["max"] = maxes.get(c, "")
    total = re.search(r"Total\s+[\d.]+\s+([\d.]+)\s+[\d.]+%\s+-\s+([\d.]+)%\s+Rating\s+(\w+)", raw)
    rp = re.search(r"Reporting period\s*\n\s*Start date(.*?)End date(.*?)This reporting period", raw, re.S)
    return {"issues": issues,
            "total": (float(total.group(1)), float(total.group(2)), total.group(3)) if total else None,
            "period": (spaces(rp.group(1)), spaces(rp.group(2))) if rp else None}


# ---------------------------------------------------------------- init
def cmd_init(a):
    for d in ("pictures", "evidence", "specs", "_reference", "_exports"):
        (ROOT / d).mkdir(exist_ok=True)
    if REG.exists():
        print("register.xlsx already exists, left as it is. Folders checked.")
        return
    if a.export:
        found = read_export(a.export)["issues"]
        part1_max = {"MAN": 0, "HEA": 13, "ENE": 18, "TRA": 4, "WAT": 10, "RSC": 4, "RSL": 5, "LUE": 2, "POL": 5}
        rows = []
        for code, i in found.items():
            num = int(re.search(r"\d+", code).group())
            is_part1 = 0 < num <= part1_max[code[:3]] and code != "ENE 1"
            if a.part == "both" or (a.part == "1") == is_part1:
                rows.append((code, i["title"], i["max"]))
    else:
        with open(ROOT / "tools" / "issues_commercial_v6_part1.csv", encoding="utf-8") as f:
            rows = [(r["Issue"], r["Title"], "") for r in csv.DictReader(f)]
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    widths = {"Building": [18, 80], "Issues": [10, 34, 6, 8, 28, 90, 45, 18],
              "Facts": [34, 24, 44, 24, 24], "Links": [8, 8, 7, 34, 60, 40, 40]}
    for name, cols in SHEETS.items():
        ws = wb.create_sheet(name)
        ws.append(cols)
        if name == "Building":
            for k in BUILDING_KEYS:
                ws.append([k, ""])
        if name == "Issues":
            for code, title, mx in rows:
                ws.append([code, title, mx, "", "", "", "", ""])
        for i, w in enumerate(widths[name]):
            ws.column_dimensions[chr(65 + i)].width = w
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="DDDDDD")
        for row in ws.iter_rows():
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "B2"
    wb.save(REG)
    print(f"register.xlsx created with {len(rows)} issues.")


def cmd_show(a):
    r = read_register()
    for k, v in r["Building"].items():
        print(f"{k}: {v}")
    claimed = [x for x in r["Issues"] if credits_of(x)]
    print(f"\nCredits claimed: {sum(map(credits_of, claimed))} across {len(claimed)} issues")
    for x in r["Issues"]:
        if x["Open doubts"]:
            print(f"OPEN {x['Issue']}: {x['Open doubts']}")
    for f in r["Facts"]:
        print(f"FACT {f['Fact']} = {f['Value']} (source: {f['Source']}; used by {f['Issues']})")


# ---------------------------------------------------------------- check
def cmd_check(a):
    r = read_register()
    fails, warns = [], []
    packs = {}
    for row in r["Issues"]:
        code, n = row["Issue"], credits_of(row)
        comment = str(row["Comment"])
        zips = find_zips(code)
        if len(zips) > 1:
            fails.append(f"{code}: more than one evidence zip: {[p.relative_to(ROOT).as_posix() for p in zips]}")
        if not zips:
            if n:
                fails.append(f"{code}: claims {n} credit(s) but has no evidence zip")
        else:
            p = read_pack(zips[0], code)
            packs[code] = p
            if not p["docx"]:
                fails.append(f"{code}: zip has no justification document")
            else:
                loose = zips[0].with_suffix(".docx")
                if loose.exists() and hashlib.sha1(loose.read_bytes()).digest() != hashlib.sha1(p["docx"]).digest():
                    warns.append(f"{code}: the .docx beside the zip differs from the one inside it")
                missing = [f for f in listed_files(p["docx"]) if f not in p["files"]]
                if missing:
                    fails.append(f"{code}: document lists files that are not in the zip: {missing}")
                text = " ".join(p["lines"]).lower()
                found = [w for w in BANNED if re.search(r"(?<!\w)" + re.escape(w.lower()) + r"(?!\w)", text)]
                if found:
                    warns.append(f"{code}: document contains unfinished wording: {found}")
            m = re.search(r"Credits expected:\s*(\d+)", " ".join(p["lines"]))
            if m and int(m.group(1)) != n and not code.startswith("ENE 0"):
                fails.append(f"{code}: register says {n} credit(s), document says {m.group(1)}")
        if n and not comment:
            fails.append(f"{code}: claims {n} credit(s) but has no comment")
        if comment:
            files, photos = cited(comment)
            if n and "Evidence:" not in comment:
                warns.append(f"{code}: comment does not name its evidence")
            if code in packs:
                names = [f.lower() for f in packs[code]["files"]]
                miss = [f for f in files if f.lower() not in names]
                miss += [i for i in photos if not any(x.startswith(i.lower()) for x in names)]
                if miss:
                    fails.append(f"{code}: comment names files that are not in the zip: {miss}")
        if n and row["Open doubts"]:
            warns.append(f"{code}: open doubt on a claimed issue: {row['Open doubts']}")

    # facts: wrong forms anywhere, right value present where it is used
    corpus = {}
    for row in r["Issues"]:
        c = row["Issue"]
        p = packs.get(c)
        corpus[c] = " ".join([str(row["Comment"])] + (p["lines"] + p["files"] if p else []))
    for f in r["Facts"]:
        value = str(f["Value"])
        for wrong in [w.strip() for w in str(f["Wrong forms"]).split(";") if w.strip()]:
            for c, text in corpus.items():
                if wrong.lower() in text.lower():
                    fails.append(f"{c}: contains '{wrong}', but the recorded fact is {f['Fact']} = {value}")
        for c in [spaced(x.strip()) for x in str(f["Issues"]).split(",") if x.strip()]:
            if value and squash(value).lower() not in squash(corpus.get(c, "")).lower():
                warns.append(f"{c}: does not state '{value}' ({f['Fact']})")

    if a.export:
        check_export(r, read_export(a.export), fails, warns)

    total = sum(map(credits_of, r["Issues"]))
    print(f"Register: {total} credits. Packs found: {len(packs)}.")
    for label, items in (("FAIL", fails), ("WARN", warns)):
        for i in items:
            print(f"{label}  {i}")
    print(f"\n{len(fails)} fail(s), {len(warns)} warning(s).")
    sys.exit(1 if fails else 0)


def check_export(r, e, fails, warns):
    rows = {x["Issue"]: x for x in r["Issues"]}
    if e["total"]:
        total, pct, rating = e["total"]
        print(f"Export: {total:g} credits, {pct}%, {rating}.")
        mine = sum(map(credits_of, r["Issues"]))
        if total != mine:
            fails.append(f"EXPORT: total is {total:g}, register has {mine}")
    else:
        fails.append("EXPORT: could not read the total score")
    for code, row in rows.items():
        x = e["issues"].get(code)
        if x is None:
            warns.append(f"{code}: not found in the export")
            continue
        n = credits_of(row)
        if x["credits"] != n:
            fails.append(f"{code}: export awards {x['credits']}, register says {n}")
        want, zips = compact(code), x["zips"]
        wrong = [z for z in zips if z != want]
        if wrong:
            fails.append(f"{code}: wrong zip linked: {wrong}")
        if zips.count(want) > 1:
            fails.append(f"{code}: zip linked {zips.count(want)} times")
        if want not in zips and find_zips(code):
            (fails if n else warns).append(f"{code}: its zip is not linked")
        comment, got = str(row["Comment"]), x["comments"]
        if x["credits"] and not got:
            fails.append(f"{code}: no assessor comment in the portal")
        if len(got) > 1:
            warns.append(f"{code}: {len(got)} comments in the portal")
        if got and comment and squash(got[-1]) != squash(comment):
            s, t = squash(got[-1]), squash(comment)
            i = next((k for k, (p, q) in enumerate(zip(s, t)) if p != q), min(len(s), len(t)))
            same_words = sorted(re.findall(r"\w+", got[-1])) == sorted(re.findall(r"\w+", comment))
            (warns if same_words else fails).append(
                f"{code}: portal comment differs from the register"
                + (" (same words, different order)" if same_words
                   else f" near '...{s[max(0, i - 30):i + 30]}...'"))
        if got and not comment:
            warns.append(f"{code}: portal has a comment that is not in the register")
    if e["period"]:
        start, end = e["period"]
        if not start or not end:
            warns.append("EXPORT: reporting period is blank (it appears on the certificate)")
        else:
            for fmt in ("%d/%m/%Y", "%d %B %Y", "%Y-%m-%d"):
                try:
                    if datetime.datetime.strptime(end, fmt).date() > datetime.date.today():
                        warns.append(f"EXPORT: reporting period ends in the future ({start} to {end})")
                    break
                except ValueError:
                    pass


# ---------------------------------------------------------------- map
def cmd_map(a):
    r = read_register()
    packs = {}
    for row in r["Issues"]:
        z = find_zips(row["Issue"])
        if z:
            packs[compact(row["Issue"])] = read_pack(z[0], row["Issue"])
    nodes = []
    for row in r["Issues"]:
        cid = compact(row["Issue"])
        p, n = packs.get(cid), credits_of(row)
        answer, why, files, zp = str(row["Answer"]), [], [], ""
        if p:
            L = p["lines"]
            files, zp = p["files"], p["zip"]
            if "ANSWER" in L:
                end = L.index("FILES TO LOOK AT") if "FILES TO LOOK AT" in L else len(L)
                body = [x for x in L[L.index("ANSWER") + 1:end] if x != "WHY"]
                if "CALCULATION" in body:
                    body = body[:body.index("CALCULATION")]
                if body:
                    answer, why = body[0], [re.sub(r"^\d\.\s+", "", x) for x in body[1:]]
        label = f"Credits: {n}" + (f" of {row['Max']}" if row["Max"] != "" else "")
        nodes.append(dict(id=cid, cat=cid[:3], title=str(row["Title"]), got=n, credits=label, answer=answer,
                          why=why, files=files, zip=zp, flag=str(row["Open doubts"])))
    ids = {n["id"] for n in nodes}
    text = {c: spaces(" ".join(p["lines"])) for c, p in packs.items()}
    links, stale = [], []
    for l in r["Links"]:
        x, y = compact(str(l["A"])), compact(str(l["B"]))
        if x not in ids or y not in ids:
            stale.append(f"{x}-{y}: unknown issue code")
            continue
        qa, qb = str(l["Quote A"]), str(l["Quote B"])
        missing = [c for c, q in ((x, qa), (y, qb)) if q and spaces(q) not in text.get(c, "")]
        kind, title = str(l["Kind"]) or "same", str(l["Title"])
        if missing:
            stale.append(f"{x}-{y} '{title}': quote no longer in {missing}")
            kind = "chk"
        links.append(dict(a=x, b=y, kind=kind, title=title, why=str(l["Why"]), qa=qa, qb=qb, key=f"{x}-{y}-{title}"))
    for x, y in itertools.combinations(sorted(packs), 2):
        shared = sorted({f for f in packs[x]["files"] if f.lower().endswith((".jpeg", ".jpg"))} & set(packs[y]["files"]))
        if shared:
            links.append(dict(a=x, b=y, kind="file", title="Shared photo", files=shared, key=f"{x}-{y}-file"))
    b = r["Building"]
    data = dict(nodes=nodes, links=links, total=sum(n["got"] for n in nodes), packs=len(packs),
                built=datetime.datetime.now().strftime("%d %B %Y %H:%M"), site=b.get("Site name") or ROOT.name)
    js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (ROOT / "tools" / "map_template.html").read_text(encoding="utf-8").replace("__DATA__", js)
    (ROOT / "credit_map.html").write_text(html, encoding="utf-8")
    print(f"credit_map.html: {len(nodes)} issues, {data['total']} credits, {len(packs)} packs, {len(links)} links.")
    for s in stale:
        print("STALE LINK", s)


# ---------------------------------------------------------------- snapshot
def cmd_snapshot(a):
    r = read_register()
    out = ROOT / "_submitted" / f"{datetime.date.today().isoformat()}_{a.label}"
    if out.exists():
        sys.exit(f"{out} already exists. Choose another label.")
    (out / "zips").mkdir(parents=True)
    shutil.copy2(REG, out / REG.name)
    if a.export:
        shutil.copy2(a.export, out / Path(a.export).name)
    manifest = []
    for row in r["Issues"]:
        for z in find_zips(row["Issue"])[:1]:
            copy = a.all or credits_of(row) > 0
            if copy:
                shutil.copy2(z, out / "zips" / z.name)
            manifest.append([row["Issue"], credits_of(row), z.relative_to(ROOT).as_posix(),
                             hashlib.sha256(z.read_bytes()).hexdigest(), "yes" if copy else "no"])
    with open(out / "manifest.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Issue", "Credits", "Zip", "SHA256", "Copied"])
        w.writerows(manifest)
    print(f"Snapshot written to {out.relative_to(ROOT).as_posix()} ({len(manifest)} zips listed).")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("--export"); p.add_argument("--part", choices=["1", "2", "both"], default="1")
    sub.add_parser("show")
    sub.add_parser("map")
    p = sub.add_parser("check"); p.add_argument("--export")
    p = sub.add_parser("snapshot"); p.add_argument("label"); p.add_argument("--export"); p.add_argument("--all", action="store_true")
    a = ap.parse_args()
    globals()["cmd_" + a.cmd](a)
