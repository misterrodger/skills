# Word count for software text (rules 8.4 to 8.7)

The limits are 20 words in a procedural sentence and 25 words in a descriptive sentence or a note. Count the words as follows. `scripts/ste-lint.py` uses the same method.

## Elements that count as one word

| Element | Rule | Examples |
| --- | --- | --- |
| Inline code | 8.6 (quoted text) | `fetchQuoteLines()`, `--dry-run`, `NODE_ENV=production` |
| A file path or a URL | 8.6 (identifier) | `src/quote/lines.js`, https://example.com/docs |
| An identifier or a key | 8.6 (alphanumeric identifier) | CARBON-2487, PR #324, v4.2.1, S3, us-east-1 |
| An abbreviation | 8.6 | API, BFF, SQL, JSON, PR |
| A number with its unit | 8.6 | 30 s, 512 MB, 99.9 %, 3 retries |
| Quoted text | 8.6 | "Save and close", a UI label, an error message |
| A title or a heading | 8.6 | the "Document Generation" README |
| A proper noun | 8.6 | Command Cloud, Amazon Web Services, GitHub Actions |
| Text in parentheses | 8.5 | (for example, the quote service) |
| A hyphenated group | 8.7 | read-only, feature-flag-based, end-to-end |
| A link | 8.6 (title) | [the incident report](...) |

Text in parentheses is also a separate sentence for its own count (8.5).

## Lists (8.4)

- The text before the colon is one sentence.
- Each list item is a separate sentence with its own limit.
- In a numbered procedure, each step has the 20-word limit.

## What does not count

- Do not count step numbers or paragraph numbers.
- Do not count Markdown markup (`**`, `_`, `>`).
- Do not count text in fenced code blocks, tables, or headings. These are out of scope for the sentence limits.
