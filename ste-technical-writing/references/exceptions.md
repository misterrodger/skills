# Exceptions to strict STE

This list is a record of decisions. Each entry is a word sense that John approved after a strict STE pass. `scripts/ste-lint.py` and `scripts/ste-lookup.py` read the table, so keep its columns.

## How to use this list

- **allow**: In the stated contexts, the word with the stated sense is a known exception. In Stage 2, show it so that John can keep it or use the strict word.
- **allow-in-context**: The word is a known exception only in the stated contexts. In other contexts, use the strict alternative.
- Do not record a rejected word. If John chooses the strict word, apply it in the document only.
- An exception applies to one sense of a word. If the text uses the word with a different sense, the exception does not apply. Ask in Stage 2.
- Add new entries at the end. Use the next id. Use the date of the decision (YYYY-MM-DD).

## Decisions

| id | word | sense | contexts | strict alternative | example | decision | date |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E01 | must | A hard requirement. This sense is also approved STE, but STE does not permit "must" before an imperative in a procedure (5.3) | all | Imperative in a procedure | The service must reject a quote without a customer. | allow | 2026-12-06 |
| E02 | should | A recommendation, a preference, or an open question. Do not change it to "must" | all | MUST (v), IF (conj) | We should do a spike before we start Track 2. | allow | 2026-12-06 |
| E03 | can | A possibility or an ability. This sense is approved STE | all | none | The fill can fail when a quote has more lines than slots. | allow | 2026-12-06 |
| E04 | would | A result that depends on a condition or a choice that is not made | all | CAN (v) | Option B would remove the converter. | allow | 2026-12-06 |
| E05 | could | A possibility that is less sure than "can", or an option | all | CAN (v) | We could reuse the existing queue. | allow | 2026-12-06 |
| E06 | may | A possibility that is not sure, or a hedge that the author made on purpose | all | CAN (v), POSSIBLY (adv) | The change may increase the cold-start time. | allow | 2026-12-06 |
| E07 | might | The same sense as "may" | all | CAN (v), POSSIBLY (adv) | The import might fail for old quotes. | allow | 2026-12-06 |
| E08 | build, scan, sign, upload, poll, pair, render, load, register | A software process (technical verb, category 2 in rule 1.12) | all | ASSEMBLE, EXAMINE, SHOW (v) and similar | The pipeline builds amd64 and arm64 images. | allow | 2026-12-14 |
| E09 | golden | A test case or example with approved expected results (term of art in software testing) | testing | REFERENCE (adj) | The Product team owns a spreadsheet of golden cases. | allow-in-context | 2026-12-15 |
| E10 | shadow mode | New code runs next to the current code, and only the current code gives the result (term of art) | migration, release | Run the two versions together and compare the outputs | Run the current code and the new code together in shadow mode. | allow-in-context | 2026-12-15 |
| E11 | ceremony | Structure or code that a tool or pattern needs, but that does not help the logic (software jargon) | design discussion | MORE CODE | The code gets more ceremony, but the logic is not easier. | allow-in-context | 2026-12-15 |
| E12 | prove | To show with a formal (mathematical) proof that a statement is true for all inputs | formal verification | SHOW (v) | An SMT solver can prove that there are no gaps. | allow-in-context | 2026-12-15 |
| E13 | messy | Code that is not clear or not easy to change | informal design notes | NOT CLEAR | XState only for the quote lifecycle, if that code is also messy. | allow-in-context | 2026-12-15 |
| E14 | hard to justify | The cost of a choice is possibly more than its advantage | recommendations | It is not easy to show that the change is necessary | For a TypeScript team, these languages are hard to justify. | allow-in-context | 2026-12-15 |
| E15 | fallback | The source or value that the code uses when no other source gives a result (software term) | software design, pricing | THE LAST SOURCE | There is no fallback to the catalogue price. | allow-in-context | 2026-12-15 |
| E16 | match | A software process: a row or record agrees with the conditions of a query or rule (technical verb, category 2 in rule 1.12) | software design, data | AGREE (v), ALIGN (v) | Rows match on location, customer, and the date range. | allow-in-context | 2026-12-15 |
| E17 | near-copies | Files or code that are almost the same as other files or code | software design | FILES THAT ARE ALMOST THE SAME | The folder contains approximately 25 near-copies of files from `pricing/common/`. | allow-in-context | 2026-12-15 |
| E18 | partial, partly | The name of a status or state, for example a check-in in the `PARTIAL` state, or a question with the status "Partly" | status labels, state names | NOT FULLY (adv), NOT COMPLETE | Show kiosk activity codes: identified, checked in, partial, ticketed. | allow-in-context | 2026-12-15 |
| E19 | failed | The name of a status or event, for example "print failed" or "failed check-in" | status labels, event names | UNSATISFACTORY (adj), IF ... NOT | M8 Failed check-in to PARTIAL | allow-in-context | 2026-12-15 |
| E20 | Won't (now) | The MoSCoW category for work that the team will not do in this release (term of art in prioritisation) | MoSCoW lists, prioritisation | WILL NOT DO AT THIS TIME | Items K15, K16 and K17 moved to the "Won't (now)" list (W12). | allow-in-context | 2026-12-16 |
| E21 | deferred | The name of a status: a question, action or item that the team will do in a subsequent phase | status labels | NOT IN THE FIRST RELEASE | Q55: Deferred (subsequent phase). | allow-in-context | 2026-12-16 |
| E22 | superseded | The name of an ADR status: a new ADR replaces this decision (term of art for ADRs) | ADR status | REPLACED (v) | Status: Superseded by ADR-0006. | allow-in-context | 2026-12-16 |
| E23 | working assumption | An answer that the team uses as true until a stated person or group confirms it (a hedge that the author made on purpose) | decision tracking, open questions | TO CONFIRM | Answered (working assumption, 16 Dec). | allow-in-context | 2026-12-16 |
| E24 | hardening | Extra protection that makes a system more difficult to attack (security term of art) | security design, ADRs | EXTRA PROTECTION | Hardening option, not in the first release: DBSC. | allow-in-context | 2026-12-17 |
| E25 | major | A software version level (semantic versioning), for example "a major version" or "a major PR" (technical adjective, category 19) | software versions, dependency updates | PRIMARY (adj) | Dependabot opened 7 major PRs. | allow-in-context | 2026-12-21 |
| E26 | probable, probably | The author thinks that a cause or result is more likely than not (a hedge that the author made on purpose) | analysis, results | POSSIBLY (adv), VERY POSSIBLE | The cause is probably the major PR in each repository. | allow-in-context | 2026-12-21 |
| E27 | libyears | The total time that the installed versions of the direct dependencies are behind their latest versions (metric name, defined at first use) | dependency health reports | TOTAL AGE OF DEPENDENCY VERSIONS | Libyears decreased from 582 to 332. | allow-in-context | 2026-12-21 |
| E28 | turn on, enable | To start a feature or setting in software, for example auto-merge or Dependabot alerts (software process, category 2 in rule 1.12) | software settings | SET ... TO ON | Turn on Dependabot alerts in the repository. | allow-in-context | 2026-12-21 |
| E29 | per | A unit of measure in a price or rate, for example "$7.80 per ton" (commodity pricing) | pricing, rates, prototype | FOR EACH | The quote adds $7.80 per ton. | allow-in-context | 2026-12-29 |
| E30 | effective date | A field label that matches the prototype field `effectiveDate` (the date from which a rate applies) | index rates, prototype, glossary | STARTS ON, START DATE | Year, month and effective date. | allow-in-context | 2026-12-29 |
| E31 | Won't | The MoSCoW label for a feature that is not in scope for the current phase (John's MoSCoW definition) | planning, MoSCoW | WILL NOT | Must, Should, Could and Won't, by repository. | allow-in-context | 2026-12-29 |
| E32 | round, rounds, rounding | A rounding rule or method in code and calculations (technical verb or noun) | pricing calculations, code | none | The shared round rounds half away from zero. | allow-in-context | 2026-12-29 |
| E33 | several | More than two, when the exact number is not important or not known | planning, analysis | SOME (adj) | Can several open values apply at the same time? | allow-in-context | 2026-12-29 |
| E34 | already | A state that started before this time, when the sentence loses meaning without the word | planning, analysis | Remove the word | A correction does not change a ticket that is already calculated. | allow-in-context | 2026-12-29 |
| E35 | still | A state that continues, possibly against what the reader expects | planning, analysis | CONTINUE (v), STAY (v) | Do customers still use the Apex tool? | allow-in-context | 2026-12-29 |
| E36 | never | Not in any case, as a finding about code or behavior | planning, analysis | DO NOT | This branch never reads the binder percent. | allow-in-context | 2026-12-29 |
| E37 | both | The two items together | planning, analysis | THE TWO (TN) | Keep both fields. | allow-in-context | 2026-12-29 |
| E38 | later | At a time after this phase or event that is not specified | planning, analysis | SUBSEQUENTLY (adv), AFTER (prep) | Fuel can use the same design later. | allow-in-context | 2026-12-29 |
| E39 | desired outcomes | The one-pager heading for the results that we want | one-pagers, planning | NECESSARY OUTCOMES | Desired outcomes. | allow-in-context | 2026-12-29 |
| E40 | main product, associated product | The two types of product on a project cart (Commercial domain language) | Commercial, project cart | PRIMARY PRODUCT, RELATED PRODUCT | Each section has main products and associated products. | allow-in-context | 2026-12-29 |
