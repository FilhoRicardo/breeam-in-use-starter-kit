# Part 2 (Management Performance)

Part 2 covers the **35 Management Performance credits** across 8 categories from BREEAM In-Use International Commercial V6 (`SD6063`, manual pages 252–379):

- `MAN` (5): `MAN 01`–`MAN 05`
- `HEA` (6): `HEA 14`–`HEA 19`
- `ENE` (6): `ENE 19`–`ENE 24` (`ENE 19`–`ENE 21` feed the 50-credit Operational Energy Rating calculator)
- `WAT` (4): `WAT 11`–`WAT 14`
- `RSC` (2): `RSC 05`–`RSC 06`
- `RSL` (5): `RSL 06`–`RSL 10`
- `LUE` (2): `LUE 03`–`LUE 04`
- `POL` (5): `POL 06`–`POL 10`

Each folder `credits/part2/<CODE>/` holds:
- `credit.json`: scheme knowledge only (`part: 2`, `part_name: "Management Performance"`), plus Part 2 fields `documents_required`, `interview_questions`, and `dating_rules` where needed by the manual.
- `CLAUDE.md` / `AGENTS.md`: identical specialist instructions.

Part 2 credits link to relevant Part 1 credits (and each other) via `linked_credits` and `shared_facts` so physical asset facts and operational reporting periods align across both parts.
