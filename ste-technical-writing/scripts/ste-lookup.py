import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ste_data import FORM_TOKEN, candidate_stems, dictionary, exception_index

ENTRY_FIELDS = ["word", "pos", "approved", "forms", "meaning_or_alternatives", "ste_example", "non_ste_example", "page"]


def dictionary_matches(term):
    lower = term.lower()
    stems = set(candidate_stems(lower))
    return [
        row for row in dictionary()
        if row["word"].lower() == lower
        or row["word"].lower() in stems
        or lower in {form.lower() for form in FORM_TOKEN.findall(row["forms"])}
    ]


def exception_matches(term):
    stems = candidate_stems(term)
    return list({id(row): row for stem in stems if (row := exception_index().get(stem))}.values())


def lookup(term):
    return {
        "term": term,
        "dictionary": [{field: row[field] for field in ENTRY_FIELDS} for row in dictionary_matches(term)],
        "exceptions": exception_matches(term),
    }


def status(result):
    if result["exceptions"]:
        return "EXCEPTION (" + ", ".join(f"{row['id']} {row['decision']}" for row in result["exceptions"]) + ")"
    approved = [row for row in result["dictionary"] if row["approved"] == "Y"]
    if approved:
        return "APPROVED as " + ", ".join(f"{row['word']} ({row['pos']})" for row in approved)
    if result["dictionary"]:
        return "NOT APPROVED"
    return "NOT IN DICTIONARY (technical noun or verb candidate, or rewrite)"


def render(result):
    lines = [f"== {result['term']}: {status(result)}"]
    lines += [
        f"  [{row['approved']}] {row['word']} ({row['pos']}) p{row['page']}"
        + (f" forms: {row['forms']}" if row["forms"] else "")
        + f"\n      meaning/alternatives: {row['meaning_or_alternatives']}"
        + (f"\n      STE: {row['ste_example']}" if row["ste_example"] else "")
        + (f"\n      non-STE: {row['non_ste_example']}" if row["non_ste_example"] else "")
        for row in result["dictionary"]
    ]
    lines += [f"  exception {row['id']}: {row['word']} | {row['sense']} | contexts: {row['contexts']} | {row['decision']}" for row in result["exceptions"]]
    return "\n".join(lines)


def selftest():
    checks = {
        "should": lambda result: any(row["approved"] == "N" for row in result["dictionary"]),
        "must": lambda result: any(row["approved"] == "Y" for row in result["dictionary"]),
        "could": lambda result: any(row["word"] == "CAN" for row in result["dictionary"]),
        "removed": lambda result: any(row["word"] == "REMOVE" for row in result["dictionary"]),
        "perform": lambda result: "DO (v)" in result["dictionary"][0]["meaning_or_alternatives"],
    }
    failures = [term for term, check in checks.items() if not check(lookup(term))]
    print("selftest ok" if not failures else f"selftest FAILED: {failures}")
    return 1 if failures else 0


def main():
    parser = argparse.ArgumentParser(description="Look up words in the STE dictionary and the exceptions list.")
    parser.add_argument("terms", nargs="*")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    arguments = parser.parse_args()
    if arguments.selftest:
        sys.exit(selftest())
    results = [lookup(term) for term in arguments.terms]
    print(json.dumps(results, indent=2) if arguments.json else "\n".join(render(result) for result in results))


if __name__ == "__main__":
    main()
