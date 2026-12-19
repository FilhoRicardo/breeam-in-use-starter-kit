# BREEAM In-Use All-in-One Starter Kit (v2.3)

This single pack helps a BREEAM In-Use assessor work with an AI coding assistant on **International Commercial V6 (SD6063)**, covering both **Part 1 (Asset Performance)** and **Part 2 (Management Performance)**.
It includes the local HTML workspace (`tools/ui.py` + `start_ui.bat`), one orchestrator, `98` credit specialists (`63` Part 1 folders including `ENE 09a`/`09b` stubs, `35` Part 2 folders), the register tool (`tools/breeam.py`), the Word/zip pack builder (`.claude/skills/breeam-credit-justification/build_credit_doc.py`), and both issue CSVs.
It contains scheme rules, tools, and the bundled `SD6063` manual text at `_reference/SD6063_manual_text.txt` — never real building data or photos.

## Quick start (2 steps)

1. **Clone** this repository into a new folder for your building:
   ```text
   git clone <repo-url> <project-folder>
   ```
   `_reference/SD6063_manual_text.txt` is already included, so no extra files need to be copied. (`.gitignore` excludes `register.xlsx`, `evidence/`, `pictures/`, `specs/`, and exports so building data stays out of the repo.)
2. **Start:** double-click **`start_ui.bat`** to open the local HTML dashboard (`http://127.0.0.1:8765`), and open the **same folder in VS Code** for your AI assistant chat.

## Only external requirements

- **Python 3.10+** with the packages in `requirements.txt` (`pip install -r requirements.txt`)
- An AI coding assistant in VS Code (for example, Claude Code reading `CLAUDE.md` or another assistant reading `AGENTS.md`)
- Note: `tools/map_template.html` (for the optional `breeam.py map` command) is **not** included.

## What is in this repo

```text
start_ui.bat                    Windows launcher for the local HTML dashboard
requirements.txt                Python package list
GUIDE.md                        Step-by-step assessor guide (start here)
README.md                       This overview
KIT_VERSION.md                  Version and changelog
CLAUDE.md / AGENTS.md           Orchestrator instructions (identical copies)
credits/SCHEMA.md               Field guide for credit.json
credits/part1/<CODE>/           63 Part 1 specialist folders (credit.json, CLAUDE.md, AGENTS.md)
credits/part2/<CODE>/           35 Part 2 specialist folders (credit.json, CLAUDE.md, AGENTS.md)
tools/ui.py                     Local HTML dashboard (http://127.0.0.1:8765)
tools/breeam.py                 Register setup, checking, and snapshot tool
tools/issues_commercial_v6_part1.csv   63 Part 1 issue codes and titles
tools/issues_commercial_v6_part2.csv   35 Part 2 issue codes and titles in manual order
tools/make_agents_md.py         Keeps AGENTS.md identical to CLAUDE.md
tools/make_handoff.py           Builds specs/drafts/<CODE>/handoff.md from register.xlsx
tools/validate_credits.py       Checks all 98 credit.json files against schema, CSVs, and manual
tools/check_links.py            Prints within-part and cross-part links between credits
tools/banned_words.txt          Words that must never appear inside kit files
.claude/skills/breeam-credit-justification/
  build_credit_doc.py           Word/zip evidence pack builder
  SKILL.md / spec_example.json  Pack builder spec format reference
```

## Where to start

Open [GUIDE.md](GUIDE.md) and follow **Section 3 (Start a new building)**, or jump to **Section 12 (Quick Start)** if your folder is already set up.
