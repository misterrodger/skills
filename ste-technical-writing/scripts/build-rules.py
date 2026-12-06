import re
import subprocess
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
PDF_PATH = SKILL_ROOT / "spec" / "ASD-STE100_ISSUE9.pdf"
RULES_DIR = SKILL_ROOT / "references" / "rules"
FIRST_PAGE = 43
LAST_PAGE = 128
NOISE = re.compile(r"ASD.STE100 Simplified Technical English|^\s*Issue 9\s*$|^\s*20\d\d-\d\d-\d\d\s*$|Page \d-\d+-\d+|^\s*Blank Page\s*$")
SECTION_START = re.compile(r"^\s*Section (\d) [–-] (.+)$")
RULE_HEADING = re.compile(r"^\s*Rule (\d\.\d+)\s+(.*)$")
GR_HEADING = re.compile(r"^\s*(GR-\d) (.+)$")
GR_START = "General recommendations"
EXAMPLE_LABEL = re.compile(r"^\s*(Non-STE|STE|Do not write|WRITE|NOT|Incorrect|CORRECT|Active|Passive):")
FILE_NAMES = {
    "1": "01-words.md",
    "2": "02-multi-word-nouns.md",
    "3": "03-verbs.md",
    "4": "04-sentences.md",
    "5": "05-procedural-writing.md",
    "6": "06-descriptive-writing.md",
    "7": "07-safety-instructions.md",
    "8": "08-punctuation-and-word-count.md",
    "9": "09-writing-practices.md",
}
NOTICE = "> Source: ASD-STE100 Issue 9 (2025-01-15), Part 1. Copyright ASD. Private use only. Text extracted from the PDF by `scripts/build-rules.py`. Do not distribute."


def read_lines():
    text = subprocess.run(
        ["pdftotext", "-layout", "-f", str(FIRST_PAGE), "-l", str(LAST_PAGE), str(PDF_PATH), "-"],
        capture_output=True, text=True, check=True,
    ).stdout
    return [re.sub(r" {3,}", "  ", line.rstrip()) for line in text.splitlines() if line.strip() and not NOISE.search(line)]


def split_sections(lines):
    starts = [(index, match) for index, line in enumerate(lines) if (match := SECTION_START.match(line))]
    ends = [index for index, _ in starts[1:]] + [len(lines)]
    return [(match[1], match[2].strip(), lines[index + 1:end]) for (index, match), end in zip(starts, ends)]


def drop_summary(body):
    rule_numbers = [RULE_HEADING.match(line)[1] for line in body if RULE_HEADING.match(line)]
    first_rule = rule_numbers[0]
    occurrences = [index for index, line in enumerate(body) if (match := RULE_HEADING.match(line)) and match[1] == first_rule]
    start = occurrences[1] if len(occurrences) > 1 else 0
    subtitle = next((index for index in range(start - 1, -1, -1) if not body[index].startswith(" ")), start)
    return body[subtitle if start - subtitle <= 2 else start:]


def split_general_recommendations(body):
    index = max(position for position, line in enumerate(body) if line.strip() == GR_START)
    return body[:index], body[index + 1:]


def format_line(line):
    rule = RULE_HEADING.match(line)
    if rule:
        return f"\n## Rule {rule[1]}: {rule[2].strip()}"
    recommendation = GR_HEADING.match(line)
    if recommendation and not line.startswith("  "):
        return f"\n## {recommendation[1]}: {recommendation[2].strip()}"
    if EXAMPLE_LABEL.match(line):
        return f"    {line.strip()}"
    if line.startswith("  "):
        return f"    {line.strip()}"
    return line.strip()


def join_heading_continuations(lines):
    joined = []
    for line in lines:
        if joined and joined[-1].startswith("\n## ") and not joined[-1].rstrip().endswith((".", ":")) and line.startswith("    "):
            joined[-1] = f"{joined[-1]} {line.strip()}"
        else:
            joined.append(line)
    return joined


def to_markdown(title, lines):
    body = "\n".join(join_heading_continuations([format_line(line) for line in lines]))
    return f"# {title}\n\n{NOTICE}\n\nIndented lines are examples or list items from the specification.\n{body}\n"


def main():
    sections = split_sections(read_lines())
    RULES_DIR.mkdir(parents=True, exist_ok=True)
    for number, title, body in sections:
        rules_body = drop_summary(body)
        if number == "9":
            rules_body, recommendations = split_general_recommendations(rules_body)
            (RULES_DIR / "gr.md").write_text(to_markdown("General recommendations (GR-1 to GR-8)", recommendations))
        (RULES_DIR / FILE_NAMES[number]).write_text(to_markdown(f"Section {number}: {title}", rules_body))
    print(f"wrote {len(sections) + 1} files to {RULES_DIR}")


if __name__ == "__main__":
    main()
