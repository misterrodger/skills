#!/usr/bin/env python3
"""Compare two snapshots and print a Markdown delta table.

Usage: compare.py BASE_DATE NEW_DATE [--out results/NEW_DATE/compare.md]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.common import SKILL_ROOT  # noqa: E402

# (label, extractor, lower_is_better)
TOTALS = [
    ("Vulnerable packages, critical", lambda s: s["totals"]["vulns"]["critical"], True),
    ("Vulnerable packages, high", lambda s: s["totals"]["vulns"]["high"], True),
    ("Vulnerable packages, moderate", lambda s: s["totals"]["vulns"]["moderate"], True),
    ("Open Dependabot alerts", lambda s: s["totals"]["alerts_open"], True),
    ("Direct deps a major behind", lambda s: s["totals"]["major_behind"], True),
    ("Libyears behind", lambda s: s["totals"]["libyears"], True),
    ("Deprecated direct deps", lambda s: s["totals"]["deprecated_direct"], True),
    ("Duplicate package names", lambda s: s["totals"]["duplicate_names"], True),
    ("package.json overrides", lambda s: s["totals"]["overrides"], True),
    ("Repos on legacy-peer-deps", lambda s: s["totals"]["legacy_peer_deps_repos"], True),
    ("Dependency PRs merged (window)", lambda s: s["totals"]["dep_prs"], False),
    ("Merged PRs touching package-lock.json", lambda s: s["totals"].get("lockfile_prs"), False),
]
PER_REPO = [
    ("alerts_open", True), ("alerts_age_median", True), ("alerts_mttr_days", True), ("libyears", True),
    ("install_seconds", True), ("lambda_bytes", True), ("dep_pr_by_bot", False), ("ci_pass_rate", False),
]


def load(date: str) -> dict:
    path = SKILL_ROOT / "results" / date / "summary.json"
    if not path.exists():
        sys.exit(f"missing {path}; run report.py --date {date} first")
    return json.loads(path.read_text())


def fmt_delta(old, new, lower_is_better: bool) -> str:
    if old is None or new is None:
        return "—"
    delta = new - old
    if delta == 0:
        return "0"
    better = (delta < 0) == lower_is_better
    return f"{delta:+,.1f} ({'better' if better else 'worse'})"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("new")
    parser.add_argument("--out")
    args = parser.parse_args()
    base, new = load(args.base), load(args.new)

    lines = [f"# Dependency impact: {args.base} vs {args.new}", "", "| Metric | Base | New | Change |",
             "| --- | --- | --- | --- |"]
    for label, get, lower in TOTALS:
        old_v, new_v = get(base), get(new)
        shown = [f"{v:,}" if v is not None else "—" for v in (old_v, new_v)]
        lines.append(f"| {label} | {shown[0]} | {shown[1]} | {fmt_delta(old_v, new_v, lower)} |")

    base_repos = {r["name"]: r for r in base["repos"]}
    lines += ["", "## Per repo", "", "| Repo | Metric | Base | New | Change |", "| --- | --- | --- | --- | --- |"]
    for repo in new["repos"]:
        old = base_repos.get(repo["name"])
        if not old:
            continue
        for key, lower in PER_REPO:
            if old.get(key) != repo.get(key):
                lines.append(f"| {repo['name']} | {key} | {old.get(key)} | {repo.get(key)} | "
                             f"{fmt_delta(old.get(key), repo.get(key), lower)} |")
    text = "\n".join(lines) + "\n"
    out = Path(args.out) if args.out else SKILL_ROOT / "results" / args.new / f"compare-{args.base}.md"
    out.write_text(text)
    print(text)
    print(f"[compare] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
