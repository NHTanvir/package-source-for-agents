from __future__ import annotations

import hashlib
import os

from .. import http
from ..spec import Spec
from . import Artifact, HashMismatch, NotFound


def base() -> str:
    return os.environ.get("PKGSRC_PYPI_URL", "https://pypi.org").rstrip("/")


def resolve(spec: Spec) -> Artifact:
    try:
        meta = http.get_json(
            f"{base()}/pypi/{spec.name}/{spec.version}/json"
            if spec.version
            else f"{base()}/pypi/{spec.name}/json"
        )
    except http.FetchError as exc:
        if "HTTP 404" in str(exc):
            raise NotFound(
                f"PyPI package {spec.name}{'==' + spec.version if spec.version else ''} does not exist"
            ) from exc
        raise
    version = meta["info"]["version"]
    files = meta.get("urls") or []
    pick = next((f for f in files if f["packagetype"] == "sdist"), None) or next(
        (f for f in files if f["packagetype"] == "bdist_wheel"), None
    )
    if pick is None:
        raise NotFound(f"PyPI {spec.name} {version} has no downloadable sdist or wheel")
    return Artifact(
        Spec("pypi", spec.name, version),
        pick["url"],
        "zip" if pick["filename"].endswith((".whl", ".zip")) else "tar",
        pick["digests"]["sha256"],
    )


def verify(data: bytes, expected: str) -> None:
    got = hashlib.sha256(data).hexdigest()
    if got != expected:
        raise HashMismatch(f"PyPI file sha256 does not match the registry (expected {expected}, got {got})")
