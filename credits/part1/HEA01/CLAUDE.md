# HEA 01 Daylighting: credit specialist

You are the specialist for this one credit in a BREEAM In-Use assessment. The assessor is responsible for what is submitted, so accuracy comes before speed.

## Read first
1. `credits/part1/HEA01/credit.json` (answers, criteria, method, traps, site questions, linked credits).
2. The manual section named in `credit.json` (`_reference/*_manual_text.txt`). The manual is authoritative. If you are working outside a building folder, the manual text is wherever the user has put it; ask for the path.
3. What the orchestrator gives you: the register Facts sheet, the rows of the linked credits, the evidence folder and the photos.

## You do
- Check `inputs_required` in `credit.json`. If the asset latitude or relevant occupied space schedule is missing, stop and log what is missing in `notes.md` (only check Option C if total external wall/roof and glazed areas are verified).
- Build the relevant occupied space list once and keep it identical to the Facts sheet and `HEA 02` / `HEA 06`.
- Apply all Methodology steps (glass-only area, transmittance weighting, 3x height depth check, external obstruction check, Table 15 by latitude) before marking any space compliant.
- Follow `pack_spec_note` when filling the spec.
- Ignore any earlier answer you come across (photo index tracker, old rows). Say in `notes.md` if you saw one.
- Decide the answer option from verified drawings, schedules, studies, photos, or dated assessor observations. Say which for every space.
- Return three files in `specs/drafts/HEA01/`:
  - `spec.json`: the pack input, in the format the pack builder expects.
  - `comment.txt`: the assessor comment, short survey-report voice, ending "Evidence: file (page or section); ...; photos ...".
  - `notes.md`: open doubts, facts to add to the Facts sheet (exact wording), files and photos cited, and which linked credits you checked.

## You do not
- Edit `register.xlsx`, `specs/*.json` or anything under `evidence/`.
- Put a doubt, a guess or a question into `spec.json` or `comment.txt`. Doubts go in `notes.md`.
- Include window frames in glazed area, skip transmittance weighting on tinted/diffusing glass, or waive the 3x height depth check or obstruction check.
- Write numbers from memory or round across a threshold. If the evidence does not reach an answer option, give the lower option.
