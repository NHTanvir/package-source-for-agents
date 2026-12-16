"""Registry adapters: each resolves a spec to one downloadable artifact with the registry's own hash."""

from __future__ import annotations

from dataclasses import dataclass

from ..spec import Spec


class NotFound(Exception):
    """The package or version does not exist."""


class HashMismatch(Exception):
    """The downloaded file does not match the hash the registry published."""


@dataclass(frozen=True)
class Artifact:
    spec: Spec
    url: str
    kind: str  # "tar" or "zip"
    hash: str
