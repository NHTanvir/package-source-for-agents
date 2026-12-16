"""Download, verify, extract, scan and cache one package."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from . import cache, http
from .extract import extract
from .registries import Artifact, crates, github, npm, pypi
from .scan import scan_dir
from .spec import Spec

ADAPTERS = {"npm": npm, "pypi": pypi, "crates": crates, "gh": github}


def fetch(spec: Spec, subdir: str | None = None) -> tuple[Path, list[dict[str, object]], bool]:
    """Returns (path, scan findings, was_cached). Hash verification is always on."""
    adapter = ADAPTERS[spec.eco]
    art: Artifact = adapter.resolve(spec)
    target = cache.dir_for(art.spec)
    if subdir:
        target = target.parent / f"{target.name}+{subdir.strip('/').replace('/', '_')}"
    if (target / cache.META).exists():
        stored: dict[str, Any] = cache.meta(target).get("scan", {})  # type: ignore[assignment]
        return target, list(stored.get("findings", [])), True
    data = http.get(art.url)
    adapter.verify(data, art.hash)
    extract(data, art.kind, target, subdir)
    findings = [asdict(f) for f in scan_dir(target)]
    cache.write_meta(target, art.spec, art.url, art.hash, findings, subdir)
    return target, findings, False
