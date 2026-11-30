---
name: dependency-impact-baseline
description: Snapshot dependency health across the Command Cloud repos in the Dependabot rollout and write a baseline report. Use when asked to measure dependency impact, refresh the baseline, or re-measure after the rollout.
---

# Dependency impact baseline

Deterministic collectors snapshot dependency health. This skill runs them, reads the result, and publishes it. Do not reimplement the metrics by hand.

## Layout

- `config/repos.yaml` — repos, groups, and windows (PR history, CI, cold start).
- `scripts/run.py` — collectors. Reads each repo at `origin/develop` (or `origin/HEAD` when there is no develop) with `git show`. Never checks out or edits a repo.
- `scripts/report.py` — `summary.json`, `charts/*.png`, `report.md`.
- `scripts/compare.py` — Markdown delta between two snapshot dates.
- `results/<YYYY-MM-DD>/` — one snapshot per date, kept so later runs can be diffed.
- Python is managed with `uv` (`pyproject.toml`, `uv.lock`). Run everything as `uv run`.

## Collectors

| Name | Source | What it records |
| --- | --- | --- |
| repo_meta | git | SHA, Node version, Dependabot config, workflows |
| manifest | git | lockfile size, duplicate versions, overrides, internal `connex-*` / `@cai/*` versions |
| legacy_peer_deps | git | active `legacy-peer-deps` locations and the commits that added or removed them |
| vulns | `npx nazar-audit` | vulnerable packages by severity, prod vs dev, fix available |
| outdated | deps.dev, private registry fallback | direct deps behind by patch/minor/major, libyears, deprecated |
| github_security | `gh api` | Dependabot alerts (open age, days-to-fix), SBOM package count |
| pr_history | `gh pr list`, git | dependency-titled PRs and lockfile-touching PRs merged in the last year, time-to-merge |
| ci | `gh run list` | pass rates (30 days) and median install / audit / build step seconds from recent green runs |
| aws_runtime | AWS CLI | Lambda code size and 7-day cold-start `Init Duration` per configured account, latest build zip in S3 |
| node_modules_local | local disk | size of the existing `node_modules` (not a clean install) |

## Run

From this skill directory:

```bash
uv sync
uv run python scripts/run.py                  # all repos, all collectors
uv run python scripts/run.py --repos cds-pricing --only vulns,outdated
uv run python scripts/run.py --skip aws_runtime
uv run python scripts/report.py --date 2026-11-30
```

Flags: `--repos a,b`, `--only name,name`, `--skip name`, `--date YYYY-MM-DD`, `--no-fetch`, `--workers N`.

A collector that cannot get its data writes `{"status": "unavailable"}` and the run continues. After the run, read `results/<date>/timings.json` and say which collectors took the longest.

## Publish

1. Read `results/<date>/report.md` and `timings.json`. Summarise the headline numbers and call out gaps (collectors marked unavailable, repos with Dependabot alerts disabled).
2. Show the report before creating anything.
3. Create a Confluence child page of https://command-alkon.atlassian.net/wiki/x/AYDOUQ titled `Measuring the impact - baseline <date>`, using the report tables. Charts are PNGs in `results/<date>/charts/`; attach them if the Confluence tooling allows, otherwise say which files to upload.
4. Do not commit or push any repository.

Partial reruns (`--repos` / `--only` on an existing date) merge into that snapshot: earlier results, metadata and timings are kept, and the rerun is recorded under `reruns` in `run_meta.json`. Use this to retry a single failed collector.

## Re-measure later

Run the same commands on a new date, then:

```bash
uv run python scripts/compare.py 2026-11-30 <new-date>
```

This writes `results/<new-date>/compare-2026-11-30.md`, with totals and per-repo changes marked better or worse. The key metrics are open alerts and their median age, days-to-fix, high/critical vulnerable packages, libyears, major-behind count, Dependabot's share of dependency PRs, repos still on legacy-peer-deps, duplicate package versions, install-step seconds, and deployed Lambda size.

## Known limits

- `gh run list` and GitHub search return at most 1000 results. The CI window is 30 days so busy repos stay under the cap, and PR history is queried month by month.
- Dependency PRs are counted two ways: by title or branch, and by merge commits on the integration branch that changed a `package-lock.json` (from `git log`, no API calls). The lockfile count reads PR numbers from merge commits ("Merge pull request #N") and squash commits ("title (#N)"); direct pushes without a PR number are not counted.
- AWS data comes from `settings.aws_accounts` in `config/repos.yaml`. Only the dev account is configured; add a prod profile there to collect prod cold starts. The report says when prod is missing.
- Lambda names are matched as `<repo>`, `<repo>-*`, then without the `cds-` prefix. Set `lambdas:` on a repo in `repos.yaml` to override.
