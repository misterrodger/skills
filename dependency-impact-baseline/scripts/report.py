#!/usr/bin/env python3
"""Turn results/<date>/raw into summary.json, charts/*.png and report.md.

Usage: report.py [--date YYYY-MM-DD]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.common import SKILL_ROOT, median, write_json  # noqa: E402

SEV = ["critical", "high", "moderate", "low"]
SEV_COLORS = {"critical": "#7f1d1d", "high": "#dc2626", "moderate": "#f59e0b", "low": "#eab308"}
BEHIND = ["major", "minor", "patch"]
BEHIND_COLORS = {"major": "#dc2626", "minor": "#f59e0b", "patch": "#2563eb"}


def load(run_dir: Path) -> dict:
    return {d.name: {p.stem: json.loads(p.read_text()) for p in d.glob("*.json")}
            for d in (run_dir / "raw").iterdir() if d.is_dir()}


def ok(docs: dict, name: str):
    doc = docs.get(name) or {}
    return doc.get("data") if doc.get("status") == "ok" else None


def pkgs(data: dict | None, key: str = "packages") -> dict:
    return (data or {}).get(key) or {}


def add_counts(counter: Counter, counts: dict | None) -> None:
    counter.update({k: v for k, v in (counts or {}).items() if isinstance(v, (int, float))})


def mb(n: float | None) -> str:
    return f"{n / 1024 / 1024:.1f}" if n else "—"


def num(n, digits=0) -> str:
    if n is None:
        return "—"
    return f"{n:,.{digits}f}" if digits else f"{n:,.0f}"


def cell(value) -> str:
    return "—" if value is None or value == "" else str(value).replace("|", "/")


def table(headers: list[str], rows: list[list]) -> str:
    head = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(cell(c) for c in row) + " |" for row in rows]
    return "\n".join([head, rule, *body])


def stacked_bar(path: Path, labels: list[str], series: dict[str, list[float]], colors: dict[str, str],
                title: str, xlabel: str) -> None:
    fig, ax = plt.subplots(figsize=(max(8, len(labels) * 0.55), 6))
    left = [0.0] * len(labels)
    for name, values in series.items():
        ax.barh(labels, values, left=left, label=name, color=colors.get(name))
        left = [a + b for a, b in zip(left, values)]
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.invert_yaxis()
    ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def bar(path: Path, labels: list[str], values: list[float], title: str, xlabel: str, color: str = "#2563eb") -> None:
    fig, ax = plt.subplots(figsize=(max(8, len(labels) * 0.55), 6))
    ax.barh(labels, values, color=color)
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.invert_yaxis()
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def build(run_dir: Path) -> dict:
    meta = json.loads((run_dir / "run_meta.json").read_text())
    timings = json.loads((run_dir / "timings.json").read_text()) if (run_dir / "timings.json").exists() else {}
    raw = load(run_dir)
    repos = []
    internal: dict[str, dict[str, str]] = defaultdict(dict)
    months: Counter = Counter()
    lock_months: Counter = Counter()
    aws_accounts: dict[str, dict] = {}

    for name in sorted(meta["repos"]):
        info = meta["repos"][name]
        docs = raw.get(name, {})
        manifest, vulns, outdated = ok(docs, "manifest"), ok(docs, "vulns"), ok(docs, "outdated")
        security, prs, ci = ok(docs, "github_security"), ok(docs, "pr_history"), ok(docs, "ci")
        aws, legacy, local = ok(docs, "aws_runtime"), ok(docs, "legacy_peer_deps"), ok(docs, "node_modules_local")

        sev, sev_prod, fix = Counter(), Counter(), Counter()
        for pkg in pkgs(vulns).values():
            add_counts(sev, pkg.get("by_severity"))
            add_counts(sev_prod, pkg.get("prod_by_severity"))
            add_counts(fix, pkg.get("fix"))
        behind, libyears, deprecated = Counter(), 0.0, []
        for pkg in pkgs(outdated).values():
            add_counts(behind, pkg.get("behind"))
            libyears += pkg.get("libyears") or 0
            deprecated += pkg.get("deprecated") or []
        installed = dupes = overrides = direct = 0
        for pkg_name, pkg in pkgs(manifest).items():
            installed += pkg.get("installed_packages") or 0
            dupes += pkg.get("duplicate_names") or 0
            overrides += pkg.get("overrides_total") or 0
            direct += (pkg.get("direct_deps") or 0) + (pkg.get("direct_dev_deps") or 0)
            for dep, ver in (pkg.get("internal_deps") or {}).items():
                internal[dep][f"{name}:{pkg_name}"] = (ver or {}).get("resolved")
        alerts = (security or {}).get("dependabot_alerts") or {}
        timings_by_wf = (ci or {}).get("step_timings") or {}
        dep_wf = next((wf for wf in timings_by_wf if "dependency check" in wf.lower()), None)
        preferred = [timings_by_wf[dep_wf]] if dep_wf else list(timings_by_wf.values())

        def step(bucket):
            return median([(wf.get("step_seconds_median") or {}).get(bucket) for wf in preferred])

        lambdas = (aws or {}).get("lambdas") or []
        first_account = next(iter((aws or {}).get("accounts") or {}), None)
        primary = [f for f in lambdas if f.get("account", first_account) == first_account]
        main_fn = next((f for f in primary if f["name"] in (name, name.removeprefix("cds-"))), None) or (
            max(primary, key=lambda f: f.get("code_size") or 0) if primary else None)
        for label, status in ((aws or {}).get("accounts") or {}).items():
            aws_accounts[label] = status
        first_alert = (alerts.get("first_alert_at") or "")[:10]
        alerts_new = bool(alerts and not alerts.get("status") and (
            not alerts.get("total_all_states") or first_alert >= meta["date"]))
        months.update((prs or {}).get("by_month") or {})
        lock_months.update((prs or {}).get("lockfile_by_month") or {})
        repos.append({
            "name": name, "group": info["group"], "kind": info["kind"], "sha": info["sha"][:10],
            "ref": info["ref"], "packages": info["packages"],
            "installed": installed, "direct": direct, "duplicate_names": dupes, "overrides": overrides,
            "vulns": dict(sev), "vulns_prod": dict(sev_prod), "fix": dict(fix),
            "behind": dict(behind), "libyears": round(libyears, 1), "deprecated": sorted(set(deprecated)),
            "alerts_open": alerts.get("open"), "alerts_by_severity": alerts.get("open_by_severity"),
            "alerts_age_median": alerts.get("open_age_days_median"),
            "alerts_age_max": alerts.get("open_age_days_max"),
            "alerts_fixed_365d": alerts.get("fixed_last_365d"),
            "alerts_mttr_days": alerts.get("days_to_fix_median_365d"),
            "alerts_status": alerts.get("status") or ("ok" if alerts else "missing"),
            "sbom_packages": ((security or {}).get("sbom") or {}).get("packages"),
            "legacy_peer_deps": (legacy or {}).get("active"),
            "legacy_since": (legacy or {}).get("first_seen"),
            "legacy_removed": (legacy or {}).get("removed_on"),
            "legacy_locations": (legacy or {}).get("active_locations"),
            "dep_prs": (prs or {}).get("merged_dependency"),
            "dep_pr_share": (prs or {}).get("dependency_share"),
            "dep_pr_hours": (prs or {}).get("hours_open_to_merge_median"),
            "dep_pr_by_bot": (prs or {}).get("by_dependabot"),
            "open_dep_prs": (prs or {}).get("open_dependency_prs"),
            "merged_total": (prs or {}).get("merged_total"),
            "lockfile_prs": (prs or {}).get("lockfile_prs"),
            "lockfile_share": (prs or {}).get("lockfile_share"),
            "lockfile_untitled": (prs or {}).get("lockfile_prs_not_title_matched"),
            "lockfile_lines": (prs or {}).get("lockfile_lines_changed"),
            "ci_pass_rate": ((ci or {}).get("branch_overall") or {}).get("pass_rate"),
            "ci_runs": ((ci or {}).get("branch_overall") or {}).get("completed"),
            "dep_check": (ci or {}).get("dependency_check_all_branches"),
            "ci_truncated": bool((ci or {}).get("truncated")),
            "install_seconds": step("install"),
            "install_backend": step("install:backend"),
            "install_frontend": step("install:frontend"),
            "audit_seconds": step("npm_audit"),
            "install_source": dep_wf or ("median of build/test workflows" if timings_by_wf else None),
            "lambda_bytes": (main_fn or {}).get("code_size"),
            "lambda_name": (main_fn or {}).get("name"),
            "lambda_count": len(lambdas),
            "alerts_new": alerts_new,
            "cold_starts": [f for f in lambdas if (f.get("cold_start") or {}).get("invocations")],
            "node_modules_kib": sum((p.get("kib") or 0) for p in pkgs(local).values()) or None,
            "dependabot_config": (ok(docs, "repo_meta") or {}).get("dependabot_config"),
            "failures": {k: docs[k].get("reason", "")[:160] for k in docs
                         if docs[k].get("status") not in ("ok", None) and not k.startswith("_")},
        })

    def total(key, sub=None):
        if sub:
            return sum((r[key] or {}).get(sub, 0) for r in repos)
        return sum(r[key] or 0 for r in repos)

    internal_spread = {
        dep: {"versions": sorted(set(v for v in used.values() if v)), "repos": len(used)}
        for dep, used in internal.items() if len({v for v in used.values() if v}) > 1
    }
    return {
        "meta": meta, "timings": timings, "repos": repos,
        "totals": {
            "repos": len(repos),
            "vulns": {s: total("vulns", s) for s in SEV},
            "alerts_open": total("alerts_open"),
            "libyears": round(total("libyears"), 1),
            "major_behind": total("behind", "major"),
            "duplicate_names": total("duplicate_names"),
            "overrides": total("overrides"),
            "legacy_peer_deps_repos": sum(1 for r in repos if r["legacy_peer_deps"]),
            "dep_prs": total("dep_prs"),
            "lockfile_prs": total("lockfile_prs"),
            "lockfile_lines": total("lockfile_lines"),
            "deprecated_direct": sum(len(r["deprecated"]) for r in repos),
        },
        "internal_spread": internal_spread,
        "dep_prs_by_month": dict(sorted(months.items())),
        "lockfile_prs_by_month": dict(sorted(lock_months.items())),
        "aws_accounts": aws_accounts,
    }


def charts(summary: dict, out: Path) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    repos = summary["repos"]
    labels = [r["name"].removeprefix("cds-").removeprefix("connex-") for r in repos]
    written = []

    def save(name, *args, kind="stacked", **kwargs):
        path = out / name
        (stacked_bar if kind == "stacked" else bar)(path, labels, *args, **kwargs)
        written.append(name)

    save("vulns-by-repo.png", {s: [r["vulns"].get(s, 0) for r in repos] for s in SEV}, SEV_COLORS,
         "Vulnerable packages (npm audit)", "packages")
    save("outdated-by-repo.png", {s: [r["behind"].get(s, 0) for r in repos] for s in BEHIND}, BEHIND_COLORS,
         "Direct dependencies behind latest", "dependencies")
    save("libyears-by-repo.png", [r["libyears"] for r in repos], title="Direct-dependency libyears behind",
         xlabel="libyears", kind="bar", color="#7c3aed")
    first_account = next(iter(summary.get("aws_accounts") or {}), "default")
    save("lambda-size.png", [(r["lambda_bytes"] or 0) / 1024 / 1024 for r in repos],
         title=f"Deployed Lambda code size ({first_account})", xlabel="MB", kind="bar", color="#0f766e")
    months = summary["dep_prs_by_month"]
    lock_months = summary.get("lockfile_prs_by_month") or {}
    keys = sorted({*months, *lock_months})
    if keys:
        fig, ax = plt.subplots(figsize=(10, 4))
        x = range(len(keys))
        ax.bar([i - 0.2 for i in x], [lock_months.get(k, 0) for k in keys], width=0.4, color="#94a3b8",
               label="touched package-lock.json")
        ax.bar([i + 0.2 for i in x], [months.get(k, 0) for k in keys], width=0.4, color="#2563eb",
               label="dependency title/branch")
        ax.set_xticks(list(x), keys)
        ax.set_title("Merged PRs per month")
        ax.legend()
        ax.tick_params(axis="x", rotation=45)
        fig.tight_layout()
        fig.savefig(out / "dep-prs-by-month.png", dpi=120)
        plt.close(fig)
        written.append("dep-prs-by-month.png")
    return written


def markdown(summary: dict, chart_names: list[str]) -> str:
    t, meta = summary["totals"], summary["meta"]
    repos = summary["repos"]
    lines = [
        f"# Measuring the impact — baseline {meta['date']}",
        "",
        f"Snapshot of dependency health across {t['repos']} repos, taken {meta['generated_at'][:16]} UTC, "
        f"read from each repo's default integration branch without touching local working copies.",
        "",
        f"Tools: {', '.join(f'{k} {v}' for k, v in meta.get('tools', {}).items() if v and k != 'nazar-audit')}.",
        "",
        "## Headline numbers",
        "",
        table(["Metric", "Value"], [
            ["Vulnerable packages (critical / high / moderate / low)",
             " / ".join(num(t["vulns"][s]) for s in SEV)],
            ["Open Dependabot alerts", num(t["alerts_open"])],
            ["Direct dependencies a major behind", num(t["major_behind"])],
            ["Libyears behind (direct deps)", num(t["libyears"], 1)],
            ["Deprecated direct dependencies", num(t["deprecated_direct"])],
            ["Package names installed at more than one version (summed per lockfile)", num(t["duplicate_names"])],
            ["package.json overrides", num(t["overrides"])],
            ["Repos still using legacy-peer-deps", num(t["legacy_peer_deps_repos"])],
            ["Dependency-related PRs merged in the window (title/branch)", num(t["dep_prs"])],
            ["Merged PRs that touched package-lock.json", num(t.get("lockfile_prs"))],
        ]),
        "",
    ]
    for name in chart_names:
        lines += [f"![{name}](charts/{name})", ""]

    lines += ["## Vulnerabilities", "",
              "npm audit counts vulnerable packages in the lockfile. Dependabot counts GitHub advisories "
              "currently open; a package can carry several advisories, so the two numbers differ.", ""]
    lines.append(table(
        ["Repo", "Crit", "High", "Mod", "Low", "Prod high+", "Fix: compatible / major / none", "Alerts open",
         "Alert age d (med/max)", "Fixed 365d", "Days to fix"],
        [[r["name"], r["vulns"].get("critical", 0), r["vulns"].get("high", 0), r["vulns"].get("moderate", 0),
          r["vulns"].get("low", 0), r["vulns_prod"].get("critical", 0) + r["vulns_prod"].get("high", 0),
          f"{r['fix'].get('compatible', 0)} / {r['fix'].get('major', 0)} / {r['fix'].get('none', 0)}",
          (f"{r['alerts_open']}{' (just enabled)' if r['alerts_new'] else ''}"
           if r["alerts_status"] == "ok" else "alerts disabled"),
          f"{num(r['alerts_age_median'], 0)}/{num(r['alerts_age_max'], 0)}", r["alerts_fixed_365d"],
          num(r["alerts_mttr_days"], 1)] for r in repos]))
    new = [r["name"] for r in repos if r["alerts_new"]]
    if new:
        lines += ["", "Dependabot alerts were only just enabled on " + ", ".join(new) +
                  ", so their open counts may still be filling in and they have no fix history yet."]

    lines += ["", "## Freshness", "",
              "Direct dependencies only, resolved version vs the registry `latest` dist-tag. "
              "Libyears is how long the installed version has been superseded.", ""]
    lines.append(table(
        ["Repo", "Current", "Patch", "Minor", "Major", "Libyears", "Deprecated"],
        [[r["name"], r["behind"].get("current", 0), r["behind"].get("patch", 0), r["behind"].get("minor", 0),
          r["behind"].get("major", 0), num(r["libyears"], 1), ", ".join(r["deprecated"]) or "—"] for r in repos]))

    spread = summary["internal_spread"]
    if spread:
        lines += ["", "## Internal package version spread", "",
                  "The same internal package resolved to different versions across these repos.", ""]
        lines.append(table(
            ["Package", "Repos", "Versions in use"],
            [[dep, info["repos"], ", ".join(info["versions"])] for dep, info in sorted(spread.items())]))

    lines += ["", "## Lockfile shape", ""]
    lines.append(table(
        ["Repo", "Packages", "Installed", "Names with >1 version", "Overrides", "SBOM packages"],
        [[r["name"], ", ".join(r["packages"]), num(r["installed"]), num(r["duplicate_names"]), num(r["overrides"]),
          num(r["sbom_packages"])] for r in repos]))

    lines += ["", "## legacy-peer-deps", ""]
    lines.append(table(
        ["Repo", "Active", "Since", "Removed", "Where"],
        [[r["name"], "yes" if r["legacy_peer_deps"] else "no", (r["legacy_since"] or "")[:10],
          (r["legacy_removed"] or "")[:10], "; ".join(r["legacy_locations"] or [])] for r in repos]))

    lines += ["", "## Dependency maintenance effort", "",
              "Two views of the last year of merged PRs. \"Dep PRs\" match a dependency-style title or branch. "
              "\"Lockfile PRs\" are merge commits on the integration branch that changed a package-lock.json, "
              "which also catches dependency changes inside feature PRs. Self-version bumps are excluded "
              "from both.", ""]
    lines.append(table(
        ["Repo", "Merged PRs", "Dep PRs", "Lockfile PRs", "Lockfile share", "Lockfile PRs without dep title",
         "Lockfile lines changed", "By Dependabot", "Median hours open (dep)", "Open dep PRs",
         "Dependabot config"],
        [[r["name"], num(r["merged_total"]), r["dep_prs"], r["lockfile_prs"], r["lockfile_share"],
          r["lockfile_untitled"], num(r["lockfile_lines"]), r["dep_pr_by_bot"], num(r["dep_pr_hours"], 1),
          r["open_dep_prs"], "yes" if r["dependabot_config"] else "no"] for r in repos]))

    lines += ["", "## CI health and install time", "",
              f"Pass rate is on the integration branch over the last {meta['settings']['ci_days']} days. "
              "Install and audit seconds are median step durations from the last "
              f"{meta['settings']['ci_sample_runs']} successful Dependency Check runs (all branches), or from "
              "build/test workflows where a repo has no Dependency Check. Nothing was installed locally.", ""]
    lines.append(table(
        ["Repo", "Branch pass rate", "Branch runs", "Dependency-check pass rate", "Install s (total)",
         "Install s backend", "Install s frontend", "Audit s"],
        [[r["name"], r["ci_pass_rate"], r["ci_runs"], (r["dep_check"] or {}).get("pass_rate"),
          num(r["install_seconds"], 1), num(r["install_backend"], 1), num(r["install_frontend"], 1),
          num(r["audit_seconds"], 1)] for r in repos]))
    truncated = [r["name"] for r in repos if r["ci_truncated"]]
    if truncated:
        lines += ["", "These repos had more than 1000 integration-branch or Dependency Check runs in the window, so "
                  "those stats cover the most recent 1000: " + ", ".join(truncated) + "."]

    accounts = summary.get("aws_accounts") or {}
    account_text = ", ".join(
        f"{label} ({s.get('profile')}/{s.get('region')})" if s.get("status") == "ok" else f"{label} (unavailable)"
        for label, s in accounts.items()) or f"{meta['settings']['aws_profile']}/{meta['settings']['aws_region']}"
    lines += ["", "## Deployed size and cold start", "",
              f"Lambda code size and CloudWatch `Init Duration` over the last "
              f"{meta['settings']['cold_start_days']} days. Accounts: {account_text}. "
              "node_modules is the existing local install, not a clean one.", ""]
    if not any("prod" in label.lower() and s.get("status") == "ok" for label, s in accounts.items()):
        lines += ["Prod was not collected: no prod AWS profile is configured. Cold starts and code size here "
                  "are from the dev account only, so treat them as indicative.", ""]
    cold_rows = []
    for r in repos:
        for fn in r["cold_starts"]:
            c = fn["cold_start"]
            cold_rows.append([fn["name"], fn.get("account", "—"), mb(fn["code_size"]), num(c.get("invocations")),
                              f"{(c.get('cold_start_rate') or 0) * 100:.1f}%", num(c.get("init_p50"), 0),
                              num(c.get("init_p95"), 0), num(c.get("init_max"), 0)])
    lines.append(table(["Repo", "Main Lambda", "Lambda MB", "Functions", "Local node_modules MB"],
                       [[r["name"], r["lambda_name"], mb(r["lambda_bytes"]) if r["lambda_bytes"] else "—",
                         r["lambda_count"] or "—",
                         mb((r["node_modules_kib"] or 0) * 1024) if r["node_modules_kib"] else "—"] for r in repos]))
    if cold_rows:
        lines += ["", table(["Function", "Account", "Code MB", "Invocations", "Cold start %", "Init p50 ms",
                             "Init p95 ms", "Init max ms"], cold_rows)]

    failed = [(r["name"], k, v) for r in repos for k, v in r["failures"].items()]
    if failed:
        lines += ["", "## Gaps", "", table(["Repo", "Collector", "Reason"], failed)]

    tasks = [t for t in summary["timings"].get("tasks", []) if t.get("repo") != "*"]
    if tasks:
        slow = sorted(tasks, key=lambda t: -t["seconds"])[:10]
        by_collector = defaultdict(list)
        for task in tasks:
            by_collector[task["collector"]].append(task["seconds"])
        lines += ["", "## Collection timings", "",
                  f"Wall clock {summary['timings'].get('total_seconds')}s with "
                  f"{summary['timings'].get('workers')} workers.", "",
                  table(["Collector", "Median s", "Max s"],
                        [[c, median(v), max(v)] for c, v in sorted(by_collector.items(), key=lambda kv: -max(kv[1]))]),
                  "", "Slowest individual tasks:", "",
                  table(["Repo", "Collector", "Seconds", "Status"],
                        [[t["repo"], t["collector"], t["seconds"], t["status"]] for t in slow])]

    lines += ["", "## Re-measure after the rollout", "",
              "- Open Dependabot alerts, and median age of the ones still open.",
              "- Days from alert opened to fixed.",
              "- Vulnerable packages at high and critical, split into production and dev.",
              "- Direct dependencies a major behind, and total libyears.",
              "- Share of dependency PRs opened by Dependabot, and median hours to merge.",
              "- Repos still carrying legacy-peer-deps.",
              "- Duplicate package versions in the lockfile.",
              "- Install-step seconds and deployed Lambda size, to catch installs or bundles growing.",
              ""]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date")
    args = parser.parse_args()
    results = SKILL_ROOT / "results"
    date = args.date or sorted(p.name for p in results.iterdir() if p.is_dir() and p.name[:4].isdigit())[-1]
    run_dir = results / date
    summary = build(run_dir)
    write_json(run_dir / "summary.json", summary)
    names = charts(summary, run_dir / "charts")
    (run_dir / "report.md").write_text(markdown(summary, names))
    print(f"[report] {run_dir / 'report.md'} ({len(names)} charts)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
