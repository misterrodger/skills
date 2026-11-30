"""GitHub Actions: pass rates and durations per workflow, plus install/build/test step timings.

Step timings come from the last N successful runs of the build/test/dependency workflows, so no
local `npm ci` is needed.
"""

from __future__ import annotations

import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from lib.common import Ctx, Repo, Unavailable, gh_api_lines, gh_json, git_show, median, parse_iso

TIMED_WORKFLOWS = re.compile(r"(?i)(create artifacts|test|dependency check|quality|build)")
SKIP_WORKFLOWS = re.compile(r"(?i)(cleanup|codeql|manual|hotfix|deploy)")
STEP_BUCKETS = [
    ("npm_audit", re.compile(r"(?i)npm audit|nazar")),
    ("install", re.compile(r"(?i)install (deps|dependencies|node modules|production node modules)|npm ci")),
    ("prune", re.compile(r"(?i)prun")),
    ("build_package", re.compile(r"(?i)build and store|build package|^build$|npm run build|build frontend")),
    ("tests", re.compile(r"(?i)^run (unit )?tests|test coverage|run backend tests|run frontend tests")),
]
JOB_JQ = (".jobs[] | {name, started_at, completed_at, conclusion,"
          " steps: [.steps[] | {name, started_at, completed_at, conclusion}]}")
RUN_FIELDS = "databaseId,workflowName,conclusion,event,createdAt,startedAt,updatedAt,headBranch,status"
RUN_CAP = 1000
DEP_CHECK = re.compile(r"(?i)dependency check")


def _seconds(item: dict) -> float | None:
    start, end = parse_iso(item.get("started_at")), parse_iso(item.get("completed_at"))
    return (end - start).total_seconds() if start and end else None


def _run_minutes(run: dict) -> float | None:
    start, end = parse_iso(run.get("startedAt") or run.get("createdAt")), parse_iso(run.get("updatedAt"))
    return round((end - start).total_seconds() / 60, 2) if start and end else None


def _stats(runs: list[dict]) -> dict:
    done = [r for r in runs if r.get("status") == "completed" and r.get("conclusion") not in ("skipped", "cancelled")]
    ok = [r for r in done if r["conclusion"] == "success"]
    return {
        "runs": len(runs),
        "completed": len(done),
        "success": len(ok),
        "failure": sum(1 for r in done if r["conclusion"] == "failure"),
        "pass_rate": round(len(ok) / len(done), 3) if done else None,
        "duration_min_median": median([_run_minutes(r) for r in ok]),
    }


def _step_timings(repo: Repo, ctx: Ctx, runs: list[dict]) -> dict:
    sample = ctx.settings["ci_sample_runs"]
    picked: dict[str, list[int]] = defaultdict(list)
    for r in sorted(runs, key=lambda r: r["createdAt"], reverse=True):
        wf = r["workflowName"]
        if (r.get("conclusion") == "success" and TIMED_WORKFLOWS.search(wf) and not SKIP_WORKFLOWS.search(wf)
                and len(picked[wf]) < sample):
            picked[wf].append(r["databaseId"])

    def jobs(run_id: int):
        try:
            return gh_api_lines(f"repos/{ctx.org}/{repo.name}/actions/runs/{run_id}/jobs", JOB_JQ, paginate=False)
        except Unavailable:
            return []

    with ThreadPoolExecutor(max_workers=6) as pool:
        fetched = {wf: list(pool.map(jobs, ids)) for wf, ids in picked.items()}

    out = {}
    for wf, run_jobs in fetched.items():
        buckets: dict[str, list[float]] = defaultdict(list)
        job_secs: dict[str, list[float]] = defaultdict(list)
        for job_list in run_jobs:
            per_run: dict[str, float] = defaultdict(float)
            for job in job_list:
                if job.get("conclusion") != "success":
                    continue
                job_secs[job["name"]].append(_seconds(job))
                side = "frontend" if "frontend" in job["name"].lower() else (
                    "backend" if "backend" in job["name"].lower() else "root")
                for step in job.get("steps", []):
                    if step.get("conclusion") != "success":
                        continue
                    for bucket, pattern in STEP_BUCKETS:
                        if pattern.search(step["name"]):
                            secs = _seconds(step) or 0
                            per_run[bucket] += secs
                            per_run[f"{bucket}:{side}"] += secs
                            break
            for bucket, secs in per_run.items():
                if secs > 0:
                    buckets[bucket].append(secs)
        out[wf] = {
            "sampled_runs": len(run_jobs),
            "step_seconds_median": {b: median(v) for b, v in sorted(buckets.items())},
            "job_seconds_median": {j: median(v) for j, v in sorted(job_secs.items())},
        }
    return out


def _runs(repo: Repo, ctx: Ctx, since: str, *extra: str) -> list[dict]:
    return gh_json(["run", "list", "-R", f"{ctx.org}/{repo.name}", "--created", f">={since}",
                    "--limit", str(RUN_CAP), "--json", RUN_FIELDS, *extra])


def collect(repo: Repo, ctx: Ctx) -> dict:
    since = (ctx.now - timedelta(days=ctx.settings["ci_days"])).date().isoformat()
    branch = repo.ref.split("/", 1)[1]
    branch_runs = [r for r in _runs(repo, ctx, since, "--branch", branch) if r.get("event") != "pull_request"]
    all_runs = _runs(repo, ctx, since)
    dep_wf = next((wf for wf in {r["workflowName"] for r in all_runs} if DEP_CHECK.search(wf)), None)
    if not dep_wf and git_show(repo, ".github/workflows/dependency-check.yml"):
        dep_wf = "dependency-check.yml"
    dep_check = _runs(repo, ctx, since, "--workflow", dep_wf) if dep_wf else []

    by_wf_branch: dict[str, list] = defaultdict(list)
    for r in branch_runs:
        by_wf_branch[r["workflowName"]].append(r)
    seen, sample_pool = set(), []
    for r in branch_runs + dep_check + all_runs:
        if r["databaseId"] not in seen:
            seen.add(r["databaseId"])
            sample_pool.append(r)
    return {
        "window_days": ctx.settings["ci_days"],
        "branch": branch,
        "branch_runs": len(branch_runs),
        "truncated": len(branch_runs) >= RUN_CAP or len(dep_check) >= RUN_CAP,
        "branch_overall": _stats(branch_runs),
        "branch_by_workflow": {wf: _stats(rs) for wf, rs in sorted(by_wf_branch.items())},
        "dependency_check_workflow": dep_wf,
        "dependency_check_all_branches": _stats(dep_check) if dep_check else None,
        "step_timings": _step_timings(repo, ctx, sample_pool),
    }
