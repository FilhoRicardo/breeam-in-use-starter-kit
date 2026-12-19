"""Builds <CODE>_credit_justification.zip from a spec JSON.
Usage: python build_credit_doc.py spec.json
Spec keys: see SKILL.md. Relative paths are from the project root. Header text comes from register.xlsx.
"""
import os, sys, json, shutil, zipfile, tempfile
from pathlib import Path
import openpyxl
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from PIL import Image, ImageOps

spec = json.load(open(sys.argv[1], encoding="utf8"))
CODE = spec["code"]
ROOT = Path(__file__).resolve().parents[3]
full = lambda p: str(p if os.path.isabs(p) else ROOT / p)
OUT_DIR = full(spec.get("output_dir", f"evidence/{CODE}"))
for item in spec["files"] + spec.get("maps", []): item["path"] = full(item["path"])
wb = openpyxl.load_workbook(ROOT / "register.xlsx", data_only=True)
BLD = {r[0]: str(r[1] or "") for r in wb["Building"].iter_rows(min_row=2, values_only=True) if r[0]}
if spec.get("assessed_area"): BLD["Assessed area"] = spec["assessed_area"]  # short form for the header
SITE = ", ".join(x for x in (BLD.get("Site name"), BLD.get("Address")) if x)
if not SITE or not BLD.get("Scheme"): sys.exit("Fill Site name, Address and Scheme in register.xlsx, Building sheet.")
B = tempfile.mkdtemp(prefix=CODE + "_")
os.makedirs(B + "/evidence/photos"); os.makedirs(B + "/tmp")
maps = spec.get("maps", [])
if maps: os.makedirs(B + "/evidence/maps")

docs = [f for f in spec["files"] if f.get("kind", "doc") == "doc"]
photos = [f for f in spec["files"] if f.get("kind") == "photo"]
for f in docs: shutil.copy(f["path"], f"{B}/evidence/{os.path.basename(f['path'])}")
for f in photos: shutil.copy(f["path"], f"{B}/evidence/photos/{os.path.basename(f['path'])}")
for m in maps:
    shutil.copy(m["path"], f"{B}/evidence/maps/{os.path.basename(m['path'])}")
    pdf = m["path"].rsplit(".", 1)[0] + ".pdf"
    if os.path.exists(pdf): shutil.copy(pdf, f"{B}/evidence/maps/{os.path.basename(pdf)}")

d = Document()
s = d.sections[0]
s.page_width, s.page_height = Cm(21.0), Cm(29.7)
s.left_margin = s.right_margin = Cm(2.0); s.top_margin = s.bottom_margin = Cm(1.8)
st = d.styles['Normal']; st.font.name = 'Arial'; st.font.size = Pt(9)
st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Arial')

def run(p, t, b=False, sz=9, col=None):
    r = p.add_run(t); r.bold = b; r.font.size = Pt(sz); r.font.name = 'Arial'
    if col: r.font.color.rgb = RGBColor.from_string(col)
def para(t="", b=False, sz=9, col=None, after=2, before=0):
    p = d.add_paragraph(); p.paragraph_format.space_after = Pt(after); p.paragraph_format.space_before = Pt(before)
    if t: run(p, t, b, sz, col)
    return p
def heading(t):
    p = para(t, True, 9, "555555", 3, 10); p.paragraph_format.keep_with_next = True
    bd = OxmlElement('w:pBdr'); bt = OxmlElement('w:bottom')
    for k, v in (('val','single'),('sz','4'),('space','1'),('color','CCCCCC')): bt.set(qn('w:'+k), v)
    bd.append(bt); p._p.get_or_add_pPr().append(bd)
def borders(t):
    bd = OxmlElement('w:tblBorders')
    for e in ('top','left','bottom','right','insideH','insideV'):
        x = OxmlElement('w:'+e)
        for k, v in (('val','single'),('sz','4'),('space','0'),('color','BBBBBB')): x.set(qn('w:'+k), v)
        bd.append(x)
    t._tbl.tblPr.append(bd)
def shade(c, fill):
    sh = OxmlElement('w:shd'); sh.set(qn('w:val'),'clear'); sh.set(qn('w:color'),'auto'); sh.set(qn('w:fill'),fill)
    c._tc.get_or_add_tcPr().append(sh)
def cell(c, t, b=False, sz=8.5, col=None, fill=None, right=False):
    c.text = ""; p = c.paragraphs[0]; p.paragraph_format.space_after = Pt(1); p.paragraph_format.space_before = Pt(1)
    if right: p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run(p, t, b, sz, col)
    if fill: shade(c, fill)
def widths(t, ws):
    t.autofit = False
    for row in t.rows:
        for c, w in zip(row.cells, ws): c.width = Cm(w)

para(f"{spec['issue_code']}  |  {spec['title']}", True, 18, None, 2)
para("  |  ".join(x for x in (BLD.get("Scheme"), BLD.get("Parts"), SITE + (f" ({BLD['Assessed area']})" if BLD.get("Assessed area") else "")) if x), False, 8.5, "666666", 6)

t = d.add_table(rows=1, cols=3); borders(t)
cell(t.rows[0].cells[0], f"Status: {spec['status']}", True, 10, "FFFFFF", "1F7A3D" if spec['credits_expected'] else "7F7F7F")
cell(t.rows[0].cells[1], f"Credits expected: {spec['credits_expected']} of {spec['credits_max']}", True, 10)
cell(t.rows[0].cells[2], spec["answer_label"], True, 10)
widths(t, [5.0, 6.5, 5.5])

heading("ANSWER")
para(spec["answer_text"], True, 10.5, None, 3)

heading("WHY")
for i, w in enumerate(spec["why"], 1): para(f"{i}.  {w}", after=1)

if spec.get("calc_rows"):
    heading("CALCULATION")
    rows = spec["calc_rows"]
    t = d.add_table(rows=len(rows)+1, cols=2); borders(t)
    cell(t.rows[0].cells[0], "Item", True, 8.5, None, "EDEDED"); cell(t.rows[0].cells[1], "Value", True, 8.5, None, "EDEDED", right=True)
    for i, (a, v) in enumerate(rows, 1):
        last = i == len(rows)
        cell(t.rows[i].cells[0], a, last, 8.5, None, "E6F2EA" if last else None)
        cell(t.rows[i].cells[1], v, True, 8.5, None, "E6F2EA" if last else None, right=True)
    widths(t, [13.5, 3.5])
    if spec.get("calc_result"): para(spec["calc_result"], True, 9, "1F7A3D", 2, 3)

heading("FILES TO LOOK AT")
t = d.add_table(rows=1, cols=2); borders(t)
cell(t.rows[0].cells[0], "File", True, 8.5, None, "EDEDED"); cell(t.rows[0].cells[1], "Why look at it", True, 8.5, None, "EDEDED")
for f in docs + maps + photos:
    r = t.add_row(); cell(r.cells[0], os.path.basename(f["path"]), False, 7.5); cell(r.cells[1], f["why"], False, 8)
widths(t, [7.2, 9.8])

if maps:
    d.add_page_break(); heading("MAPS")
    para("OpenStreetMap routes and distances. Files are in the evidence/maps folder (PNG and PDF).", False, 8, "666666", 4)
    for m in maps:
        im = Image.open(m["path"]).convert("RGB"); im.thumbnail((1800, 1800)); mp = f"{B}/tmp/map_{os.path.basename(m['path'])}.jpg"; im.save(mp, quality=85)
        wcm = 17.0; hcm = wcm * im.height / im.width
        if hcm > 22.0: hcm = 22.0; wcm = hcm * im.width / im.height
        pm = d.add_paragraph(); pm.alignment = WD_ALIGN_PARAGRAPH.CENTER; pm.add_run().add_picture(mp, width=Cm(wcm))
if photos:
    d.add_page_break(); heading("PHOTOS")
    para("Files are in the evidence/photos folder.", False, 8, "666666", 4)
    nrows = ((len(photos) + 2) // 3) * 2
    t = d.add_table(rows=nrows, cols=3)
    for i, f in enumerate(photos):
        im = ImageOps.exif_transpose(Image.open(f["path"])).convert("RGB"); im.thumbnail((1400, 1400))
        tp = f"{B}/tmp/{i}.jpg"; im.save(tp, quality=82)
        r, c = (i // 3) * 2, i % 3
        pc = t.rows[r].cells[c].paragraphs[0]; pc.alignment = WD_ALIGN_PARAGRAPH.CENTER
        wcm = 5.2; hcm = wcm * im.height / im.width
        if hcm > 7.2: hcm = 7.2; wcm = hcm * im.width / im.height
        pc.add_run().add_picture(tp, width=Cm(wcm))
        parts = os.path.basename(f["path"]).split("_"); num = parts[1] if len(parts) > 1 else parts[0]
        cell(t.rows[r+1].cells[c], f"{num}: {f.get('caption', f['why'])}", False, 7.5, "333333")
    widths(t, [5.7, 5.7, 5.7])

run(s.footer.paragraphs[0], f"{spec['issue_code']} credit justification  |  {SITE}", False, 7.5, "888888")
d.save(f"{B}/{CODE}_credit_justification.docx")

os.makedirs(OUT_DIR, exist_ok=True)
out = f"{OUT_DIR}/{CODE}_credit_justification.zip"
if os.path.exists(out): os.remove(out)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, fs in os.walk(B):
        if os.path.basename(root) == "tmp": continue
        for f in fs:
            full = os.path.join(root, f); z.write(full, os.path.relpath(full, B))
shutil.copy(f"{B}/{CODE}_credit_justification.docx", f"{OUT_DIR}/{CODE}_credit_justification.docx")
print(out)
