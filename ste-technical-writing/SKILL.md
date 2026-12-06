---
name: ste-technical-writing
description: Write or review technical documentation in ASD-STE100 Simplified Technical English (Issue 9), with a human-approved list of exceptions for software, product, and platform writing. Does a strict STE pass, stops to ask John only about the words that need his judgement, then finalises the document and records each decision. Includes the full rules, the extracted STE dictionary, a lookup tool, and a linter. Use when writing, reviewing, rewriting, or "STE-ing" docs, READMEs, runbooks, specs, ADRs, design docs, plans, release notes, PR descriptions, or error messages, or when the user mentions STE, ASD-STE100, Simplified Technical English, or controlled language.
---

# STE technical writing

This skill makes technical text clear for every reader, including non-native readers and translation tools. The base standard is ASD-STE100 Issue 9. John is the human in the loop: the skill does a strict pass first, and John decides where software writing needs more nuance.

## Modes

- **Write:** Write a new document from a brief. Write it in strict STE first, then do Stage 2.
- **Review:** Rewrite an existing document. Keep the meaning. Do not change a hedge into a fact. Do not add claims.
- **Check only:** If the user asks only for a check, run Stages 0 and 1 as a report. Do not change the document.

## Stages

Do the stages in sequence. Read the files for a stage when you start it. Do not read ahead.

| Stage | Read | Gate |
| --- | --- | --- |
| 0. Scope | [text-types.md](references/text-types.md), [exceptions.md](references/exceptions.md) | The mode is known. Each block of text has a type. Out-of-scope text is marked |
| 1. Strict pass | [rules-index.md](references/rules-index.md), [word-count.md](references/word-count.md), [house-style.md](references/house-style.md), and the rule section files for the rules that you are not sure about | The draft is strict STE. Each place that uses a known exception is tagged, and the exception is not applied yet. The lint report shows no errors that you did not tag |
| 2. Exception review: **STOP** | [review-format.md](references/review-format.md) | John answers. Do not write the document before he answers |
| 3. Finalise | — | John's decisions are applied. New allowed exceptions are recorded. The linter is run again |

## Stage 1: the strict pass

1. Run the linter on the source to get a baseline:
   `python3 -I scripts/ste-lint.py <file>` (add `--json` for a structured report, or `--type procedure` for a runbook).
2. Rewrite each in-scope block for its type. For each word that you are not sure about, look it up. Do not guess:
   `python3 -I scripts/ste-lookup.py <word> [<word> ...]`
   The tool shows the dictionary entry (approved or not, the approved meaning, alternatives, examples, and the PDF page) and the exception entry.
3. Apply the rules in this sequence: text type, sentence structure (4, 5, 6), verbs (3), words (1, 2, 9), punctuation (8), then GR and house rules.
4. Keep a list of each place where the strict text loses meaning. These places become the Stage 2 items.
5. Run the linter on the draft. Write the draft to a temporary file in the scratchpad for this run. Fix each error, or tag it for Stage 2.

### Linter notes

- The linter flags candidates. You decide. It does not know the part of speech, so `check-part-of-speech` items are warnings. For example, "file" is not approved as a verb, but it is a technical noun.
- Passive-voice warnings can be a past participle used as an adjective (3.3), which is correct STE.
- The linter does not check noun clusters (2.1), meaning (1.3, 9.2), one topic in a sentence (4.1), or safety structure (7). Check these yourself.
- Words that are not in the dictionary are not flagged. Decide if each word is a technical noun or verb (1.5, 1.12), or rewrite it. Do not ask John about a word that fits a category, for example "endpoint" or "schema" (category 19). Ask only when the word can be jargon (1.10) or the document uses two terms for the same item (1.11). Common words that are not STE words are "what", "our", "like", and "own". Rewrite these.

## Stage 2: stop and ask

Show only the items that need John's judgement, in the format of [review-format.md](references/review-format.md). Show each item in the sentence where it is now, then the proposed word. Do not show the other changes, the lint results, or a summary. Then end your turn.

## Stage 3: finalise

1. Apply John's answers to the draft, and write the document:
   - **Review mode:** If the document has version control that you can reach, update it in place. Examples are a file in a Git repository (`git -C <folder> rev-parse` succeeds), a Jira issue, and a Confluence page. Otherwise, ask John where to write it.
   - **Write mode:** Write the document to the location that John gives. If he gives no location, ask.
2. If John keeps a word that is not yet in [exceptions.md](references/exceptions.md), add it as allow or allow-in-context. Use the next id and today's date. Do not record a word that John rejects.
3. Run the linter again. Fix any new errors without a question.
4. Say in one line that the document is written. Name any new entry in `exceptions.md`. Do not give a change log.

## Sources and authority

- [references/rules/](references/rules/): the full text of Part 1, with examples, one file for each section. These files are copyright ASD. Private use only.
- [data/dictionary.tsv](data/dictionary.tsv): 878 approved entries and 1,306 unapproved entries, extracted from the PDF. Do not load the whole file. Use `ste-lookup.py` or `grep -i '^word\b'`.
- [spec/ASD-STE100_ISSUE9.pdf](spec/ASD-STE100_ISSUE9.pdf): the authority. If the extracted text and the PDF do not agree, the PDF is correct. Part 1 is on PDF pages 43 to 128. The dictionary is on pages 149 to 434.
- To rebuild the extracted files from a new issue, run `scripts/extract-dictionary.py --check` and `scripts/build-rules.py`. Then update the page numbers and the counts in the scripts.

## Relation to other skills

- For general prose that is not technical documentation, use `writing-clearly-and-concisely`.
- The house rules come from `~/Github/command_planning/STYLE.md`. If you change a house rule, change it in both places.
