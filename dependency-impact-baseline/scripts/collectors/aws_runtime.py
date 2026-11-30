"""Deployed footprint and runtime: Lambda code size, cold starts (CloudWatch Logs Insights), build artifact sizes in S3.

Lambda data is collected per entry in settings.aws_accounts (label/profile/region); S3 artifacts come
from the default profile, where the shared build bucket lives.
"""

from __future__ import annotations

import threading
import time

from lib.common import Ctx, Repo, Unavailable, aws_json, semver_key

_inventory_lock = threading.Lock()
COLD_START_QUERY = (
    'filter @type = "REPORT" | stats count(*) as invocations, count(@initDuration) as cold_starts, '
    "pct(@initDuration, 50) as init_p50, pct(@initDuration, 95) as init_p95, max(@initDuration) as init_max, "
    "pct(@duration, 50) as duration_p50, max(@maxMemoryUsed) as max_memory_used"
)


def accounts(ctx: Ctx) -> list[dict]:
    return ctx.settings.get("aws_accounts") or [
        {"label": "default", "profile": ctx.settings["aws_profile"], "region": ctx.settings["aws_region"]}]


def _inventory(ctx: Ctx, account: dict) -> list[dict]:
    key = f"lambdas:{account['label']}"
    with _inventory_lock:
        if key not in ctx.shared:
            try:
                ctx.shared[key] = aws_json([
                    "lambda", "list-functions", "--query",
                    "Functions[].{name:FunctionName,code_size:CodeSize,runtime:Runtime,memory:MemorySize,"
                    "timeout:Timeout,arch:Architectures,last_modified:LastModified,layers:Layers}"],
                    ctx, timeout=300, account=account)
            except Unavailable as err:
                ctx.shared[key] = err
        found = ctx.shared[key]
    if isinstance(found, Unavailable):
        raise found
    return found


def _match(repo: Repo, inventory: list[dict]) -> list[dict]:
    if repo.lambdas is not None:
        return [f for f in inventory if f["name"] in repo.lambdas]
    for base in dict.fromkeys([repo.name, repo.name.removeprefix("cds-")]):
        found = [f for f in inventory if f["name"] == base or f["name"].startswith(f"{base}-")]
        if found:
            return found
    return []


def _cold_start(fn: str, ctx: Ctx, account: dict) -> dict:
    end = int(time.time())
    start = end - ctx.settings["cold_start_days"] * 86400
    try:
        query = aws_json(["logs", "start-query", "--log-group-name", f"/aws/lambda/{fn}", "--start-time", str(start),
                          "--end-time", str(end), "--query-string", COLD_START_QUERY], ctx, account=account)
    except Unavailable as err:
        return {"status": "unavailable", "reason": str(err)}
    for _ in range(90):
        res = aws_json(["logs", "get-query-results", "--query-id", query["queryId"]], ctx, account=account)
        if res["status"] in ("Complete", "Failed", "Cancelled", "Timeout"):
            break
        time.sleep(2)
    if res["status"] != "Complete":
        return {"status": "unavailable", "reason": f"query {res['status']}"}
    row = {c["field"]: c["value"] for c in (res.get("results") or [[]])[0]}
    num = {k: round(float(v), 1) for k, v in row.items() if v not in (None, "")}
    stats = res.get("statistics", {})
    return {**num, "days": ctx.settings["cold_start_days"],
            "cold_start_rate": round(num["cold_starts"] / num["invocations"], 4) if num.get("invocations") else None,
            "bytes_scanned": stats.get("bytesScanned")}


def _artifact(repo: Repo, kind: str, ctx: Ctx) -> dict | None:
    branch = repo.ref.split("/", 1)[1]
    bucket = ctx.settings["artifact_bucket"]
    prefix = f"v2/{branch}/{repo.name}/{kind}/"
    listing = aws_json(["s3api", "list-objects-v2", "--bucket", bucket, "--prefix", prefix, "--delimiter", "/"], ctx)
    versions = [p["Prefix"][len(prefix):].rstrip("/") for p in (listing or {}).get("CommonPrefixes", [])]
    if not versions:
        return None
    latest = max(versions, key=semver_key)
    objects = aws_json(["s3api", "list-objects-v2", "--bucket", bucket, "--prefix", f"{prefix}{latest}/"], ctx)
    zips = [o for o in (objects or {}).get("Contents", []) if o["Key"].endswith(".zip")]
    if not zips:
        return {"version": latest, "status": "no zip"}
    newest = max(zips, key=lambda o: o["LastModified"])
    return {"version": latest, "key": newest["Key"], "bytes": newest["Size"], "last_modified": newest["LastModified"],
            "versions_stored": len(versions)}


def collect(repo: Repo, ctx: Ctx) -> dict:
    functions, account_status = [], {}
    for account in accounts(ctx):
        try:
            inventory = _inventory(ctx, account)
        except Unavailable as err:
            account_status[account["label"]] = {"status": "unavailable", "reason": str(err)}
            continue
        account_status[account["label"]] = {"status": "ok", "profile": account["profile"],
                                            "region": account["region"]}
        for fn in _match(repo, inventory):
            layers = fn.get("layers") or []
            functions.append({
                "account": account["label"], "name": fn["name"], "code_size": fn["code_size"],
                "runtime": fn["runtime"], "memory": fn["memory"], "timeout": fn["timeout"],
                "arch": (fn.get("arch") or [None])[0], "last_modified": fn["last_modified"],
                "layers": len(layers), "layers_code_size": sum(l.get("CodeSize", 0) for l in layers),
                "cold_start": _cold_start(fn["name"], ctx, account),
            })
    artifacts = {}
    for kind in ("backend", "frontend"):
        try:
            found = _artifact(repo, kind, ctx)
        except Unavailable as err:
            found = {"status": "unavailable", "reason": str(err)}
        if found:
            artifacts[kind] = found
    return {"accounts": account_status, "lambdas": functions, "artifacts": artifacts}
