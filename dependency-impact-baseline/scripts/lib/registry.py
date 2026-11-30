"""Package release metadata: deps.dev for public packages, the private npm registry for the rest.

Returns {"versions": {version: {"published": iso, "deprecated": bool}}, "latest": version, "source": str}.
Results are cached on disk per run date so re-runs are fast and deterministic within a day.
"""

from __future__ import annotations

import gzip
import json
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .common import Unavailable, semver_key

DEPS_DEV = "https://api.deps.dev/v3/systems/npm/packages/"
_lock = threading.Lock()
_memory: dict[str, dict | None] = {}


def _private_registry() -> tuple[str | None, str | None]:
    npmrc = Path.home() / ".npmrc"
    if not npmrc.exists():
        return None, None
    text = npmrc.read_text()
    reg = re.search(r"^registry\s*=\s*(\S+)", text, re.M)
    if not reg:
        return None, None
    url = reg.group(1).rstrip("/") + "/"
    host_path = re.sub(r"^https?:", "", url)
    token = re.search(rf"^{re.escape(host_path)}:_authToken\s*=\s*(\S+)", text, re.M)
    return url, token.group(1) if token else None


_REGISTRY_URL, _REGISTRY_TOKEN = _private_registry()


def _get(url: str, headers: dict | None = None, timeout: int = 30) -> dict | None:
    req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            return json.loads(body)
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise Unavailable(f"{url}: HTTP {err.code}") from err
    except (urllib.error.URLError, TimeoutError) as err:
        raise Unavailable(f"{url}: {err}") from err


def _from_deps_dev(name: str) -> dict | None:
    data = _get(DEPS_DEV + urllib.parse.quote(name, safe=""))
    if not data:
        return None
    versions = {
        v["versionKey"]["version"]: {"published": v.get("publishedAt"), "deprecated": bool(v.get("isDeprecated"))}
        for v in data.get("versions", [])
    }
    latest = next((v["versionKey"]["version"] for v in data.get("versions", []) if v.get("isDefault")), None)
    return {"versions": versions, "latest": latest, "source": "deps.dev"}


def _from_private(name: str) -> dict | None:
    if not _REGISTRY_URL:
        return None
    headers = {"Authorization": f"Bearer {_REGISTRY_TOKEN}"} if _REGISTRY_TOKEN else {}
    data = _get(_REGISTRY_URL + name.replace("/", "%2f"), headers=headers, timeout=60)
    if not data:
        return None
    times = data.get("time", {})
    versions = {
        ver: {"published": times.get(ver), "deprecated": bool(meta.get("deprecated"))}
        for ver, meta in data.get("versions", {}).items()
    }
    latest = data.get("dist-tags", {}).get("latest") or (max(versions, key=semver_key) if versions else None)
    return {"versions": versions, "latest": latest, "source": "private-registry"}


def package_info(name: str, cache_dir: Path) -> dict | None:
    with _lock:
        if name in _memory:
            return _memory[name]
    cache_file = cache_dir / "registry" / (name.replace("/", "__") + ".json")
    if cache_file.exists():
        info = json.loads(cache_file.read_text())
    else:
        info = _from_deps_dev(name) or _from_private(name)
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(info))
    with _lock:
        _memory[name] = info
    return info
