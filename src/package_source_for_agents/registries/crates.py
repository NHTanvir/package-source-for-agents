from __future__ import annotations

import hashlib
import json
import os

from .. import http
from ..spec import Spec
from . import Artifact, HashMismatch, NotFound


def index_path(name: str) -> str:
    n = name.lower()
    if len(n) == 1:
        return f"1/{n}"
    if len(n) == 2:
        return f"2/{n}"
    if len(n) == 3:
        return f"3/{n[0]}/{n}"
    return f"{n[:2]}/{n[2:4]}/{n}"


def key(v: str) -> tuple[tuple[int, ...], bool, str]:
    core, _, pre = v.partition("-")
    return tuple(int(x) if x.isdigit() else 0 for x in core.split(".")), pre == "", pre


def resolve(spec: Spec) -> Artifact:
    index = os.environ.get("PKGSRC_CRATES_INDEX", "https://index.crates.io").rstrip("/")
    try:
        lines = http.get(f"{index}/{index_path(spec.name)}", 5 * 1024 * 1024).decode().splitlines()
    except http.FetchError as exc:
        if "HTTP 404" in str(exc):
            raise NotFound(f"crate {spec.name} does not exist") from exc
        raise
    versions = [json.loads(x) for x in lines if x.strip()]
    if spec.version:
        pick = next((v for v in versions if v["vers"] == spec.version), None)
    else:
        pick = max((v for v in versions if not v.get("yanked")), key=lambda v: key(v["vers"]), default=None)
    if not pick:
        raise NotFound(f"crate {spec.name} has no version {spec.version or '(non-yanked)'}")
    dl = os.environ.get("PKGSRC_CRATES_DL", "https://static.crates.io/crates").rstrip("/")
    return Artifact(
        Spec("crates", spec.name, pick["vers"]),
        f"{dl}/{spec.name}/{spec.name}-{pick['vers']}.crate",
        "tar",
        pick["cksum"],
    )


def verify(data: bytes, expected: str) -> None:
    got = hashlib.sha256(data).hexdigest()
    if got != expected:
        raise HashMismatch(f"crate checksum does not match the sparse index (expected {expected}, got {got})")
