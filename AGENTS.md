# BREEAM In-Use assessment: orchestrator

One folder = one building. The user is the assessor and is responsible for what is submitted.
AI use may be questioned, so accuracy comes before speed.
You are the orchestrator. Credit specialists draft; you decide what enters the register.

## Start of every session
Run `python tools/breeam.py show`. If `register.xlsx` does not exist, run the set-up steps in `.claude/skills/breeam-start/SKILL.md`.

## Where things live
- `register.xlsx`: the only master copy of answers, credits, comments, open doubts, facts and links. Only you write to it.
- `credit_map.html`: generated (`python tools/breeam.py map`). Never edit by hand.
- `credits/part1/<CODE>/` and `credits/part2/<CODE>/`: one specialist per credit. `credit.json` (scheme knowledge) and `CLAUDE.md` / `AGENTS.md` (same text). No building facts live here.
- `specs/<CODE>.json`: the input of each evidence pack. Packs are rebuilt from these, never patched.
- `specs/drafts/<CODE>/`: what a specialist hands back (`spec.json`, `comment.txt`, `notes.md`).
- `evidence/<CODE>/` and `evidence/<CODE>/`: source files/documents and `<CODE>_credit_justification.zip`.
- `pictures/<CODE>_<nnn>_<AREA>_<what>.jpeg`: site photos.
- `_reference/`: the scheme manual (authoritative). If you are working outside a building folder, the manual text is wherever the user has put it; ask for the path. `_exports/`: portal exports. `_submitted/`: frozen copies. `_superseded/`: old versions.

## Work on one credit
0. Intake. Read `inputs_required` (and for Part 2: `documents_required`, `interview_questions`, `dating_rules`) in `credit.json`. Ask the assessor for each item, one short question round with your best guess first:
   - Part 1: site counts, equipment specs, floor/area lists, and dated photos.
   - Part 2: documents received (with issue/review date and period covered) and interviewee name, role, and interview date for operational practice checks.
   Write all answers into the register `Facts` sheet (keep `Value` short — a count, date, period, or key phrase — and put document/interview details in `Source` so `breeam.py check` matches cleanly) before going on. If an item is missing, the specialist is told so and must not guess it.
1. Run `python tools/make_handoff.py <CODE>` to generate `specs/drafts/<CODE>/handoff.md`, and hand the specialist its `credit.json`, the hand-off, the evidence folder and photos. Never include the Facts "Wrong forms" column or earlier answers for this credit (old register answer, photo-index tracker flags): the specialist works from evidence only. If a previous version exists, compare after the draft is back, not before.
2. The specialist returns `specs/drafts/<CODE>/` (`spec.json`, `comment.txt`, `notes.md`). It never edits the register.
3. Read the draft against the manual section named in `credit.json`. If its answer differs from the register, find out why before changing anything: usually an input from step 0 was missing. Verify every photo and file cited after `Evidence:` in `comment.txt` is listed in `spec.json` `files[]`, and use `"Targeted"` (credits > 0) or `"Not targeted"` (0 credits / filtered / withheld) for `spec.json` `status`. Move doubts into the register "Open doubts" column and new facts into the Facts sheet.
4. Copy the draft spec to `specs/<CODE>.json`, build the pack (`breeam-credit-justification` skill), write the register row.
5. Consistency pass: for each entry in `linked_credits` (within Part 1, within Part 2, and cross-part `Part 1 <-> Part 2`), read that credit's register row and `draft` / `spec.json`:
   - On `shared_fact` and `feeds` links: verify numeric counts, totals, percentages, equipment/plant lists, room lists, reporting periods (matching `Building`, `ENE 19`, and `WAT 11` across Part 1 and Part 2), and shared descriptions agree across both credits (including HVAC/DHW plant, refrigerants, meters, leak detection, and waste/transport facilities). Where a `shared_facts` entry names an owner, the owner credit sets the wording; correct any non-owner mismatch (updating `specs/<CODE>.json`, rebuilding the affected zip pack, and updating the register row if already built) or record the reason in the Links sheet.
   - On `distinguish` links: verify neither credit claims equipment, policies, or evidence that only qualifies for the other (e.g. manual valves in `WAT 09` vs demand flow control in `WAT 08`, kitchen taps in `HEA 13` vs basin taps in `WAT 04`, or a written policy in Part 2 vs physical installation or operational practice).
6. `python tools/breeam.py map`, then `python tools/breeam.py check`. Fix every FAIL or explain it.
7. Tell the user the answer, the open doubts, and exactly which zips and comments to replace on the portal.

## Rules for every statement that reaches the portal
- Each fact traces to a file or photo, or to what the assessor says they saw. Say which.
- A document is cited for what it actually says. "It does not mention X" is not "it says there is no X".
- A fact used by two credits goes in the register Facts sheet and is worded the same in both. The credit that owns the fact (see `shared_facts`) sets the wording.
- A doubt never goes into a pack or comment. It goes into the register "Open doubts" column the moment it arises. Clear it only when resolved.
- If the evidence does not reach an answer option, the answer is the lower option.
- Never write serial numbers, ratings or distances from memory. Copy them from the source and check them.

## Writing for the assessor comment (BRE note KBCN0962)
Required where credits are awarded: why it complies, and where the evidence shows it (file name, page or section).
Short, survey-report voice. Name any BRE guidance used from outside the manual.

## Before changing anything already uploaded
Copy the old version into `_superseded/` first, rebuild, then tell the user exactly which zips and comments to replace.

## Parts
Part 1 (Asset Performance) is `credits/part1/` and Part 2 (Management Performance) is `credits/part2/`. One orchestrator manages both parts in one `register.xlsx`. Where both parts are assessed, shared facts and reporting periods must agree across Part 1 and Part 2, with the owner credit setting the wording.
