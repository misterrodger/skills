#!/usr/bin/env python3
"""Collect a dependency-health snapshot for every configured repo.

Reads each repo at origin/develop (or origin/HEAD) via `git show`, so local working branches are never
touched. Writes results/<date>/raw/<repo>/<collector>.json plus timings.json and run_meta.json.

Usage:
  run.py [--repos a,b] [--only vulns,ci] [--skip aws_runtime] [--date YYYY-MM-DD] [--no-fetch] [--workers N]
"""

from __future__ import annotations

import argparse
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from collectors import COLLECTORS  # noqa: E402
from lib.common import SKILL_ROOT, Ctx, Repo, Unavailable, read_json, run, utcnow, write_json  # noqa: E402

PACKAGE_CANDIDATES = [".", "backend", "frontend"]


def _prepare(repo: Repo, fetch: bool) -> Repo:
    if not (repo.path / ".git").exists():
        raise Unavailable(f"not cloned at {repo.path}")
    git = ["git", "-C", str(repo.path)]
    has_develop = run([*git, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/develop"]).returncode == 0
    if has_develop:
        branch = "develop"
    else:
        head = run([*git, "symbolic-ref", "--short", "refs/remotes/origin/HEAD"]).stdout.strip()
        branch = head.split("/", 1)[1] if head else "main"
    if fetch:
        run([*git, "fetch", "origin", branch, "--quiet"], timeout=180, check=True)
    repo.ref = f"origin/{branch}"
    repo.sha = run([*git, "rev-parse", repo.ref], check=True).stdout.strip()
    if not repo.packages:
        repo.packages = [p for p in PACKAGE_CANDIDATES
                         if run([*git, "cat-file", "-e", f"{repo.ref}:{'' if p == '.' else p + '/'}package.json"])
                         .returncode == 0]
    return repo


def _tool_versions() -> dict:
    cmds = {"node": ["node", "-v"], "npm": ["npm", "-v"], "gh": ["gh", "--version"], "aws": ["aws", "--version"],
            "nazar-audit": ["npm", "view", "nazar-audit", "version", "--registry=https://registry.npmjs.org"]}
    def first_line(cmd: list[str]) -> str | None:
        proc = run(cmd)
        text = (proc.stdout or proc.stderr).strip()
        return text.splitlines()[0] if proc.returncode == 0 and text else None

    return {k: first_line(c) for k, c in cmds.items()}


def _save_meta(run_dir: Path, timings: list[dict], total: float, workers: int, meta: dict) -> None:
    """Merge into an existing snapshot so partial reruns (--repos/--only) don't drop earlier results."""
    old_meta = read_json(run_dir / "run_meta.json") or {}
    old_timings = read_json(run_dir / "timings.json") or {}
    rerun = {(t["repo"], t["collector"]) for t in timings if t["repo"] != "*"}
    kept = [t for t in old_timings.get("tasks", []) if (t["repo"], t["collector"]) not in rerun]
    if old_meta:
        meta["generated_at"] = old_meta.get("generated_at", meta["generated_at"])
        meta["collectors"] = sorted({*old_meta.get("collectors", []), *meta["collectors"]})
        meta["repos"] = {**old_meta.get("repos", {}), **meta["repos"]}
        meta["skipped"] = sorted(set(old_meta.get("skipped", [])) - set(meta["repos"]) | set(meta["skipped"]))
        meta["reruns"] = [*old_meta.get("reruns", []),
                          {"at": utcnow().isoformat(), "tasks": sorted(f"{r}:{c}" for r, c in rerun)}]
    meta["repos"] = dict(sorted(meta["repos"].items()))
    write_json(run_dir / "timings.json", {
        "total_seconds": old_timings.get("total_seconds", total), "workers": old_timings.get("workers", workers),
        "rerun_seconds": round(old_timings.get("rerun_seconds", 0) + (total if old_timings else 0), 2),
        "tasks": kept + [t for t in timings if not (old_timings and t["repo"] == "*")],
    })
    write_json(run_dir / "run_meta.json", meta)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(SKILL_ROOT / "config" / "repos.yaml"))
    parser.add_argument("--repos")
    parser.add_argument("--only")
    parser.add_argument("--skip")
    parser.add_argument("--date")
    parser.add_argument("--no-fetch", action="store_true")
    parser.add_argument("--workers", type=int)
    args = parser.parse_args()

    config = yaml.safe_load(Path(args.config).read_text())
    settings = config["settings"]
    now = utcnow()
    date = args.date or now.date().isoformat()
    run_dir = SKILL_ROOT / "results" / date
    ctx = Ctx(settings=settings, run_dir=run_dir, cache_dir=SKILL_ROOT / "cache" / date, now=now)
    root = Path(settings["local_root"]).expanduser()

    wanted = set(args.repos.split(",")) if args.repos else None
    repos = [Repo(name=r["name"], group=r.get("group", ""), kind=r.get("kind", ""), path=root / r["name"],
                  packages=r.get("packages") or [], lambdas=r.get("lambdas"))
             for r in config["repos"] if not wanted or r["name"] in wanted]
    collectors = [c for c in COLLECTORS
                  if (not args.only or c in args.only.split(",")) and (not args.skip or c not in args.skip.split(","))]
    workers = args.workers or settings.get("max_workers", 8)

    timings: list[dict] = []
    t0 = time.monotonic()
    ready: list[Repo] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_prepare, r, not args.no_fetch): r for r in repos}
        for fut in as_completed(futures):
            repo = futures[fut]
            try:
                ready.append(fut.result())
            except Exception as err:  # noqa: BLE001
                print(f"[skip] {repo.name}: {err}", flush=True)
                write_json(run_dir / "raw" / repo.name / "_repo.json", {"status": "unavailable", "reason": str(err)})
    timings.append({"repo": "*", "collector": "git_fetch", "seconds": round(time.monotonic() - t0, 2)})
    print(f"[fetch] {len(ready)}/{len(repos)} repos ready in {time.monotonic() - t0:.1f}s", flush=True)

    def task(repo: Repo, name: str) -> dict:
        start = time.monotonic()
        try:
            result = {"status": "ok", "data": COLLECTORS[name].collect(repo, ctx)}
        except Unavailable as err:
            result = {"status": "unavailable", "reason": str(err)}
        except Exception as err:  # noqa: BLE001
            result = {"status": "error", "reason": f"{type(err).__name__}: {err}",
                      "traceback": traceback.format_exc()[-2000:]}
        result["seconds"] = round(time.monotonic() - start, 2)
        write_json(run_dir / "raw" / repo.name / f"{name}.json", result)
        return {"repo": repo.name, "collector": name, "status": result["status"], "seconds": result["seconds"]}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(task, r, c) for r in ready for c in collectors]
        for i, fut in enumerate(as_completed(futures), 1):
            t = fut.result()
            timings.append(t)
            flag = "" if t["status"] == "ok" else f" [{t['status']}]"
            print(f"[{i}/{len(futures)}] {t['repo']} {t['collector']} {t['seconds']}s{flag}", flush=True)

    total = round(time.monotonic() - t0, 2)
    _save_meta(run_dir, timings, total, workers, {
        "date": date, "generated_at": now.isoformat(), "settings": settings, "collectors": collectors,
        "tools": _tool_versions(),
        "repos": {r.name: {"ref": r.ref, "sha": r.sha, "packages": r.packages, "group": r.group, "kind": r.kind}
                  for r in ready},
        "skipped": sorted({r.name for r in repos} - {r.name for r in ready}),
    })
    print(f"[done] {len(timings) - 1} tasks in {total}s -> {run_dir}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
