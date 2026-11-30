"""Repo-level facts at the snapshot ref: Node version, Dependabot config, workflows."""

from __future__ import annotations

from lib.common import Ctx, Repo, git, git_show


def collect(repo: Repo, ctx: Ctx) -> dict:
    commit_date = git(repo, "log", "-1", "--format=%cI", repo.ref).strip()
    tree = git(repo, "ls-tree", "-r", "--name-only", repo.ref, "--", ".github", ".nvmrc", ".node-version").split()
    workflows = sorted(p.split("/")[-1] for p in tree if p.startswith(".github/workflows/"))
    dependabot = git_show(repo, ".github/dependabot.yml") or git_show(repo, ".github/dependabot.yaml")
    return {
        "ref": repo.ref,
        "sha": repo.sha,
        "commit_date": commit_date,
        "packages": repo.packages,
        "nvmrc": (git_show(repo, ".nvmrc") or git_show(repo, ".node-version") or "").strip() or None,
        "dependabot_config": dependabot is not None,
        "dependabot_cooldown": bool(dependabot and "cooldown" in dependabot),
        "dependabot_groups": bool(dependabot and "groups:" in dependabot),
        "auto_merge_workflow": any("dependabot" in w for w in workflows),
        "codeowners": ".github/CODEOWNERS" in tree,
        "workflows": workflows,
    }
