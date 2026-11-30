"""package.json + package-lock.json at the snapshot ref: sizes, duplicates, overrides, internal versions."""

from __future__ import annotations

import re
from collections import defaultdict

from lib.common import Ctx, Repo, git_show, git_show_json, pkg_path

INTERNAL_RE = re.compile(r"^(connex-|@cai/|@commandalkon/|@types/connex)")


def _count_overrides(node: dict | str) -> int:
    if not isinstance(node, dict):
        return 1
    return sum(_count_overrides(v) for v in node.values()) or 1


def _package(repo: Repo, pkg: str) -> dict:
    manifest = git_show_json(repo, pkg_path(pkg, "package.json")) or {}
    lock = git_show_json(repo, pkg_path(pkg, "package-lock.json"))
    deps = manifest.get("dependencies", {}) or {}
    dev_deps = manifest.get("devDependencies", {}) or {}
    overrides = manifest.get("overrides", {}) or {}
    result = {
        "name": manifest.get("name"),
        "version": manifest.get("version"),
        "engines": manifest.get("engines", {}),
        "direct_deps": len(deps),
        "direct_dev_deps": len(dev_deps),
        "peer_deps": len(manifest.get("peerDependencies", {}) or {}),
        "overrides_top_level": len(overrides),
        "overrides_total": _count_overrides(overrides) if overrides else 0,
        "overrides": sorted(overrides),
        "npmrc": (git_show(repo, pkg_path(pkg, ".npmrc")) or "").count("\n") > 0,
        "has_lockfile": lock is not None,
    }
    if not lock:
        return result

    packages = {k: v for k, v in (lock.get("packages") or {}).items() if k}
    versions_by_name: dict[str, set[str]] = defaultdict(set)
    for key, meta in packages.items():
        if meta.get("link") or "node_modules/" not in key:
            continue
        name = key.rsplit("node_modules/", 1)[1]
        if meta.get("version"):
            versions_by_name[name].add(meta["version"])
    dupes = {n: sorted(v) for n, v in versions_by_name.items() if len(v) > 1}
    top_dupes = sorted(dupes.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:15]

    internal = {}
    for name in sorted({*deps, *dev_deps}):
        if INTERNAL_RE.match(name):
            resolved = (packages.get(f"node_modules/{name}") or {}).get("version")
            internal[name] = {"spec": deps.get(name) or dev_deps.get(name), "resolved": resolved}

    result.update({
        "lockfile_version": lock.get("lockfileVersion"),
        "installed_packages": len(packages),
        "installed_dev_only": sum(1 for v in packages.values() if v.get("dev")),
        "unique_names": len(versions_by_name),
        "duplicate_names": len(dupes),
        "duplicate_extra_copies": sum(len(v) - 1 for v in dupes.values()),
        "top_duplicates": [{"name": n, "versions": v} for n, v in top_dupes],
        "internal_deps": internal,
    })
    return result


def collect(repo: Repo, ctx: Ctx) -> dict:
    return {"packages": {pkg: _package(repo, pkg) for pkg in repo.packages}}
