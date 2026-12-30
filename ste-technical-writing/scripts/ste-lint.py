import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ste_data import approved_forms, dictionary, exception_for, unapproved_entry, verb_stems

PROCEDURE_LIMIT = 20
DESCRIPTIVE_LIMIT = 25
PARAGRAPH_LIMIT = 6
ONE_WORD = "X"
UNITS = r"(?:ms|s|sec|min|h|mm|cm|m|km|kg|g|%|KB|MB|GB|TB|px|rem|em|°C|°F|psi|Nm|req/s|rps|rpm)"
FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^\s*#{1,6}\s")
TABLE_ROW = re.compile(r"^\s*\|")
TABLE_SEPARATOR = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$")
NUMBERED_ITEM = re.compile(r"^\s*(\d+|[a-zA-Z])[.)]\s+")
BULLET_ITEM = re.compile(r"^\s*[-*+]\s+")
BLOCKQUOTE = re.compile(r"^\s*>\s?")
HTML_COMMENT = re.compile(r"<!--.*?-->")
ONE_WORD_PATTERNS = [
    re.compile(r"`[^`]*`"),
    re.compile(r"\[([^\]]*)\]\([^)]*\)"),
    re.compile(r"https?://\S+"),
    re.compile(r"\"[^\"]*\"|“[^”]*”"),
    re.compile(r"\([^()]*\)"),
    re.compile(r"\b[\w.-]+/[\w./-]+\b"),
    re.compile(rf"\b\d[\d.,]*\s?{UNITS}(?![\w])"),
]
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(`*])|(?<=:)\s*$")
WORD = re.compile(r"[A-Za-z0-9][\w'’.-]*")
CONTRACTION = re.compile(r"\b\w+n['’]t\b|\b(it|that|there|what|let|here|who)['’]s\b|\b\w+['’](re|ll|ve|d)\b", re.IGNORECASE)
PERFECT = re.compile(r"\b(has|have|had)\s+(not\s+)?(been|\w+ed|done|gone|made|given|taken|seen|written|shown|built|sent|set|put|kept|found|run|begun|chosen)\b", re.IGNORECASE)
PROGRESSIVE = re.compile(r"\b(am|is|are|was|were|be|been)\s+(not\s+)?(\w+ing)\b", re.IGNORECASE)
PASSIVE = re.compile(r"\b(is|are|was|were|be|been|being)\s+(not\s+)?(\w+ly\s+)?(\w+ed|known|given|done|made|shown|written|taken|seen|built|sent|held|kept|found|chosen|run)\b(\s+by\b)?", re.IGNORECASE)
LATIN = re.compile(r"\b(e\.g\.?|i\.e\.?|etc\.?|viz\.?|cf\.?|et al\.?|vs\.?)(?=\W|$)", re.IGNORECASE)
SEMICOLON = re.compile(r";")
APPROVED_ING = {"during", "missing", "remaining", "something", "lighting", "opening", "routing", "servicing", "mating", "thing", "nothing", "anything", "everything", "string", "bring", "ring", "spring", "king", "ceiling", "morning", "evening", "wing"}
PHRASAL_VERBS = re.compile(
    r"\b(set|setting|sets)\s+up\b|\b(carr(y|ies|ied)|figure[sd]?|find|found|point(s|ed)?)\s+out\b|\b(roll(s|ed)?|spin(s|ned)?|kick(s|ed)?|log(s|ged)?|sign(s|ed)?|back(s|ed)?|follow(s|ed)?|look(s|ed)?|check(s|ed)?|pick(s|ed)?|fill(s|ed)?|break(s)?|bring(s)?|come(s)?|give(s)?|go(es)?|turn(s|ed)?|shut(s)?|put(s)?|take(s)?)\s+(up|out|off|in|on|back|down|over|into|through|forward)\b",
    re.IGNORECASE,
)
MULTIWORD_UNAPPROVED = tuple(row for row in dictionary() if row["approved"] == "N" and " " in row["word"] and "..." not in row["word"])


def finding(rule, kind, line, text, detail, severity="error"):
    return {"rule": rule, "kind": kind, "line": line, "severity": severity, "text": text, "detail": detail}


def collapse_one_word_elements(text):
    collapsed = HTML_COMMENT.sub("", text)
    for pattern in ONE_WORD_PATTERNS:
        collapsed = pattern.sub(ONE_WORD, collapsed)
    return collapsed


def strip_markup(text):
    return re.sub(r"[*_]{1,3}([^*_]+)[*_]{1,3}", r"\1", text)


def prose_for_vocabulary(text):
    without = HTML_COMMENT.sub("", text)
    for pattern in ONE_WORD_PATTERNS[:4]:
        without = pattern.sub(" ", without)
    return strip_markup(without)


def table_cells(row):
    cells, current, in_code = [], "", False
    for char in row.strip().strip("|"):
        if char == "`":
            in_code = not in_code
        if char == "|" and not in_code and not current.endswith("\\"):
            cells.append(current.strip())
            current = ""
            continue
        current += char
    return cells + [current.strip()]


def cell_blocks(lines, index, number):
    following = lines[index + 1] if index + 1 < len(lines) else ""
    if TABLE_SEPARATOR.match(lines[index]) or TABLE_SEPARATOR.match(following):
        return []
    return [
        {"kind": "cell", "line": number, "text": cell}
        for cell in table_cells(lines[index])
        if ONE_WORD_PATTERNS[0].sub("", cell).strip(" -—")
    ]


def blocks(lines, tables=True):
    in_fence = False
    paragraph = []
    for index, raw in enumerate(lines):
        number = index + 1
        if FENCE.match(raw):
            in_fence = not in_fence
            yield from flush(paragraph)
            paragraph = []
            continue
        if not in_fence and tables and TABLE_ROW.match(raw):
            yield from flush(paragraph)
            paragraph = []
            yield from cell_blocks(lines, index, number)
            continue
        if in_fence or HEADING.match(raw) or TABLE_ROW.match(raw) or not raw.strip():
            yield from flush(paragraph)
            paragraph = []
            continue
        line = BLOCKQUOTE.sub("", raw)
        item = NUMBERED_ITEM.match(line) or BULLET_ITEM.match(line)
        if item:
            yield from flush(paragraph)
            paragraph = []
            yield {"kind": "numbered" if NUMBERED_ITEM.match(line) else "bullet", "line": number, "text": line[item.end():].strip()}
            continue
        if paragraph and paragraph[-1]["kind"] in ("numbered", "bullet") and raw.startswith((" ", "\t")):
            paragraph[-1]["text"] += " " + line.strip()
            continue
        paragraph.append({"kind": "prose", "line": number, "text": line.strip()})
    yield from flush(paragraph)


def flush(paragraph):
    if paragraph:
        yield {"kind": "prose", "line": paragraph[0]["line"], "text": " ".join(part["text"] for part in paragraph)}


def sentences(text):
    return [sentence.strip() for sentence in SENTENCE_END.split(collapse_one_word_elements(strip_markup(text))) if sentence and sentence.strip()]


def word_count(sentence):
    return len(WORD.findall(sentence))


def limit_for(block, text_type):
    if text_type == "procedure":
        return PROCEDURE_LIMIT
    if text_type == "descriptive":
        return DESCRIPTIVE_LIMIT
    return PROCEDURE_LIMIT if block["kind"] == "numbered" else DESCRIPTIVE_LIMIT


def length_findings(block, text_type):
    limit = limit_for(block, text_type)
    rule = "5.1" if limit == PROCEDURE_LIMIT else "6.3"
    return [
        finding(rule, "sentence-length", block["line"], sentence[:120], f"{word_count(sentence)} words (limit {limit}, counted per rules 8.4-8.7)")
        for sentence in sentences(block["text"])
        if word_count(sentence) > limit
    ]


def paragraph_findings(block):
    count = len(sentences(block["text"]))
    return [finding("6.6", "paragraph-length", block["line"], block["text"][:80], f"{count} sentences (limit {PARAGRAPH_LIMIT})")] if block["kind"] == "prose" and count > PARAGRAPH_LIMIT else []


def pattern_findings(block):
    text = prose_for_vocabulary(block["text"])
    checks = [
        (SEMICOLON, "8.1", "semicolon", "Write two sentences", "error"),
        (CONTRACTION, "4.2", "contraction", "Write the words in full", "error"),
        (PERFECT, "3.2", "perfect-tense", "Use the simple past or simple present", "error"),
        (PROGRESSIVE, "3.2", "progressive-tense", "Use the simple present or simple future", "error"),
        (LATIN, "GR-6", "latin-abbreviation", "Use English words, for example 'for example'", "error"),
        (PHRASAL_VERBS, "9.3", "phrasal-verb", "Use a one-word approved verb", "warning"),
    ]
    found = [
        finding(rule, kind, block["line"], match.group(0), advice, severity)
        for pattern, rule, kind, advice, severity in checks
        for match in pattern.finditer(text)
    ]
    passive = [
        finding("3.6", "passive-voice", block["line"], match.group(0), "Agent given with 'by': make the agent the subject" if match.group(5) else "Check: passive voice, or a past participle used as an adjective (3.3)?", "error" if match.group(5) else "warning")
        for match in PASSIVE.finditer(text)
        if not PROGRESSIVE.fullmatch(match.group(0))
    ]
    multiword = [
        finding("1.1", "unapproved-phrase", block["line"], row["word"], f"Not approved. Alternatives: {row['meaning_or_alternatives']}")
        for row in MULTIWORD_UNAPPROVED
        if re.search(rf"\b{re.escape(row['word'])}\b", text, re.IGNORECASE)
    ]
    return found + passive + multiword


def is_ing_violation(word):
    lower = word.lower()
    if not lower.endswith("ing") or lower in APPROVED_ING or word.lower() in approved_forms():
        return False
    stem = lower[:-3]
    return any(candidate in verb_stems() for candidate in (stem, stem + "e", stem[:-1] if len(stem) > 2 and stem[-1] == stem[-2] else stem))


def vocabulary_findings(block):
    words = WORD.findall(prose_for_vocabulary(block["text"]))
    seen = set()
    results = []
    for word in words:
        word = word.strip("'’.-")
        lower = word.lower()
        if lower in seen or not lower.isalpha() or (word.isupper() and len(word) > 1):
            continue
        seen.add(lower)
        exception = exception_for(lower)
        if exception:
            results.append(finding("exception", "known-exception", block["line"], word, f"{exception['id']} ({exception['decision']}): {exception['sense']}. Strict: {exception['strict_alternative']}", "info"))
            continue
        entry = unapproved_entry(lower)
        if entry and entry["pos"] in ("n", "v"):
            results.append(finding("1.2", "check-part-of-speech", block["line"], word, f"Not approved as ({entry['pos']}). If it is a different part of speech here, it can be a technical noun or verb (1.5, 1.12). Alternatives: {entry['meaning_or_alternatives']}", "warning"))
        elif entry:
            results.append(finding("1.1", "unapproved-word", block["line"], word, f"Not approved ({entry['pos']}). Alternatives: {entry['meaning_or_alternatives']}"))
        elif is_ing_violation(word):
            results.append(finding("3.5", "ing-form", block["line"], word, "Use '-ing' only in a technical noun. Use a simple tense or a noun", "warning"))
    return results


def lint_text(text, text_type="auto", tables=True):
    results = []
    for block in blocks(text.splitlines(), tables):
        results += length_findings(block, text_type)
        results += paragraph_findings(block)
        results += pattern_findings(block)
        results += vocabulary_findings(block)
    return sorted(results, key=lambda item: (item["line"], item["rule"]))


def summary(results, text, tables=True):
    words = sum(word_count(sentence) for block in blocks(text.splitlines(), tables) for sentence in sentences(block["text"]))
    errors = [item for item in results if item["severity"] == "error"]
    warnings = [item for item in results if item["severity"] == "warning"]
    return {"words": words, "errors": len(errors), "warnings": len(warnings), "per_100_words": round(100 * len(errors) / words, 2) if words else 0.0, "known_exceptions": len(results) - len(errors) - len(warnings)}


def render(path, results, totals):
    lines = [f"{path}:{item['line']}: [{item['severity']}] {item['rule']} {item['kind']}: {item['text']!r} -> {item['detail']}" for item in results]
    lines.append(f"{path}: {totals['errors']} errors, {totals['warnings']} warnings, {totals['known_exceptions']} known exceptions, {totals['words']} words, {totals['per_100_words']} errors per 100 words")
    return "\n".join(lines)


def selftest():
    cases = {
        "You can't do this; it fails.": {"contraction", "semicolon"},
        "The service has deployed the update.": {"perfect-tense"},
        "The cache is rebuilding now.": {"progressive-tense"},
        "The data is validated by the service.": {"passive-voice"},
        "Perform the test, e.g. the smoke test.": {"check-part-of-speech", "latin-abbreviation"},
        "The main cause is a timeout.": {"unapproved-word"},
        "Set up the queue before the release.": {"phrasal-verb"},
        "The `fetchQuoteLines()` function in `src/quote/lines.js` gives all the lines (and the totals) for one quote.": set(),
        "1. Remove the configuration file from the server and then start the service again so that the new values are in the cache.": {"sentence-length"},
        "| Name | Note |\n| --- | --- |\n| `a | b` | The main cause; a timeout |": {"semicolon", "unapproved-word"},
    }
    failures = []
    for text, expected in cases.items():
        kinds = {item["kind"] for item in lint_text(text) if item["severity"] == "error"} | {item["kind"] for item in lint_text(text) if item["kind"] in expected}
        if not expected <= kinds or (not expected and kinds):
            failures.append((text, sorted(expected), sorted(kinds)))
    print("selftest ok" if not failures else "selftest FAILED:\n" + "\n".join(map(str, failures)))
    return 1 if failures else 0


def main():
    parser = argparse.ArgumentParser(description="Check Markdown or text against the mechanical ASD-STE100 rules. It flags candidates. A person or the model decides.")
    parser.add_argument("paths", nargs="*", help="Files to check. Use - or no path for stdin.")
    parser.add_argument("--type", choices=["auto", "procedure", "descriptive"], default="auto")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--max", type=float, help="Exit 1 if errors per 100 words is more than this value.")
    parser.add_argument("--skip-tables", action="store_true", help="Do not check the text in table cells.")
    parser.add_argument("--selftest", action="store_true")
    arguments = parser.parse_args()
    if arguments.selftest:
        sys.exit(selftest())
    tables = not arguments.skip_tables
    sources = [(path, Path(path).read_text()) for path in arguments.paths if path != "-"] or [("stdin", sys.stdin.read())]
    reports = [(path, lint_text(text, arguments.type, tables), text) for path, text in sources]
    totals = [(path, results, summary(results, text, tables)) for path, results, text in reports]
    if arguments.json:
        print(json.dumps([{"path": path, "summary": total, "findings": results} for path, results, total in totals], indent=2))
    else:
        print("\n\n".join(render(path, results, total) for path, results, total in totals))
    if arguments.max is not None and any(total["per_100_words"] > arguments.max for _, _, total in totals):
        sys.exit(1)


if __name__ == "__main__":
    main()
