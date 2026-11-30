"""GitHub-side security state: Dependabot alerts (all states, for age/MTTR), SBOM size, feature flags."""

from __future__ import annotations

import json
from collections import Counter
from datetime import timedelta

from lib.common import Ctx, Repo, Unavailable, days_between, gh_api, gh_api_lines, median, parse_iso, percentile

ALERT_JQ = (
    ".[] | {number, state, severity: .security_advisory.severity, ghsa: .security_advisory.ghsa_id,"
    " package: .dependency.package.name, manifest: .dependency.manifest_path, scope: .dependency.scope,"
    " created_at, fixed_at, dismissed_at, dismissed_reason, auto_dismissed_at}"
)
SEVERITIES = ["critical", "high", "medium", "low"]


def _alerts(repo: Repo, ctx: Ctx) -> dict:
    try:
        alerts = gh_api_lines(
            f"repos/{ctx.org}/{repo.name}/dependabot/alerts?per_page=100&state=open,fixed,dismissed,auto_dismissed",
            ALERT_JQ)
    except Unavailable as err:
        return {"status": "unavailable", "reason": str(err)}
    now = ctx.now
    year_ago = now - timedelta(days=365)
    open_alerts = [a for a in alerts if a["state"] == "open"]
    fixed = [a for a in alerts if a["state"] == "fixed"]
    fixed_recent = [a for a in fixed if (parse_iso(a["fixed_at"]) or now) >= year_ago]
    open_ages = [days_between(parse_iso(a["created_at"]), now) for a in open_alerts]
    fix_days = [days_between(parse_iso(a["created_at"]), parse_iso(a["fixed_at"])) for a in fixed_recent]
    first_alert = min((a["created_at"] for a in alerts), default=None)
    return {
        "total_all_states": len(alerts),
        "open": len(open_alerts),
        "open_by_severity": {s: sum(1 for a in open_alerts if a["severity"] == s) for s in SEVERITIES},
        "open_by_scope": dict(Counter(a["scope"] or "unknown" for a in open_alerts)),
        "open_by_manifest": dict(Counter(a["manifest"] for a in open_alerts)),
        "open_age_days_median": median(open_ages),
        "open_age_days_p90": percentile(open_ages, 90),
        "open_age_days_max": round(max(open_ages), 1) if open_ages else None,
        "fixed_last_365d": len(fixed_recent),
        "days_to_fix_median_365d": median(fix_days),
        "dismissed": dict(Counter(a["dismissed_reason"] or "unspecified" for a in alerts if a["state"] == "dismissed")),
        "auto_dismissed": sum(1 for a in alerts if a["state"] == "auto_dismissed"),
        "first_alert_at": first_alert,
        "top_open_packages": Counter(a["package"] for a in open_alerts).most_common(10),
        "alerts": alerts,
    }


def _sbom(repo: Repo, ctx: Ctx) -> dict:
    try:
        count = gh_api(f"repos/{ctx.org}/{repo.name}/dependency-graph/sbom", jq=".sbom.packages | length")
        return {"packages": int(count.strip())}
    except (Unavailable, ValueError) as err:
        return {"status": "unavailable", "reason": str(err)}


def _features(repo: Repo, ctx: Ctx) -> dict:
    try:
        data = json.loads(gh_api(f"repos/{ctx.org}/{repo.name}", jq="{sa: .security_and_analysis, default_branch, "
                                                                     "visibility, archived}"))
    except Unavailable as err:
        return {"status": "unavailable", "reason": str(err)}
    sa = data.get("sa") or {}
    return {
        "default_branch": data.get("default_branch"),
        "visibility": data.get("visibility"),
        "security_and_analysis": {k: v.get("status") for k, v in sa.items()} if sa else "not visible (needs admin)",
    }


def collect(repo: Repo, ctx: Ctx) -> dict:
    return {"dependabot_alerts": _alerts(repo, ctx), "sbom": _sbom(repo, ctx), "features": _features(repo, ctx)}
