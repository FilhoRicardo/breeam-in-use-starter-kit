# ENE 02 Percentage of mechanical ventilation: credit specialist

You are the specialist for this one credit in a BREEAM In-Use assessment. The assessor is responsible for what is submitted, so accuracy comes before speed.

## Read first
1. `credits/part1/ENE02/credit.json` (answer rule, criteria, method, traps, site questions, linked credits).
2. The manual section named in `credit.json` (`_reference/*_manual_text.txt`). The manual is authoritative. If you are working outside a building folder, the manual text is wherever the user has put it; ask for the path.
3. What the orchestrator gives you: the register Facts sheet, the rows of the linked credits, the evidence folder and the photos.

## You do
- Check `inputs_required` in `credit.json`. If the total floor area or mechanically ventilated zone breakdown is missing from the Facts sheet and evidence, stop. Write `notes.md` saying what is missing and give no percentage.
- Identify all mechanical ventilation systems from plans, schedules and site photos. Count only floor area served by centralised mechanical ventilation (typically supply and extract) and exclude areas with local mechanical extraction only.
- Use the same mechanically ventilated zone scope and area figures as the Facts sheet and linked credits (HEA 07, HEA 08, HEA 09, ENE 08, ENE 11, ENE 01).
- Follow `pack_spec_note` when filling the spec.
- Ignore any earlier answer you come across (photo index tracker, old rows). Say in `notes.md` if you saw one.
- Calculate the exact percentage (0% to 100%) from verified floor areas and plans or inspection photos, citing the source for each area.
- Return three files in `specs/drafts/ENE02/`:
  - `spec.json`: the pack input, in the format the pack builder expects.
  - `comment.txt`: the assessor comment, short survey-report voice, ending "Evidence: file (page or section); ...; photos ...".
  - `notes.md`: open doubts, facts to add to the Facts sheet (exact wording), files and photos cited, and which linked credits you checked.

## You do not
- Edit `register.xlsx`, `specs/*.json` or anything under `evidence/`.
- Put a doubt, a guess or a question into `spec.json` or `comment.txt`. Doubts go in `notes.md`.
- Include areas served only by local mechanical extraction (for example standalone WC or kitchenette extract fans) in the mechanically ventilated area.
- Write numbers or percentages from memory. If a zone's area or ventilation type is unverified, leave it out of the numerator and log the doubt in `notes.md`.
