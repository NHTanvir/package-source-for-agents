"""Parse "zod", "zod@3.22.0", "@scope/pkg@1", "pypi:flask@3.0.0", "crates:serde", "gh:owner/repo@ref"."""

from __future__ import annotations

import re
from dataclasses import dataclass

ECOSYSTEMS = {"npm", "pypi", "crates", "gh"}


class SpecError(ValueError):
    """The package spec cannot be read."""


@dataclass(frozen=True)
class Spec:
    eco: str
    name: str
    version: str | None = None

    def __str__(self) -> str:
        prefix = "" if self.eco == "npm" else f"{self.eco}:"
        return f"{prefix}{self.name}" + (f"@{self.version}" if self.version else "")


NAME = {
    "npm": re.compile(r"^(?:@[a-z0-9~][a-z0-9._~-]*/)?[a-z0-9~][a-z0-9._~-]*$"),
    "pypi": re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$"),
    "crates": re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_-]*$"),
    "gh": re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"),
}


def parse(text: str) -> Spec:
    raw = text.strip()
    eco = "npm"
    m = re.match(r"^(npm|pypi|crates|gh):(.+)$", raw)
    if m:
        eco, raw = m.group(1), m.group(2)
    version: str | None = None
    at = raw.rfind("@")
    if at > 0:
        raw, version = raw[:at], raw[at + 1 :] or None
    if not NAME[eco].match(raw):
        raise SpecError(f"'{text}' is not a valid {eco} package name")
    if version is not None and not re.match(r"^[A-Za-z0-9][A-Za-z0-9._+/-]*$", version):
        raise SpecError(f"'{version}' is not a valid version or ref")
    return Spec(eco, raw.lower() if eco in {"pypi"} else raw, version)
