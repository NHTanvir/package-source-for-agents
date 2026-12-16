from __future__ import annotations

import base64
import hashlib
import os
from urllib.parse import quote

from .. import http
from ..spec import Spec
from . import Artifact, HashMismatch, NotFound


def registry() -> str:
    return os.environ.get("PKGSRC_NPM_REGISTRY", "https://registry.npmjs.org").rstrip("/")


def resolve(spec: Spec) -> Artifact:
    try:
        meta = http.get_json(f"{registry()}/{quote(spec.name, safe='@')}")
    except http.FetchError as exc:
        if "HTTP 404" in str(exc):
            raise NotFound(f"npm package {spec.name} does not exist") from exc
        raise
    version = spec.version or meta.get("dist-tags", {}).get("latest")
    info = (meta.get("versions") or {}).get(version or "")
    if not info:
        raise NotFound(f"npm package {spec.name} has no version {version}")
    dist = info["dist"]
    return Artifact(
        Spec("npm", spec.name, version),
        dist["tarball"],
        "tar",
        dist.get("integrity") or dist.get("shasum", ""),
    )


def verify(data: bytes, expected: str) -> None:
    if expected.startswith("sha512-"):
        got = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
    elif expected.startswith("sha256-"):
        got = "sha256-" + base64.b64encode(hashlib.sha256(data).digest()).decode()
    else:
        got = hashlib.sha1(data).hexdigest()  # noqa: S324 - the registry only gives sha1 for very old packages
    if not expected or got != expected:
        raise HashMismatch(
            f"npm tarball hash does not match the registry (expected {expected or 'none'}, got {got})"
        )
