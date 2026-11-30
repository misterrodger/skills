"""Shared helpers: subprocess, gh, git, aws, semver, stats."""

from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SKILL_ROOT = Path(__file__).resolve().parents[2]


class Unavailable(Exception):
    """Raised by collectors when data cannot be gathered (missing access, tool, or data)."""


@dataclass
class Repo:
    name: str
    group: str
    kind: str
    path: Path
    ref: str = ""
    sha: str = ""
    packages: list[str] = field(default_factory=list)
    lambdas: list[str] | None = None


@dataclass
class Ctx:
    settings: dict
    run_dir: Path
    cache_dir: Path
    now: datetime
    shared: dict = field(default_factory=dict)

    @property
    def org(self) -> str:
        return self.settings["org"]


def run(cmd: list[str], cwd: Path | str | None = None, timeout: int = 300, env: dict | None = None,
        check: bool = False) -> subprocess.CompletedProcess:
    merged = {**os.environ, **(env or {})}
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=merged)
    if check and proc.returncode != 0:
        raise Unavailable(f"{' '.join(cmd[:4])} failed ({proc.returncode}): {proc.stderr.strip()[:300]}")
    return proc


TRANSIENT = re.compile(r"HTTP 5\d\d|Bad Gateway|timed out|timeout|connection reset", re.I)


def run_gh(cmd: list[str], timeout: int = 300, attempts: int = 3) -> subprocess.CompletedProcess:
    for attempt in range(attempts):
        proc = run(cmd, timeout=timeout)
        if proc.returncode == 0 or not TRANSIENT.search(proc.stderr + proc.stdout) or attempt == attempts - 1:
            return proc
        time.sleep(2 ** (attempt + 1))
    return proc


def gh_api(path: str, paginate: bool = False, jq: str | None = None, timeout: int = 300) -> Any:
    cmd = ["gh", "api", path]
    if paginate:
        cmd.append("--paginate")
    if jq:
        cmd += ["--jq", jq]
    proc = run_gh(cmd, timeout=timeout)
    if proc.returncode != 0:
        msg = (proc.stdout or proc.stderr).strip()
        try:
            msg = json.loads(msg).get("message", msg)
        except (json.JSONDecodeError, AttributeError):
            pass
        raise Unavailable(f"gh api {path}: {str(msg)[:200]}")
    return proc.stdout


def gh_api_lines(path: str, jq: str, paginate: bool = True) -> list[dict]:
    out = gh_api(path, paginate=paginate, jq=jq)
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def gh_json(args: list[str], timeout: int = 300) -> Any:
    proc = run_gh(["gh", *args], timeout=timeout)
    if proc.returncode != 0:
        raise Unavailable(f"gh {' '.join(args[:3])}: {proc.stderr.strip()[:200]}")
    return json.loads(proc.stdout or "null")


def aws_json(args: list[str], ctx: Ctx, timeout: int = 120, account: dict | None = None) -> Any:
    profile = (account or {}).get("profile", ctx.settings["aws_profile"])
    region = (account or {}).get("region", ctx.settings["aws_region"])
    cmd = ["aws", *args, "--output", "json", "--region", region, "--profile", profile]
    proc = run(cmd, timeout=timeout)
    if proc.returncode != 0:
        raise Unavailable(f"aws {' '.join(args[:2])}: {proc.stderr.strip()[:200]}")
    return json.loads(proc.stdout or "null")


def git(repo: Repo, *args: str, timeout: int = 120) -> str:
    proc = run(["git", "-C", str(repo.path), *args], timeout=timeout)
    if proc.returncode != 0:
        raise Unavailable(f"git {' '.join(args[:2])}: {proc.stderr.strip()[:200]}")
    return proc.stdout


def git_show(repo: Repo, path: str) -> str | None:
    proc = run(["git", "-C", str(repo.path), "show", f"{repo.ref}:{path}"])
    return proc.stdout if proc.returncode == 0 else None


def git_show_json(repo: Repo, path: str) -> dict | None:
    text = git_show(repo, path)
    return json.loads(text) if text else None


def pkg_path(pkg: str, file: str) -> str:
    return file if pkg == "." else f"{pkg}/{file}"


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def days_between(start: datetime | None, end: datetime | None) -> float | None:
    if not start or not end:
        return None
    return (end - start).total_seconds() / 86400


def median(values: list[float]) -> float | None:
    clean = [v for v in values if v is not None]
    return round(statistics.median(clean), 2) if clean else None


def percentile(values: list[float], pct: float) -> float | None:
    clean = sorted(v for v in values if v is not None)
    if not clean:
        return None
    idx = min(len(clean) - 1, max(0, round(pct / 100 * (len(clean) - 1))))
    return round(clean[idx], 2)


SEMVER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?")


def parse_semver(version: str | None) -> tuple[int, int, int, str] | None:
    match = SEMVER_RE.match(version or "")
    if not match:
        return None
    major, minor, patch, pre = match.groups()
    return int(major), int(minor), int(patch), pre or ""


def semver_key(version: str) -> tuple:
    parsed = parse_semver(version)
    if not parsed:
        return (-1, -1, -1, 0, "")
    major, minor, patch, pre = parsed
    return (major, minor, patch, 0 if pre else 1, pre)


def diff_type(current: str, latest: str) -> str:
    cur, lat = parse_semver(current), parse_semver(latest)
    if not cur or not lat:
        return "unknown"
    if semver_key(current) >= semver_key(latest):
        return "current"
    if cur[0] != lat[0]:
        return "major"
    if cur[1] != lat[1]:
        return "minor"
    return "patch"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True, default=str))


def read_json(path: Path) -> Any:
    return json.loads(path.read_text()) if path.exists() else None
