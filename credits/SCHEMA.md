# credit.json fields (schema 0.2)

| Field | Holds |
|---|---|
| `schema_version` | Schema identifier (`"0.2"`). |
| `scheme` | `name`, `version`, `manual`, `part` (`1` or `2`), `part_name` (`"Asset Performance"` or `"Management Performance"`). Change together when the scheme version changes. |
| `code`, `title`, `category`, `max_credits` | Credit code, exact title, category code, and maximum achievable standard credits. |
| `minimum_standard`, `exemplary_credit` | Booleans indicating whether the credit has a minimum standard or exemplary level. |
| `stub`, `stub_reason` | Optional (`stub: true` and `stub_reason` string) for issue-list entries that have no standalone manual section (e.g. `ENE 09a`, `ENE 09b`); redirects to parent specialist(s) via `linked_credits` and skips `manual`/`answers`/`criteria`. |
| `exemplary_credits` | Optional integer count of additional exemplary credits available (per manual Table 10), present when `exemplary_credit` is `true`. |
| `answer_mode` | Optional mode: `"single"` (default when omitted), `"multi"` (select-all / combined options), `"points"` (sub-question scoring grid in `ENE 10`–`13`), or `"calculator"` (Asset Energy Calculator inputs in `ENE 01`–`09`, where `max_credits` is `0`). |
| `energy_calculator_pool` | Optional integer (`40`), present on `ENE 01`–`09` to record that inputs feed the 40-credit Asset Energy Rating calculator pool rather than awarding standalone credits. |
| `manual` | `section`, `manual_pages` (printed manual page numbers `Page M of 379`), `find_in_text_file`, and `note`. Never copy manual paragraphs into packs. |
| `aim` | Short paraphrase of the credit aim. |
| `question`, `answers`, `answer_rule` | The manual question, all answer options (`letter`, `label`, `credits`, plus optional `exemplary: true`, `sub_question`, `options_note`, `note`, `points_awarded`, `points_available`, `filtered`), and how options are selected. |
| `criteria` | Short paraphrases of the manual criteria (`n`, `applies`, `summary`). |
| `asset_type_note` | Optional filtering, "no facilities", or building-type rules from the manual's Specific notes / Criteria. |
| `evidence_required` | List of evidence items required by the manual. |
| `documents_required` | Optional (Part 2): list of `{document, must_show}` objects stating which policy, procedure, record, or certificate to request from the client and what each must show. |
| `interview_questions` | Optional (Part 2): list of questions for building-management or FM interviews to check actual practice beyond written policies. |
| `dating_rules` | Optional (Part 2): `{how_dated, period_covered, out_of_date}` object stating how a document must be dated, what reporting period or validity window it covers, and when it is out of date. |
| `inputs_required` | What the orchestrator must collect from the assessor before the specialist starts (`item`, `if_missing`). |
| `method` | Ordered steps the specialist follows. |
| `inventory_rules` | Optional list of edge-case counting rules (`rule`, `source`). Used where a credit counts items or rooms. |
| `pack_spec_note` | Guidance for filling `spec.json` (`files_why`, `calc_rows`, plus uniform `part2_pack_spec_note` on Part 2 credits mapping document dates, periods covered, interviews, and exemplary credits into `build_credit_doc.py` fields). |
| `traps` | Easy mistakes (`text`, `source`: a manual criterion/page or `"kit note (not BRE)"`). |
| `site_questions` | What the assessor needs to verify and photograph on site. |
| `shared_facts` | Facts used by more than one credit (`fact`, `owner`, `used_by`, `rule`). |
| `linked_credits` | Neighbours to check for consistency (`code`, `title`, `kind`: `shared_fact` \| `distinguish` \| `feeds`, `why`, plus optional `one_way: true` and `one_way_reason` when only one side links). |
| `outputs` | Default draft output paths (`spec`, `comment`, `notes`, `note`). |

No building facts in these files: no names, no counts, no measurements. They are scheme knowledge.
