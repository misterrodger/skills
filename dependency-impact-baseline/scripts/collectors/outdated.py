"""Direct dependency freshness from lockfile-resolved versions vs registry latest.

Computes patch/minor/major behind, libyears (latest publish date minus current publish date)
and deprecated versions in use. Uses deps.dev, falling back to the private registry.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from lib.common import Ctx, Repo, Unavailable, diff_type, git_show_json, parse_iso, pkg_path
from lib.registry import package_info


def _package(repo: Repo, pkg: str, ctx: Ctx) -> dict:
    manifest = git_show_json(repo, pkg_path(pkg, "package.json")) or {}
    lock = git_show_json(repo, pkg_path(pkg, "package-lock.json")) or {}
    lock_pkgs = lock.get("packages", {})
    direct = {**{n: "dev" for n in manifest.get("devDependencies", {}) or {}},
              **{n: "prod" for n in manifest.get("dependencies", {}) or {}}}

    def check(item):
        name, scope = item
        current = (lock_pkgs.get(f"node_modules/{name}") or {}).get("version")
        if not current:
            return {"name": name, "scope": scope, "status": "unresolved"}
        try:
            info = package_info(name, ctx.cache_dir)
        except Unavailable as err:
            return {"name": name, "scope": scope, "current": current, "status": "lookup-failed", "reason": str(err)}
        if not info or not info.get("latest"):
            return {"name": name, "scope": scope, "current": current, "status": "not-found"}
        latest = info["latest"]
        cur_meta = info["versions"].get(current, {})
        lat_meta = info["versions"].get(latest, {})
        cur_date, lat_date = parse_iso(cur_meta.get("published")), parse_iso(lat_meta.get("published"))
        kind = diff_type(current, latest)
        libyears = 0.0
        if kind not in ("current", "unknown") and cur_date and lat_date:
            libyears = max(0.0, (lat_date - cur_date).days / 365.25)
        return {"name": name, "scope": scope, "current": current, "latest": latest, "type": kind,
                "libyears": round(libyears, 3), "deprecated": bool(cur_meta.get("deprecated")),
                "source": info.get("source"), "status": "ok"}

    with ThreadPoolExecutor(max_workers=12) as pool:
        rows = list(pool.map(check, sorted(direct.items())))
    ok = [r for r in rows if r["status"] == "ok"]
    counts = {k: sum(1 for r in ok if r["type"] == k) for k in ("current", "patch", "minor", "major", "unknown")}
    return {
        "direct_total": len(rows),
        "checked": len(ok),
        "behind": counts,
        "behind_prod": {k: sum(1 for r in ok if r["type"] == k and r["scope"] == "prod")
                        for k in ("patch", "minor", "major")},
        "libyears": round(sum(r["libyears"] for r in ok), 2),
        "deprecated": sorted(r["name"] for r in ok if r["deprecated"]),
        "lookup_gaps": [r for r in rows if r["status"] != "ok"],
        "rows": rows,
    }


def collect(repo: Repo, ctx: Ctx) -> dict:
    return {"packages": {pkg: _package(repo, pkg, ctx) for pkg in repo.packages}}
