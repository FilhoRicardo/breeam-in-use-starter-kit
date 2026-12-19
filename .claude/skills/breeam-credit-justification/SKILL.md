---
name: breeam-credit-justification
description: Produce the portal-ready credit justification pack (Word doc + evidence zip) and assessor comment for ONE BREEAM In-Use issue, e.g. HEA02, ENE01, TRA04. Use when asked to do, redo or standardise an issue's credit justification, "the doc for the portal", or "HEA0X zip".
---

# BREEAM credit justification pack

One issue in; one zip, one assessor comment and an updated register out.
Zip: `evidence/<CODE>/<CODE>_credit_justification.zip` with the .docx, `evidence/`, `evidence/photos/` and `evidence/maps/` when used. A copy of the .docx sits beside it.
Every issue's doc must look identical. Do not restyle. Build it with `build_credit_doc.py` in this folder.

## Sources
- Manual (authoritative): `_reference/*_manual_text.txt`. Read the issue's full section: answer options, criteria, methodology, evidence requirements.
- Building facts: `python tools/breeam.py show`.
- Evidence: `evidence/<CODE>/`, `pictures/<CODE>_*`.
- Example spec: `spec_example.json`.

## Steps
1. Read the manual section and the evidence. Decide the answer option. Be conservative: drawings and specs are not as-built proof.
2. Write `specs/<CODE>.json` (kept in the project, so the pack can be rebuilt). Paths are relative to the project root.
3. `python -X utf8 .claude/skills/breeam-credit-justification/build_credit_doc.py specs/<CODE>.json`
4. Render to PDF through Word and look at the pages. Page 1 holds everything except maps and photos.
5. Write the assessor comment (see CLAUDE.md, KBCN0962), ending "Evidence: file (page or section); ...; photos CODE_nnn, ..." naming only files that are in the zip.
6. Update the register row: Credits, Answer, Comment, Open doubts, Status "Built". Add shared facts to the Facts sheet and links to other issues to the Links sheet.
7. `python tools/breeam.py map` then `python tools/breeam.py check`.
8. Tell the user the answer and the open doubts.

## Spec fields
`code` (HEA02), `issue_code` (HEA 02), `title` (manual issue title), `output_dir`, `status` (Targeted / Not targeted), `credits_expected`, `credits_max`, `answer_label` ("Answer C"), `answer_text` (exact manual wording of the option, then " - N credit(s)"), `why` (exactly 3 lines), `calc_rows` ([item, value] pairs, last row is the result; omit if no calculation), `calc_result` (one line), `files` (each `{kind: doc|photo, path, why}`; photos may add `caption`), `maps` (optional, each `{path, why}`; PNG from `build_osm_map.py`, its PDF beside it is copied too).

## Page 1 order (fixed)
1. Title, project line, status bar (status, credits expected, answer).
2. ANSWER: the manual's option wording and credits.
3. WHY: 3 short lines in plain words, each a conclusion. Say why a higher option is out if relevant.
4. CALCULATION: only when the answer depends on numbers. Every number shows its source in the row text (drawing, schedule, datasheet). The last row is the result and the line under it states met / not met.
5. FILES TO LOOK AT: every PDF and photo in the pack, one line each on what the reader will see and why it matters. Only include a file if it supports the answer.
Page 2: maps (full width, one per page area), then photos, 3 per row, caption = photo number and what it shows.

## Maps (distances, routes, proximity)
Use for any issue whose answer depends on where things are: TRA 02 public transport, TRA 03 amenities, TRA 01 bike stations, HEA 08 intakes, LUE and POL site questions.
1. Get coordinates from OpenStreetMap, not memory: Nominatim (`nominatim.openstreetmap.org/search`) for named places, Overpass (`railway=tram_stop`, `highway=bus_stop`, `amenity=...`, `leisure=park`) for stops and amenities. Overpass is often overloaded; retry later or use Nominatim. Send a generic User-Agent, no project or client names, one request per second.
2. Write a map spec in the scratchpad (copy `map_example.json`): `origin` (main entrance), `targets`, `radius_m`, `title`, `out_png`.
3. Run `python -X utf8 build_osm_map.py map_spec.json`. It routes on foot with the OSM foot profile, draws the routes, the distance ring, scale bar and the required OpenStreetMap attribution, and prints walking distance, time and straight-line distance per target. Look at the PNG.
4. Put those printed distances in the CALCULATION rows (source = OpenStreetMap route, map on page 2) and add the PNG under `maps` in the doc spec.
5. The distance is the walking route, never the straight line. The entrance position comes from OSM, not a survey: say in chat how it was placed and how much margin the answer has to the threshold.
6. Timetables and frequencies still need a published source (operator or Transport for Ireland page); cite the page in the row text.

## Writing rules
- Conclusions only. No "not verified", "to confirm", "pending", "likely", "assumed", "desk review", no TODO or checklist sections, no confidence ratings.
- Plain words, short sentences. No filler, no background the reader does not need to follow the answer.
- A credit that is not achieved still gets the same doc: answer = the achieved option, credits 0 or lower, WHY says what is missing in one line.
- Photos named in the doc must exist in `pictures/`. A photo from another issue's set may be used where it shows the point; never one of another tenant's unit unless the caption says so.
- Do not invent numbers. If a value is not in a drawing, schedule or datasheet, work from a figure that is, or leave the credit at the lower option.

## Gaps
Doubts, assumptions and boundary questions never go in the doc. Put them in the register and the chat reply, short list: what was assumed, which figure came from where, which photo or file is weak. Record each one in the register "Open doubts" column too.

## Done check
- Zip opens, has the docx, `evidence/` and `evidence/photos/` (and `evidence/maps/` when used).
- Every file in the FILES table is in the zip.
- Calc arithmetic re-checked by hand.
- Doc grep for the banned words above returns nothing.
