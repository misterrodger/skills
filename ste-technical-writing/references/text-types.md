# Text types

Give a type to each block of text before you apply the limits. The type selects the rules. One document usually has more than one type.

| Type | How to identify it | Rules | Limit |
| --- | --- | --- | --- |
| Procedure | Steps that the reader must do: a runbook, setup steps, a release checklist, migration steps | Section 5. The imperative, one instruction in a step, the condition first | 20 words |
| Description | Information: an overview, an architecture, a design, a decision record, a status, an analysis | Section 6. No imperative, one topic in a paragraph, a topic sentence first | 25 words, 6 sentences in a paragraph |
| Note | Extra information in a procedure. The reader can do the procedure without it | Rule 5.5. Descriptive rules, no instructions, limits, or results | 25 words |
| Safety | A risk of data loss, an outage, a security exposure, or damage to production | Section 7. WARNING or CAUTION, a command or condition first, then the risk | 20 words |
| Out of scope | Code, commands, logs, quoted error messages, UI labels, API field names, titles, and text from other people | Do not change it. It counts as one word in a sentence | None |

## Software-specific guidance

- **Decision records, plans, and recommendations** are descriptions. The modal verbs in [exceptions.md](exceptions.md) are most useful here.
- **A README** usually has a description at the top and procedures under "Setup" or "Usage". Classify each section.
- **A PR description or a commit message** is a description. Keep it short. The strict pass applies, but the Stage 2 list is usually short.
- **Error messages and UI text** are descriptions. If the text tells the user what to do, the instruction part is a procedure.
- **Comments in code** are out of scope unless the user asks for them.
- **Text from other people** (quotes, customer requests, Jira text, Slack messages) is out of scope. Do not rewrite a quote.
- **CAUTION in software:** use CAUTION for a risk of data loss, an outage, or a cost. Use WARNING only for a risk to people. This adapts rule 7.1 to software.

## Do not mix types

- Do not put a description and a procedure in the same vertical list (4.3).
- If a description contains an instruction, move the instruction into a procedure step.
- If a note contains an instruction, a limit, or a result, move it into a step (5.5).
