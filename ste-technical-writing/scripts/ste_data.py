import csv
import re
from functools import lru_cache
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
DICTIONARY_PATH = SKILL_ROOT / "data" / "dictionary.tsv"
EXCEPTIONS_PATH = SKILL_ROOT / "references" / "exceptions.md"
FORM_TOKEN = re.compile(r"[A-Za-z][A-Za-z'-]*")
FORM_NOISE = {"no", "other", "verb", "forms", "also", "and", "or"}


@lru_cache(maxsize=1)
def dictionary():
    with DICTIONARY_PATH.open(newline="") as handle:
        return tuple(csv.DictReader(handle, delimiter="\t"))


def markdown_table(path, columns):
    lines = path.read_text().splitlines() if path.exists() else []
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in lines
        if line.strip().startswith("|") and not re.match(r"^\|\s*:?-", line.strip())
    ]
    return tuple(dict(zip(columns, row)) for row in rows[1:] if len(row) >= len(columns))


@lru_cache(maxsize=1)
def exceptions():
    return markdown_table(EXCEPTIONS_PATH, ["id", "word", "sense", "contexts", "strict_alternative", "example", "decision", "date"])


def split_terms(cell):
    return [term.strip().strip("*`\"").lower() for term in re.split(r"[,/]", cell) if term.strip()]


@lru_cache(maxsize=1)
def approved_forms():
    approved = [row for row in dictionary() if row["approved"] == "Y"]
    head_words = {row["word"].lower() for row in approved}
    forms = {token.lower() for row in approved for token in FORM_TOKEN.findall(row["forms"])} - FORM_NOISE
    return frozenset(head_words | forms)


@lru_cache(maxsize=1)
def unapproved_entries():
    return {row["word"].lower(): row for row in dictionary() if row["approved"] == "N"}


@lru_cache(maxsize=1)
def verb_stems():
    return frozenset(row["word"].lower() for row in dictionary() if row["pos"] == "v")


@lru_cache(maxsize=1)
def exception_index():
    return {term: row for row in exceptions() for term in split_terms(row["word"])}


def candidate_stems(word):
    lower = word.lower()
    suffixes = [("ies", "y"), ("es", ""), ("s", ""), ("ied", "y"), ("ed", ""), ("ed", "e"), ("ing", ""), ("ing", "e"), ("ly", "")]
    stems = [lower[: -len(suffix)] + replacement for suffix, replacement in suffixes if lower.endswith(suffix) and len(lower) - len(suffix) >= 2]
    doubled = [stem[:-1] for stem in stems if len(stem) > 2 and stem[-1] == stem[-2]]
    return [lower, *stems, *doubled]


def is_approved(word):
    return word.lower() in approved_forms()


def unapproved_entry(word):
    if is_approved(word):
        return None
    return next((unapproved_entries()[stem] for stem in candidate_stems(word) if stem in unapproved_entries()), None)


def exception_for(word):
    return next((exception_index()[stem] for stem in candidate_stems(word) if stem in exception_index()), None)
