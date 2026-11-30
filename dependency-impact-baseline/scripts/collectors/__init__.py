from . import aws_runtime, ci, github_security, legacy_peer_deps, manifest, node_modules_local, outdated, pr_history, \
    repo_meta, vulns

COLLECTORS = {
    "repo_meta": repo_meta,
    "manifest": manifest,
    "legacy_peer_deps": legacy_peer_deps,
    "vulns": vulns,
    "outdated": outdated,
    "github_security": github_security,
    "pr_history": pr_history,
    "ci": ci,
    "aws_runtime": aws_runtime,
    "node_modules_local": node_modules_local,
}
