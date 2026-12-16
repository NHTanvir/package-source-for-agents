from __future__ import annotations

import os

from ..spec import Spec
from . import Artifact


def resolve(spec: Spec) -> Artifact:
    base = os.environ.get("PKGSRC_GITHUB_CODELOAD", "https://codeload.github.com").rstrip("/")
    ref = spec.version or "HEAD"
    return Artifact(Spec("gh", spec.name, ref), f"{base}/{spec.name}/tar.gz/{ref}", "tar", "")


def verify(data: bytes, expected: str) -> None:
    """codeload tarballs carry no published hash; the extraction checks and the scan still apply."""
