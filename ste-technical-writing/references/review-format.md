# Format: the Stage 2 review

Show only the items that need John's judgement. Do not show the strict-pass changes, the lint results, a summary, or a change log.

## What to show

An item needs John's judgement when one of these is true:

- **Known exception:** the strict pass changed a word that is in [exceptions.md](exceptions.md) as allow or allow-in-context.
- **Lost meaning:** the strict word loses meaning, for example a hedge, a degree of certainty, a term of art, or a tone that the reader expects.
- **Jargon or two terms:** a word can be jargon (1.10), or the document uses two terms for the same item (1.11).
- **Unclear source:** the source text is not clear, and a strict rewrite needs a guess.

Do not show the other changes. Apply them without a question.

## Format

Give each item a number. Show the sentence as it is now in the document, with the word in bold. On the next line, give the proposed word or words. If the word occurs in more than one sentence with the same meaning, show one sentence and give the number of places.

```
1. We **should** do a spike before we start Track 2. (x4)
   → must

2. The change **may** increase the cold-start time.
   → possibly increases

3. Clone the **repo** before you start the setup. (x6)
   → repository

4. The fill drops the extra lines **unless the template allows it**.
   → unclear: does the template stop the drop, or does the drop not occur? Please give the meaning.
```

John answers with the item number and a decision, for example `1 keep, 2 possibly, 3 repository, 4 the template stops the drop`. If there are 4 items or fewer, you can use AskUserQuestion.

If there are no items, do not stop. Go to Stage 3.

## After Stage 3

Do not show a change log. Say in one line that the document is written. Name any new entry in `exceptions.md`.
