"""npx nazar-audit against the lockfile at the snapshot ref (no install needed).

Runs in an isolated temp dir holding only package.json + package-lock.json, against the public npm
registry (same as the repos' own `audit` scripts). Prod vs dev is derived from lockfile `dev` flags,
because npm audit --omit=dev does not filter reliably without node_modules.
"""

from __future__ import annotations

import json
import tempfile
from collections import Counter
from pathlib import Path

from lib.common import Ctx, Repo, Unavailable, git_show, pkg_path, run

SEVERITIES = ["critical", "high", "moderate", "low", "info"]


def _fix_kind(fix) -> str:
    if fix is False or fix is None:
        return "none"
    if isinstance(fix, dict):
        kind = fix.get("kind")
        if kind == "none":
            return "none"
        if fix.get("isSemVerMajor") or kind in ("major", "breaking"):
            return "major"
    return "compatible"


def _audit(repo: Repo, pkg: str, ctx: Ctx) -> dict:
    manifest = git_show(repo, pkg_path(pkg, "package.json"))
    lock_text = git_show(repo, pkg_path(pkg, "package-lock.json"))
    if not manifest or not lock_text:
        return {"status": "unavailable", "reason": "no package-lock.json"}
    lock = json.loads(lock_text)
    with tempfile.TemporaryDirectory(prefix="nazar-") as tmp:
        Path(tmp, "package.json").write_text(manifest)
        Path(tmp, "package-lock.json").write_text(lock_text)
        proc = run(["npx", "-y", "nazar-audit", "--format", "json", "--timeout", "120"], cwd=tmp, timeout=240,
                   env={"npm_config_registry": "https://registry.npmjs.org", "npm_config_engine_strict": "false"})
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as err:
        raise Unavailable(f"nazar-audit output not JSON (exit {proc.returncode}): {proc.stderr[:200]}") from err

    lock_pkgs = lock.get("packages", {})
    rows, sev, sev_prod, fix = [], Counter(), Counter(), Counter()
    advisories = set()
    for v in data.get("vulnerabilities", []):
        nodes = v.get("nodes") or []
        dev_only = bool(nodes) and all(lock_pkgs.get(n, {}).get("dev") for n in nodes)
        kind = _fix_kind(v.get("fixAvailable"))
        sev[v["severity"]] += 1
        fix[kind] += 1
        if not dev_only:
            sev_prod[v["severity"]] += 1
        for adv in v.get("advisories") or []:
            advisories.add(adv.get("url") or str(adv.get("source")))
        rows.append({"name": v["name"], "severity": v["severity"], "direct": v.get("isDirect"),
                     "dev_only": dev_only, "fix": kind, "advisories": len(v.get("advisories") or [])})
    return {
        "tool": "nazar-audit",
        "metadata": data.get("metadata", {}),
        "total": sum(sev.values()),
        "by_severity": {s: sev.get(s, 0) for s in SEVERITIES},
        "prod_by_severity": {s: sev_prod.get(s, 0) for s in SEVERITIES},
        "fix": {k: fix.get(k, 0) for k in ("compatible", "major", "none")},
        "unique_advisories": len(advisories),
        "vulnerable_packages": sorted(rows, key=lambda r: (SEVERITIES.index(r["severity"]), r["name"])),
    }


def collect(repo: Repo, ctx: Ctx) -> dict:
    out = {}
    for pkg in repo.packages:
        try:
            out[pkg] = _audit(repo, pkg, ctx)
        except Unavailable as err:
            out[pkg] = {"status": "unavailable", "reason": str(err)}
    return {"packages": out}
