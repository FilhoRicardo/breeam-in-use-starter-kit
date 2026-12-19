# BREEAM In-Use Starter Kit — Assessor Guide

Plain-English guide for BREEAM In-Use assessors using this kit with an AI coding assistant (for example, Claude Code or another tool that reads `AGENTS.md`). You do not need to be a programmer.

---

## 1. What this kit is — and what it does not do

This kit turns each BREEAM In-Use credit into a small, focused rule set (`credit.json` plus instructions). An AI assistant reads one credit's rules, checks the evidence you provide, and drafts your portal comment and justification pack inputs.

- **It helps you draft and check.** It tracks shared facts across credits, keeps doubts out of portal comments, and builds structured hand-offs.
- **It does not replace you.** You are the licensed assessor and remain responsible for every answer, calculation, photo, and file uploaded to the BREEAM portal.
- **It does not read photos better than a person.** Always inspect photos, labels, drawings, and signed PDFs yourself.
- **It never replaces the manual.** BRE's **SD6063 Technical Manual** is always authoritative.

---

## 2. What you need before you start

This starter kit is an **all-in-one pack**: it already includes `tools/breeam.py`, `.claude/skills/breeam-credit-justification/build_credit_doc.py`, both issue CSVs, the local HTML dashboard (`tools/ui.py` + `start_ui.bat`), and all 98 credit specialists. You only need to supply the items below.

| Item | What it does | Where it comes from |
|---|---|---|
| AI coding assistant (in VS Code) | Reads `CLAUDE.md` (Claude Code) or `AGENTS.md` (other compatible assistants) and drafts outputs | Your desktop or IDE, opened on the same project folder |
| Python 3.10+ | Runs the dashboard, register, pack builder, hand-off, and check scripts | Install from python.org, then run `pip install -r requirements.txt` |
| **SD6063 manual text** | Authoritative criteria and tables | Export your licensed manual PDF to `_reference/SD6063_manual_text.txt` (or upload it inside the dashboard) |
| `tools/map_template.html` *(optional)* | HTML template used only by `breeam.py map` | Not bundled in this pack |

---

## 3. Start a new building, step by step

A **building folder** is one normal folder on your computer containing everything for one asset.

### Option A — Local HTML Dashboard + VS Code (recommended)

1. Unzip this all-in-one pack into a new folder for the building (so `start_ui.bat`, `GUIDE.md`, `CLAUDE.md`, `AGENTS.md`, `credits/`, and `tools/` sit at the top level).
2. Double-click **`start_ui.bat`** (or run `python tools/ui.py`). A local dashboard opens at `http://127.0.0.1:8765` (nothing leaves your computer).
3. Put your manual text file at `_reference/SD6063_manual_text.txt` — or use the **Upload Manual .txt** button in the yellow banner at the top of the dashboard.
4. Click **Init Register (Part 1 + Part 2)**. This creates the folders, creates `register.xlsx`, and adds all `63` Part 1 rows **plus** all `35` Part 2 rows automatically.
5. Open the **Building & Period** tab, fill in the site details (including `Reporting period` for Part 2), and click **Save to register.xlsx**.
6. Open the **same building folder in VS Code**. When you select a credit in the dashboard, upload evidence/photos (photos are auto-renamed to `<CODE>_<nnn>_<AREA>_<what>.ext`), click **Generate Hand-off & Copy AI Prompt**, paste the prompt into VS Code's AI chat, wait for the AI to write `specs/drafts/<CODE>/`, then return to the dashboard and click **Refresh Draft** -> **Approve & Build Zip**.

### Option B — Command line only

1. Unzip this pack into a new building folder and put your manual text file at `_reference/SD6063_manual_text.txt`.
2. Open a terminal inside the building folder and run:

   ```text
   python tools/breeam.py init --part 1
   ```

   If you have a blank BREEAM portal export PDF and want both parts created together, run:

   ```text
   python tools/breeam.py init --export _exports/blank_export.pdf --part both   (not tested)
   ```

3. **Adding Part 2 rows without a blank export PDF:** Without `--export`, `breeam.py init` always reads only `issues_commercial_v6_part1.csv` (`63` Part 1 rows), even if you pass `--part both`. Either click **Init Register (Part 1 + Part 2)** in `tools/ui.py`, or open `register.xlsx`, go to the `Issues` sheet, and paste the `35` `(Issue, Title)` rows from `tools/issues_commercial_v6_part2.csv` below the Part 1 rows (leave the other columns blank).
4. Fill in the `Building` sheet of `register.xlsx`: `Site name`, `Address`, `Assessed area`, `Scheme`, `Parts`, `Assessment ref`, `Client`, `Assessor`, `Licence`, plus add a row called `Reporting period` if you are assessing Part 2.
5. Run `python tools/breeam.py show` to confirm the register opens cleanly.

### Folder layout used across the whole kit

This layout matches what `breeam.py` and `build_credit_doc.py` create and read.

| Folder | Created by `breeam.py init`? | What goes inside |
|---|---|---|
| `register.xlsx` | Yes | Master record of `Building`, `Issues`, `Facts`, and `Links` |
| `pictures/` | Yes | Site photos named `<CODE>_<nnn>_<AREA>_<what>.jpeg` (example: `WAT09_001_GFWC_basin_valve.jpeg`) |
| `evidence/<CODE>/` | `evidence/` yes; `<CODE>/` you or the pack builder | Source PDFs, spreadsheets, drawings, interview notes, and `<CODE>_credit_justification.zip` |
| `specs/` | Yes | Final pack specs (`specs/<CODE>.json`) copied from approved drafts |
| `specs/drafts/<CODE>/` | **No** (created by `make_handoff.py`) | Working drafts: `handoff.md`, `spec.json`, `comment.txt`, `notes.md` |
| `_reference/` | Yes | `_reference/SD6063_manual_text.txt` (manual text) |
| `_exports/` | Yes | Portal export PDFs |
| `_submitted/` | Only when `snapshot` runs | Frozen dated copies of submitted registers and packs |
| `_superseded/` | **No** (create yourself when needed) | Old versions of any pack before you replace an uploaded zip |

**File naming rules**
- Photos: `WAT09_001_GFWC_basin_valve.jpeg` (credit code, 3-digit sequence, short area code, short description).
- Documents: clear, descriptive names with dates when relevant, for example `EnvPolicy_2026-01.pdf` or `Boiler_Datasheet.pdf`. Avoid spaces or unusual symbols if possible.
- Never rename a file inside `specs/<CODE>.json` without rebuilding the zip pack.

---

## 4. How a credit gets done

Each credit follows the same seven steps inside `CLAUDE.md` / `AGENTS.md`:

1. **Intake.** The assistant reads `inputs_required` (and for Part 2: `documents_required`, `interview_questions`, `dating_rules`) in `credits/part1/<CODE>/credit.json` or `credits/part2/<CODE>/credit.json`. It asks you one short round of questions and writes short, exact answers into the `Facts` sheet of `register.xlsx`.
2. **Hand-off.** Run:

   ```text
   python tools/make_handoff.py WAT09
   ```

   This creates `specs/drafts/WAT09/handoff.md` with building details, relevant `Facts` rows, and neighbour credit comments — while **hiding** the `Wrong forms` column and this credit's own earlier answer so the draft stays independent.
3. **Specialist draft.** Ask the assistant to act as the `<CODE>` specialist using `credits/part1/<CODE>/CLAUDE.md` (or `part2`), `credit.json`, `handoff.md`, `evidence/<CODE>/`, and `pictures/`. It writes three files in `specs/drafts/<CODE>/`:
   - `spec.json` — the structured input for the Word/zip pack builder (JSON is a plain text data format using `"key": "value"` pairs).
   - `comment.txt` — the short portal comment ending with `Evidence: ...`.
   - `notes.md` — **all doubts**, missing items, and questions for you.
4. **Review & doubts.** Compare the draft against the manual section. Check every file listed after `Evidence:` in `comment.txt` is inside `spec.json` `files[]`. Move any doubts from `notes.md` into the `Open doubts` column of `register.xlsx`. Never leave doubts inside `comment.txt` or `spec.json`.
5. **Build the pack & update the register.** Copy `specs/drafts/<CODE>/spec.json` to `specs/<CODE>.json` and run:

   ```text
   python .claude/skills/breeam-credit-justification/build_credit_doc.py specs/WAT09.json
   ```

   This creates `evidence/WAT09/WAT09_credit_justification.zip` containing a formatted `.docx` summary plus copies of every cited evidence file and photo. Update the `<CODE>` row in `register.xlsx`.
6. **Consistency pass.** Check every neighbour listed under `linked_credits` in `credit.json` (both within the same part and across Part 1 and Part 2). If counts, plant lists, or reporting periods disagree, fix the non-owner credit (and rebuild its `.json` and `.zip` pack if already built).
7. **Check, map, and upload.** Run `python tools/breeam.py check` (and `python tools/breeam.py map` `(not tested)` if you have `map_template.html`). Fix every `FAIL`, then upload only the approved `<CODE>_credit_justification.zip` and paste `comment.txt` into the BREEAM portal.

### Small invented example (`WAT 09` at "Example Office")

- **Intake (`Facts` sheet):** `Water-using fixture inventory total` = `8 fixtures (4 toilets, 4 wash basins; 0 urinals, 0 showers, 0 white goods)`, Source = `Site visit 2026-03-10`.
- **Hand-off:** `python tools/make_handoff.py WAT09` writes `specs/drafts/WAT09/handoff.md`.
- **Draft `comment.txt`:** `All 8 water-using fixtures (4 toilets, 4 wash basins) have accessible isolation valves fitted; no urinals, showers, or white goods are present. Evidence: WAT09_001_GFWC_wc_valve.jpeg; WAT09_002_GFWC_basin_valve.jpeg; fixture_schedule.pdf.`
- **Draft `notes.md`:** `Confirm whether tea-point tap on floor 1 is cold-only or fed via an under-sink heater.` (Stays out of `comment.txt` until resolved.)
- **Pack built:** `evidence/WAT09/WAT09_credit_justification.zip`.

---

## 5. Which files the assistant reads (and what not to edit)

| File | What it is | Edit by hand? |
|---|---|---|
| `CLAUDE.md` | Orchestrator instructions (read by Claude Code) | Only when updating workflow rules |
| `AGENTS.md` | Exact copy of `CLAUDE.md` (read by tools expecting `AGENTS.md`) | **Never** — run `python tools/make_agents_md.py` instead |
| `credits/part1/<CODE>/credit.json` | Scheme rules for one Part 1 credit (same for `part2/`) | Only if fixing a manual error (then run `validate_credits.py`) |
| `register.xlsx` | Single master copy of building facts, answers, doubts, and links | You may update `Building` and `Facts` (close Excel before running scripts) |
| `credit_map.html` | Visual link map generated by `breeam.py map` `(not tested)` | **Never** — regenerate with the script |
| `evidence/<CODE>/<CODE>_credit_justification.zip` | Final generated upload pack | **Never** — edit `specs/<CODE>.json` and rebuild |

---

## 6. Working in batches

- Work in small groups of **3 to 6 linked credits** at a time. That keeps shared facts fresh and avoids conflicting drafts.
- Good starting groups:
  - **Water fixtures:** `WAT 09` first (owns the fixture count), then `WAT 02`–`WAT 06` and `HEA 13`.
  - **Energy services:** `ENE 01` first (declares which services exist), then `ENE 05`, `ENE 06`, `ENE 09`, `ENE 10`, `ENE 11`.
  - **Refrigerants (cross-part):** `POL 04`, `POL 05`, and Part 2 `POL 08` together.
  - **Reporting period (cross-part):** agree the 11–13 month period once on `Building`, then do `ENE 19`, `ENE 23`, `WAT 11`, `WAT 13`.
- Always finish the `Facts` sheet for a group before starting specialists.

---

## 7. Part 1 and Part 2: what differs

| Topic | Part 1 (`credits/part1/`) | Part 2 (`credits/part2/`) |
|---|---|---|
| Focus | Physical asset & installed plant | Management policies, records & practice |
| Main evidence | Site photos, drawings, datasheets, counts | Dated policies, logs, minutes, certificates, interviews |
| Dating | Photo/survey dates where criteria require | Every document needs an **issue/review date** and **period covered** |
| Interviews | Usually not required | Required when practice cannot be proven on paper alone (record interviewee name, role, and date) |
| Pack spec (`spec.json`) | Standard `calc_rows` + `files` (`doc` / `photo`) | Same builder fields: put dates, period covered, and interview details in `calc_rows` and `why`; attach files with `kind: "doc"`; keep `credits_expected` as standard credits only and put exemplary credits in `answer_label`/`answer_text`/`calc_result` |

**Cross-part rules**
- **Reporting period:** Must match across `Building`, `ENE 19`, `WAT 11`, and linked reporting credits (`ENE 23`, `WAT 13`, `WAT 14`, `MAN 04`).
- **Policies are not practice:** Unless the manual says a policy alone is enough, a written policy does not prove day-to-day compliance.
- **Exact wording:** Never write *"the document says there is no X"* when it simply does not mention X.
- **Shared facts:** Where a `shared_facts` entry names an **owner credit**, that credit sets the wording for both parts.

---

## 8. Rules the kit follows (and "inputs missing")

- **Lower option wins.** When evidence does not clearly reach a higher option, pick the lower verified option.
- **Doubts never enter portal outputs.** Open questions go only in `notes.md` and `register.xlsx` (`Open doubts`).
- **Every fact traces to a source.** Cite the exact file name, page, sheet, photo, or dated assessor observation.
- **Never work from memory.** Copy counts, ratings, serial numbers, and dates directly from the source.

**When a specialist says "inputs missing":** Do not ask it to guess. Collect the missing fact, document, date, or photo, write it into the `Facts` sheet (or save the file in `evidence/<CODE>/`), re-run `python tools/make_handoff.py <CODE>`, and re-run the specialist.

---

## 9. Before you submit

Run this final check before uploading to the BREEAM portal:

1. Close `register.xlsx` in Excel so scripts can read it.
2. Run `python tools/breeam.py check`. Resolve every `FAIL` and review every `WARN`.
3. Check the `Open doubts` column in `register.xlsx` — no unresolved doubt should remain on any credit claiming credits.
4. Spot-check every calculated percentage, fixture total, and `Evidence:` filename against the actual files inside each zip.
5. Save a frozen copy:

   ```text
   python tools/breeam.py snapshot v1_submission
   ```

   This copies `register.xlsx`, every zip claiming credits (add `--all` to copy zero-credit zips too), and a SHA-256 `manifest.csv` into `_submitted/`.
6. If you have a portal export PDF, compare it using `python tools/breeam.py check --export _exports/portal_export.pdf` `(not tested)`.

**What `breeam.py check` cannot see:** It cannot read photos, verify whether a PDF really proves compliance, check whether a number is physically right, or catch subtle meaning differences where the exact `Facts.Value` wording was paraphrased. That review is always yours.

---

## 10. Troubleshooting

| # | Problem | Likely cause | Fix |
|---|---|---|---|
| 1 | `PermissionError` or file locked on `register.xlsx` | `register.xlsx` is open in Excel | Close Excel and re-run the command. |
| 2 | `breeam.py init --part both` creates only `63` rows | No `--export` PDF was supplied, so it reads only Part 1 CSV | Paste the `35` rows from `tools/issues_commercial_v6_part2.csv` into the `Issues` sheet (Section 3, step 5). |
| 3 | `make_handoff.py` shows `not recorded` for a fact you entered | The `Facts.Issues` column does not list `<CODE>` (or keywords do not match) | Add `<CODE>` to the `Issues` column in `Facts`, keep `Value` short, and re-run `make_handoff.py`. |
| 4 | `build_credit_doc.py` exits with `Fill Site name, Address and Scheme` | Blank required cells on the `Building` sheet | Fill `Site name`, `Address`, and `Scheme` in `register.xlsx` and re-run. |
| 5 | `build_credit_doc.py` fails with `FileNotFoundError` | A path in `specs/<CODE>.json` `files[]` is wrong or uses an old folder name | Check paths are relative to the building root (`evidence/<CODE>/...`, `pictures/...`) and exist. |
| 6 | `breeam.py check` fails: `document lists files that are not in the zip` | Zip was altered or built from an older spec | Do not edit zips by hand; update `specs/<CODE>.json` and rebuild with `build_credit_doc.py`. |
| 7 | `breeam.py check` prints many `WARN: does not state '...'` lines | `comment.txt` paraphrased a long `Facts.Value` string | Check whether the fact truly agrees; shorten `Facts.Value` (put extra detail in `Source`) or match the exact value. |
| 8 | `validate_credits.py` fails after editing `credit.json` | Typo in answer label, missing key, broken link, or banned word | Read the exact `ERR :` line printed by `validate_credits.py`, fix `credit.json`, and re-run. |
| 9 | `make_agents_md.py --check` reports `CLAUDE.md and AGENTS.md differ` | `CLAUDE.md` was edited without syncing `AGENTS.md` | Run `python tools/make_agents_md.py` to overwrite `AGENTS.md` with the exact copy. |
| 10 | `breeam.py map` fails looking for `map_template.html` | Older v1 HTML template was not copied into `tools/` | Copy `map_template.html` from the v1 toolkit into `tools/map_template.html`. |

---

## 11. Limits and untested areas (honestly)

- **Not yet tested on a real building.** All tests so far used invented data, stub PDFs, and placeholder images.
- **Part 2 packs tested with invented evidence only.** The builder creates valid `.docx`/`.zip` packs for Part 2 when dates, periods, and interviews are placed in `calc_rows` and `why`, but it has no native Part 2 metadata fields.
- **Independent review coverage.** All `96` non-stub credits (`61` Part 1 + `35` Part 2; `ENE 09a`/`ENE 09b` are stubs) have had an independent read-only review against the manual (`100%` coverage).
- **Commands not tested in this build environment:** `breeam.py init --export blank_export.pdf --part both`, `breeam.py map`, and `breeam.py check --export portal_export.pdf` (no blank export PDF, `map_template.html`, or portal export PDF was supplied).
- **Scheme scope:** Commercial V6 (`SD6063`, v6.0.0) only. Other asset types or versions require updated `credit.json` files.

---

## 12. Quick Start (one page)

1. **Unzip:** Extract this all-in-one pack into a new building folder (no separate v1 copy step needed).
2. **Add manual:** Save the licensed manual text at `_reference/SD6063_manual_text.txt` (or upload it in the dashboard banner).
3. **Start dashboard + VS Code:** Double-click **`start_ui.bat`** (opens `http://127.0.0.1:8765`) and open the same folder in VS Code.
4. **Initialise register:** Click **Init Register (Part 1 + Part 2)** in the dashboard to create `register.xlsx` with all `98` issues (`63` Part 1 + `35` Part 2). *(CLI alternative: `python tools/breeam.py init --part 1`, then append `tools/issues_commercial_v6_part2.csv`.)*
5. **Fill `Building & Period`:** Enter site name, address, area, scheme, parts, ref, client, assessor, licence, and (for Part 2) `Reporting period`, then click **Save to register.xlsx**.
6. **Verify kit health (optional):** Click **Validate Kit** in the dashboard, or run:
   - `python tools/make_agents_md.py --check`
   - `python tools/validate_credits.py`
   - `python tools/check_links.py`
7. **For each credit (or batch of 3–6 linked credits):**
   - Select the credit in the dashboard; upload evidence documents (`evidence/<CODE>/`) and photos (auto-renamed to `pictures/<CODE>_<nnn>_<AREA>_<what>.ext`).
   - Record intake facts (and Part 2 dates/periods/interviews) via **Quick Add Fact** or the **Facts** tab.
   - Click **Generate Hand-off & Copy AI Prompt** (or **Copy Batch Prompt (linked)**) and paste it into VS Code AI chat.
   - Once the AI writes `specs/drafts/<CODE>/{spec.json,comment.txt,notes.md}`, click **Refresh Draft**, check there are zero doubt words, enter any unresolved doubts in the `Open doubts` field, and click **Approve & Build Zip**.
8. **Consistency & final checks:**
   - Check linked credits (including Part 1 <-> Part 2 shared facts and reporting period).
   - Click **Run Check** (`python tools/breeam.py check`) and fix every `FAIL`.
   - Click **Snapshot** (`python tools/breeam.py snapshot submission_1`).
9. **Upload:** Upload each approved `evidence/<CODE>/<CODE>_credit_justification.zip` and paste **Copy Comment** into the portal.
