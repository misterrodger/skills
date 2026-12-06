import argparse
import csv
import html
import re
import subprocess
import sys
from itertools import groupby
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
PDF_PATH = SKILL_ROOT / "spec" / "ASD-STE100_ISSUE9.pdf"
OUTPUT_PATH = SKILL_ROOT / "data" / "dictionary.tsv"
FIRST_PAGE = 149
LAST_PAGE = 434
STATED_APPROVED = 875
STATED_UNAPPROVED = 1274
EXPECTED_APPROVED = 878
EXPECTED_UNAPPROVED = 1306
FOOTER_Y = 720
LINE_TOLERANCE = 6
ENTRY_GAP = 16
COLUMN_LEFT_TOLERANCE = 2
PARTS_OF_SPEECH = "n|v|adj|adv|prep|pron|conj|art"
HEADWORD_PATTERN = re.compile(rf"^(?P<word>[A-Za-z][A-Za-z0-9'’./ -]*?),?\s*\((?P<pos>{PARTS_OF_SPEECH})\),?(?P<rest>.*)$")
POS_ONLY_PATTERN = re.compile(rf"^\((?P<pos>{PARTS_OF_SPEECH})\),?(?P<rest>.*)$")
WORD_PATTERN = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="[\d.]+">(.*?)</word>')
PAGE_SPLIT = re.compile(r"<page ")
FIELDS = ["word", "pos", "approved", "forms", "meaning_or_alternatives", "ste_example", "non_ste_example", "page"]


def read_pages(pdf_path):
    output = subprocess.run(
        ["pdftotext", "-bbox", "-f", str(FIRST_PAGE), "-l", str(LAST_PAGE), str(pdf_path), "-"],
        capture_output=True, text=True, check=True,
    ).stdout
    return [
        [(float(x), float(y), html.unescape(text)) for x, y, text in WORD_PATTERN.findall(page)]
        for page in PAGE_SPLIT.split(output)[1:]
    ]


def header_columns(words):
    approved_rows = {round(y) for x, y, text in words if text == "Approved"}
    header_y = next((y for x, y, text in words if text == "Word" and round(y) in approved_rows), None)
    if header_y is None:
        return None
    header = [(x, text) for x, y, text in words if header_y - 2 <= y <= header_y + 20]
    lookup = {text: x for x, text in header}
    if not {"Approved", "EXAMPLE", "Non-STE"} <= lookup.keys():
        return None
    ste_x = max(x for x, text in header if text == "STE" and x < lookup["EXAMPLE"])
    return {
        "left": lookup["Word"],
        "bounds": [lookup["Approved"] - 4, ste_x - 4, lookup["Non-STE"] - 4],
        "top": header_y + 20,
    }


def column_of(bounds, x):
    return sum(x >= bound for bound in bounds)


def to_lines(words):
    ordered = sorted(words, key=lambda word: (word[1], word[0]))
    lines = []
    for word in ordered:
        if lines and abs(lines[-1][0][1] - word[1]) <= LINE_TOLERANCE:
            lines[-1].append(word)
        else:
            lines.append([word])
    return [sorted(line) for line in lines]


def line_text(line):
    return " ".join(text for _, _, text in line)


def page_cells(words, columns):
    body = [word for word in words if columns["top"] < word[1] < FOOTER_Y]
    return [
        (word[0], word[1], word[2], column_of(columns["bounds"], word[0]))
        for word in body
    ]


def gap_above(cells, y):
    above = [cell_y for _, cell_y, _, _ in cells if cell_y < y - LINE_TOLERANCE]
    return y - max(above) if above else ENTRY_GAP + 1


def join_wrapped(first, second):
    return f"{first[:-1]}{second}" if first.endswith("-") else f"{first} {second}"


def headword_starts(cells, left):
    first_column = [
        line for line in to_lines([(x, y, text) for x, y, text, column in cells if column == 0])
        if abs(line[0][0] - left) <= COLUMN_LEFT_TOLERANCE
    ]
    starts = []
    consumed = set()
    for index, line in enumerate(first_column):
        if index in consumed:
            continue
        text = line_text(line)
        y = line[0][1]
        next_line = first_column[index + 1] if index + 1 < len(first_column) else None
        following = line_text(next_line) if next_line and next_line[0][1] - y < ENTRY_GAP else ""
        match = HEADWORD_PATTERN.match(text)
        wrapped_head = HEADWORD_PATTERN.match(following)
        wrapped_pos = POS_ONLY_PATTERN.match(following)
        opens_entry = "(" not in text and (text.endswith("-") or gap_above(cells, y) > ENTRY_GAP)
        if match:
            starts.append((y, match["word"].strip(), match["pos"]))
        elif opens_entry and wrapped_head:
            consumed.add(index + 1)
            starts.append((y, join_wrapped(text.strip(" ,"), wrapped_head["word"].strip()), wrapped_head["pos"]))
        elif opens_entry and wrapped_pos:
            consumed.add(index + 1)
            starts.append((y, text.strip(" ,"), wrapped_pos["pos"]))
        elif opens_entry and not text.endswith(","):
            starts.append((y, text.strip(" ,"), ""))
    return starts


def cells_between(cells, top, bottom):
    return [cell for cell in cells if top - LINE_TOLERANCE <= cell[1] < bottom - LINE_TOLERANCE]


def column_text(cells, column):
    words = [(x, y, text) for x, y, text, cell_column in cells if cell_column == column]
    return " ".join(line_text(line) for line in to_lines(words))


def forms_text(cells, headword, pos):
    first = column_text(cells, 0)
    without_head = re.sub(rf"^.*?\({pos}\),?", "", first, count=1).strip(" ,")
    return without_head if pos and headword.isupper() else ""


def page_segments(page_words, page_number):
    columns = header_columns(page_words)
    if not columns:
        return [], []
    cells = page_cells(page_words, columns)
    starts = headword_starts(cells, columns["left"])
    first_top = starts[0][0] if starts else FOOTER_Y
    carry = cells_between(cells, columns["top"] + LINE_TOLERANCE, first_top)
    bottoms = [start[0] for start in starts[1:]] + [FOOTER_Y + LINE_TOLERANCE]
    entries = [
        {"word": word, "pos": pos, "page": page_number, "cells": cells_between(cells, top, bottom)}
        for (top, word, pos), bottom in zip(starts, bottoms)
    ]
    return carry, entries


def merge_pages(pages):
    entries = []
    for page_index, page_words in enumerate(pages):
        carry, page_entries = page_segments(page_words, FIRST_PAGE + page_index)
        if entries and carry:
            entries[-1] = {**entries[-1], "cells": entries[-1]["cells"] + [(x, y + 10000 * page_index, text, column) for x, y, text, column in carry]}
        entries.extend(
            {**entry, "cells": [(x, y + 10000 * page_index, text, column) for x, y, text, column in entry["cells"]]}
            for entry in page_entries
        )
    return entries


def to_row(entry):
    cells = entry["cells"]
    return {
        "word": entry["word"],
        "pos": entry["pos"],
        "approved": "Y" if entry["word"].isupper() else "N",
        "forms": forms_text(cells, entry["word"], entry["pos"]),
        "meaning_or_alternatives": column_text(cells, 1),
        "ste_example": column_text(cells, 2),
        "non_ste_example": column_text(cells, 3),
        "page": entry["page"],
    }


def write_rows(rows, output_path):
    with output_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def counts(rows):
    keyed = sorted(row["approved"] for row in rows)
    return {key: len(list(group)) for key, group in groupby(keyed)}


def main():
    parser = argparse.ArgumentParser(description="Build data/dictionary.tsv from the ASD-STE100 Issue 9 PDF.")
    parser.add_argument("--pdf", type=Path, default=PDF_PATH)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    parser.add_argument("--check", action="store_true", help="Exit 1 if the entry counts differ from the verified extraction counts.")
    arguments = parser.parse_args()
    rows = [to_row(entry) for entry in merge_pages(read_pages(arguments.pdf))]
    write_rows(rows, arguments.output)
    totals = counts(rows)
    print(f"approved={totals.get('Y', 0)} (expected {EXPECTED_APPROVED}, PDF states {STATED_APPROVED}) unapproved={totals.get('N', 0)} (expected {EXPECTED_UNAPPROVED}, PDF states {STATED_UNAPPROVED}) -> {arguments.output}")
    if arguments.check and (totals.get("Y") != EXPECTED_APPROVED or totals.get("N") != EXPECTED_UNAPPROVED):
        sys.exit(1)


if __name__ == "__main__":
    main()
