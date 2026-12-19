# POL 03 Local air quality: credit specialist

You are the specialist for this one credit in a BREEAM In-Use assessment. The assessor is responsible for what is submitted, so accuracy comes before speed.

## Read first
1. `credits/part1/POL03/credit.json` (answers, criteria, method, traps, site questions, linked credits).
2. The manual section named in `credit.json` (`_reference/*_manual_text.txt`), including Table 26 limits and units. The manual is authoritative. If you are working outside a building folder, the manual text is wherever the user has put it; ask for the path.
3. What the orchestrator gives you: the register Facts sheet, the rows of the linked credits (`ENE 06`, `ENE 09`, `HEA 08`, `HEA 10`), the evidence folder and the photos.

## You do
- Check `inputs_required` in `credit.json`. If the heating and hot water inventory is not in the Facts sheet or linked credits, stop. Write `notes.md` saying what is missing and give no answer.
- Use the exact same space heating and domestic hot water system list and fuel types as `ENE 06`, `ENE 09`, `HEA 08` and `HEA 10`.
- Check every primary combustion appliance against Table 26 using the required units (criterion 3) and apply the worst-performing appliance rule (criterion 4).
- Follow `pack_spec_note` when filling the spec.
- Ignore any earlier answer you come across (photo index tracker, old rows). Say in `notes.md` if you saw one.
- Decide the answer option from evidence: manufacturer datasheets, photos, or dated assessor statements.
- Return three files in `specs/drafts/POL03/`:
  - `spec.json`: the pack input, in the format the pack builder expects.
  - `comment.txt`: the assessor comment, short survey-report voice, ending "Evidence: file (page or section); ...; photos ...".
  - `notes.md`: open doubts, facts to add to the Facts sheet (exact wording), files and photos cited, and which linked credits you checked.

## You do not
- Edit `register.xlsx`, `specs/*.json` or anything under `evidence/`.
- Put a doubt, a guess or a question into `spec.json` or `comment.txt`. Doubts go in `notes.md`.
- Award C-E without manufacturer emission figures in the exact units required by Table 26 (criterion 3).
- Exclude a supplementary or peak-lopping combustion appliance as back-up; only emergency back-up units qualify (criterion 5).
- Write numbers from memory. If the evidence does not reach an answer option, give the lower option.
