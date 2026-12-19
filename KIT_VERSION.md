# BREEAM In-Use Starter Kit Version

- **Kit version**: `2.3.0`
- **Date**: `2026-12-19`
- **Scheme**: `BREEAM In-Use International Commercial V6` (`SD6063`, Version 6.0.0) — Part 1 Asset Performance & Part 2 Management Performance

## Changelog

### 2.3.0 (2026-12-19)
- Added local HTML dashboard (`tools/ui.py`, Python stdlib + `openpyxl`, bound to `127.0.0.1`) and Windows launcher (`start_ui.bat`) for side-by-side use with VS Code AI chat over the shared project folder.
- Dashboard supports one-click **Init Register (Part 1 + Part 2)** (all 98 issues), `Building & Period` editing, `Facts` editing, evidence upload (`evidence/<CODE>/`), auto-renamed photo upload (`pictures/<CODE>_<nnn>_<AREA>_<what>.ext`), manual `.txt` upload, hand-off & VS Code AI prompt generation (single and linked batch), live draft review with doubt-word and cited-file checks, one-click **Approve & Build Zip**, `breeam.py check`, `validate_credits.py`, and `breeam.py snapshot`.
- Packaged as a single all-in-one zip bundling `tools/breeam.py`, `.claude/skills/breeam-credit-justification/{build_credit_doc.py,SKILL.md,spec_example.json}`, `tools/issues_commercial_v6_part1.csv`, and `requirements.txt` (still excluding the copyrighted manual PDF/text).
- Updated `README.md` and `GUIDE.md` for the single all-in-one pack and local dashboard workflow.

### 2.2.0 (2026-12-18)
- Added [GUIDE.md](GUIDE.md) — a 12-section plain-English assessor guide covering setup, workflow, batching, Part 1 vs Part 2, troubleshooting, limits, and a one-page quick start.
- Shortened `README.md` with upfront Dependencies stating what older v1 tools and Python packages are needed.
- Unified building folder layout across `CLAUDE.md`, `AGENTS.md`, `tools/make_handoff.py`, all 98 specialists, and `credit.json` files to match `breeam.py` (`pictures/`, `evidence/<CODE>/`, `specs/`, `specs/drafts/<CODE>/`, `_reference/`, `_exports/`, `_submitted/`, `_superseded/`).
- Fixed wording drift in `aim` and `question` paraphrases across `44` credits (`credit.json`), keeping each single-sentence and under 100 characters.
- Completed independent read-only manual review across all `96` non-stub credits (`16` in Follow-up 3 + `15` in Follow-up 4 + `65` in Job 4 resumption covering `RSL`, `POL`, `WAT`, `HEA`, and `ENE`, fixing `148` verified real findings overall).
- Hardened `tools/validate_credits.py` and `tools/make_agents_md.py` to skip building-data folders (`evidence/`, `pictures/`, `specs/`, `_reference/`, `_exports/`, `_submitted/`, `_superseded/`) and prefer `_reference/` + `tools/issues_commercial_v6_part1.csv` when run inside a building folder.
- Added explicit `"answer_mode": "single"` to the remaining `21` single-select credits so `100%` of non-stub credits declare `answer_mode`.

### 2.1.1 (2026-12-18)
- **Job 1 (`breeam.py` / `build_credit_doc.py`)**: Documented the `breeam.py init` Part 2 workaround (without `--export`) in `README.md`; added uniform `pack_spec_note.part2_pack_spec_note` across all 35 Part 2 `credit.json` files and documented it in `credits/SCHEMA.md`.
- **Job 2 (Independent 16-credit review)**: Fixed 22 verified real findings across 11 `credit.json` files (`ENE 10`, `ENE 11`, `ENE 13`, `ENE 16`, `RSC 01`, `WAT 01`, `HEA 06`, `WAT 11`, `WAT 12`, `RSL 06`, `RSL 09`).
- **Job 3 (Verbatim reduction)**: Rewrote `aim` and `question` across all 96 non-stub `credit.json` files as single-sentence paraphrases (`<= 80` chars each), cutting verbatim manual line hits (`>= 60` chars) from `376` to `230` (`aim`: `51 -> 0`).

### 2.1.0 (2026-12-18)
- Added all 35 Part 2 (Management Performance) credit specialists (`credits/part2/<CODE>/credit.json`, `CLAUDE.md`, `AGENTS.md`) covering SD6063 manual pages 252–379 and replaced `credits/part2/README.md`.
- Added `tools/issues_commercial_v6_part2.csv` with all 35 Part 2 issue codes and titles in manual order.
- Extended `credits/SCHEMA.md` (schema 0.2) with optional Part 2 fields `documents_required`, `interview_questions`, and `dating_rules`, plus `scheme.part` / `scheme.part_name`.
- Added bidirectional cross-part links (`Part 1 <-> Part 2`) and reporting-period `shared_facts` across 44 Part 1 `credit.json` files and the Part 2 credits.
- Updated `tools/validate_credits.py`, `tools/check_links.py`, and `tools/make_handoff.py` to support both parts, cross-part links, and Part 2 document/date/interview intake.
- Unified `CLAUDE.md` / `AGENTS.md` to orchestrate both Part 1 and Part 2 in one register, including cross-part consistency checks and non-owner pack rebuilds.

### 2.0.1 (2026-12-18)
- Fixed `WAT08/credit.json` `pack_spec_note.calc_rows` to describe WC areas (`flow control device found or none`) rather than fixture valves.
- Added fallback manual-location note alongside `_reference/` in `CLAUDE.md` and every specialist `CLAUDE.md` / `AGENTS.md`.
- Added `ENE 09a` (`District cooling`) and `ENE 09b` (`District heating`) stub folders (`stub: true`) linking to `ENE 05`, `ENE 06`, and `ENE 09`, updated `SCHEMA.md` and `tools/validate_credits.py`, and validated all 63 Part 1 credits.

### 2.0.0 (2026-12-18)
- Expanded Part 1 specialists from the 2-credit initial two (`WAT 08`, `WAT 09`) to **61 of 63 Part 1 credits** across all 8 categories (`HEA`, `ENE`, `TRA`, `WAT`, `RSC`, `RSL`, `LUE`, `POL`).
- Skipped `ENE 09a` (District cooling) and `ENE 09b` (District heating): no standalone sections exist in `SD6063`; their questions live inside `ENE 05` (Q7), `ENE 06` (Q8), and `ENE 09` (Q7).
- Added `tools/validate_credits.py` and `tools/banned_words.txt` to validate schema v0.2, CSV titles, manual page headings, answer tables, `max_credits`, link symmetry, `CLAUDE.md`/`AGENTS.md` parity, and building-free content.
- Added `tools/make_handoff.py` to generate `specs/drafts/<CODE>/handoff.md` with Building details, matched `inputs_required`, relevant `Facts` (omitting `Wrong forms`), and `linked_credits` comments (omitting the credit's own earlier row and tracker sheets).
- Added `tools/check_links.py` to report and verify the 230-link cross-credit graph.
- Updated `credits/SCHEMA.md` with `answer_mode`, `energy_calculator_pool`, `exemplary_credits`, `exemplary`, `asset_type_note`, and `one_way` / `one_way_reason`.
- Updated `CLAUDE.md` / `AGENTS.md` (orchestrator) after blind specialist tests and WAT dry run to standardize `spec.json` `status`, `Evidence:` citation checks, concise `Facts.Value` wording, `make_handoff.py` usage, and `shared_fact` / `distinguish` consistency checks.
- Updated `README.md` for full v2 Part 1 usage on top of v1 tools.
