"""Where legacy-peer-deps is configured today, and when it was added/removed (git pickaxe on the snapshot ref)."""

from __future__ import annotations

from lib.common import Ctx, Repo, run

PATHSPEC = ["--", ".", ":(exclude)**/package-lock.json", ":(exclude)package-lock.json"]
DOC_SUFFIXES = (".md", ".mdc", ".txt")


def _category(path: str) -> str:
    if path.endswith(DOC_SUFFIXES):
        return "docs"
    if path.endswith(".npmrc"):
        return "npmrc"
    if path.startswith(".github/workflows/"):
        return "workflow"
    if path.endswith("package.json"):
        return "package.json"
    if path.endswith((".sh", ".yml", ".yaml")):
        return "script/ci"
    return "other"


def collect(repo: Repo, ctx: Ctx) -> dict:
    grep = run(["git", "-C", str(repo.path), "grep", "-n", "-I", "legacy-peer-deps", repo.ref, *PATHSPEC])
    hits = []
    for line in grep.stdout.splitlines():
        _, path, lineno, text = line.split(":", 3)
        hits.append({"path": path, "line": int(lineno), "category": _category(path), "text": text.strip()[:160]})
    active = [h for h in hits if h["category"] != "docs" and "false" not in h["text"].lower()]

    log = run(["git", "-C", str(repo.path), "log", repo.ref, "--format=%H|%cI|%an|%s", "-S", "legacy-peer-deps",
               *PATHSPEC])
    commits = [dict(zip(("sha", "date", "author", "subject"), l.split("|", 3))) for l in log.stdout.splitlines()]
    return {
        "active": bool(active),
        "active_locations": sorted({f"{h['path']} ({h['category']})" for h in active}),
        "hits": hits,
        "first_seen": commits[-1]["date"] if commits else None,
        "last_changed": commits[0]["date"] if commits else None,
        "removed_on": commits[0]["date"] if commits and not active else None,
        "history": commits[:20],
    }
