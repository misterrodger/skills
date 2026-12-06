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
