"""Merged PR history: how much manual dependency-maintenance work happened in the window."""

from __future__ import annotations

import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from lib.common import Ctx, Repo, Unavailable, gh_json, median, parse_iso, run

DEP_TITLE = re.compile(
    r"(?i)(\bdeps?\b|\bdependenc|\bbump\b|\bnpm audit\b|\baudit fix\b|\bvulnerab|\bcve-\d+|\bghsa-|"
    r"\bdependabot\b|\brenovate\b|security (fix|update|patch)|npm (update|11)|"
    r"\bupgrade (dep|package|npm|node|sdk|lib)|sdk (version|update)|"
    r"update (packages|libraries|libs|dependencies|npm|node))")
DEP_BRANCH = re.compile(r"(?i)(^dependabot/|deps-|bump-|npm11|cve-)")
SELF_VERSION = re.compile(r"(?i)(updating version|version bump|bump(ing)? (the )?version|\[skip-cd)")
FIELDS = "number,title,headRefName,author,createdAt,mergedAt"
SIZE_FIELDS = "additions,deletions,changedFiles"
SEARCH_CAP = 1000
MERGE_PR = re.compile(r"^@@(?:Merge pull request #(\d+)|.*\(#(\d+)\)\s*$)")


def _is_dep(pr: dict) -> bool:
    title, branch = pr.get("title") or "", pr.get("headRefName") or ""
    if SELF_VERSION.search(title):
        return False
    return bool(DEP_TITLE.search(title) or DEP_BRANCH.search(branch))


def _windows(start: date, end: date) -> list[tuple[date, date]]:
    """Month-sized search windows: GitHub search returns at most 1000 results per query."""
    out, cur = [], start
    while cur <= end:
        nxt = (cur.replace(day=1) + timedelta(days=32)).replace(day=1)
        out.append((cur, min(end, nxt - timedelta(days=1))))
        cur = nxt
    return out


def _merged(repo: Repo, ctx: Ctx, start: date, end: date) -> tuple[list[dict], bool]:
    def window(span):
        lo, hi = span
        return gh_json(["pr", "list", "-R", f"{ctx.org}/{repo.name}", "--state", "merged", "--search",
                        f"merged:{lo.isoformat()}..{hi.isoformat()}", "--limit", str(SEARCH_CAP), "--json", FIELDS])

    with ThreadPoolExecutor(max_workers=4) as pool:
        chunks = list(pool.map(window, _windows(start, end)))
    seen, merged = set(), []
    for pr in (p for chunk in chunks for p in chunk):
        if pr["number"] not in seen:
            seen.add(pr["number"])
            merged.append(pr)
    return merged, any(len(c) >= SEARCH_CAP for c in chunks)


def _sizes(repo: Repo, ctx: Ctx, prs: list[dict]) -> None:
    def size(pr):
        try:
            pr.update(gh_json(["pr", "view", str(pr["number"]), "-R", f"{ctx.org}/{repo.name}", "--json",
                               SIZE_FIELDS]))
        except Unavailable:
            pass

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(size, prs))


def _lockfile_prs(repo: Repo, since: str) -> dict[int, int]:
    """PR number -> lockfile lines changed, from first-parent commits on the snapshot ref that touched a lockfile.

    GitHub search cannot filter PRs by changed file, so this reads the integration branch instead. Handles
    both merge commits ("Merge pull request #N") and squash commits ("title (#N)").
    """
    proc = run(["git", "-C", str(repo.path), "log", repo.ref, "--first-parent", f"--since={since}",
                "--numstat", "--format=@@%s", "--", "package-lock.json", "**/package-lock.json"], timeout=180)
    out: dict[int, int] = {}
    current = None
    for line in proc.stdout.splitlines():
        if line.startswith("@@"):
            match = MERGE_PR.search(line)
            current = int(match.group(1) or match.group(2)) if match else None
            if current is not None:
                out.setdefault(current, 0)
        elif current is not None and line.strip():
            added, deleted, _ = line.split("\t", 2)
            out[current] += int(added) if added.isdigit() else 0
            out[current] += int(deleted) if deleted.isdigit() else 0
    return out


def collect(repo: Repo, ctx: Ctx) -> dict:
    start = (ctx.now - timedelta(days=ctx.settings["pr_history_days"])).date()
    since = start.isoformat()
    merged, truncated = _merged(repo, ctx, start, ctx.now.date())
    open_prs = gh_json(["pr", "list", "-R", f"{ctx.org}/{repo.name}", "--state", "open", "--limit", "500",
                        "--json", FIELDS])
    deps = [p for p in merged if _is_dep(p)]
    _sizes(repo, ctx, deps)
    hours = [(parse_iso(p["mergedAt"]) - parse_iso(p["createdAt"])).total_seconds() / 3600 for p in deps]
    by_month = Counter(p["mergedAt"][:7] for p in deps)
    authors = Counter((p.get("author") or {}).get("login", "unknown") for p in deps)
    open_deps = [p for p in open_prs if _is_dep(p)]
    lock = _lockfile_prs(repo, since)
    merged_by_number = {p["number"]: p for p in merged}
    lock_merged = {n: lines for n, lines in lock.items()
                   if n in merged_by_number and not SELF_VERSION.search(merged_by_number[n].get("title") or "")}
    dep_numbers = {p["number"] for p in deps}
    lock_by_month = Counter(merged_by_number[n]["mergedAt"][:7] for n in lock_merged)
    return {
        "lockfile_prs": len(lock_merged),
        "lockfile_share": round(len(lock_merged) / len(merged), 3) if merged else None,
        "lockfile_prs_not_title_matched": len(set(lock_merged) - dep_numbers),
        "lockfile_lines_changed": sum(lock_merged.values()),
        "lockfile_by_month": dict(sorted(lock_by_month.items())),
        "lockfile_merge_commits_found": len(lock),
        "window_days": ctx.settings["pr_history_days"],
        "since": since,
        "merged_total": len(merged),
        "merged_dependency": len(deps),
        "dependency_share": round(len(deps) / len(merged), 3) if merged else None,
        "by_dependabot": sum(1 for p in deps if (p.get("author") or {}).get("login", "").startswith(("dependabot",
                                                                                                     "app/dependabot"))),
        "hours_open_to_merge_median": median(hours),
        "lines_changed_total": sum((p.get("additions") or 0) + (p.get("deletions") or 0) for p in deps),
        "by_month": dict(sorted(by_month.items())),
        "authors": authors.most_common(10),
        "open_dependency_prs": len(open_deps),
        "open_dependency_pr_age_days_median": median(
            [(ctx.now - parse_iso(p["createdAt"])).total_seconds() / 86400 for p in open_deps]),
        "prs": [{k: p.get(k) for k in ("number", "title", "headRefName", "createdAt", "mergedAt")} for p in deps],
        "truncated": truncated,
    }
