"""~/.cache/pkgsrc/<eco>/<name>/<version>/ with a metadata file; list, remove, prune."""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .extract import make_read_only, make_writable
from .spec import Spec

META = ".pkgsrc-meta.json"


def root() -> Path:
    return Path(
        os.environ.get("PKGSRC_CACHE")
        or (Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "pkgsrc")
    )


def safe_name(name: str) -> str:
    return name.replace("/", "__")


def dir_for(spec: Spec) -> Path:
    assert spec.version
    return root() / spec.eco / safe_name(spec.name) / spec.version.replace("/", "_")


def meta(path: Path) -> dict[str, object]:
    try:
        return json.loads((path / META).read_text(encoding="utf-8"))  # type: ignore[no-any-return]
    except (OSError, ValueError):
        return {}


def write_meta(
    path: Path, spec: Spec, url: str, hash_: str, findings: list[dict[str, object]], subdir: str | None = None
) -> None:
    make_writable(path)
    (path / META).write_text(
        json.dumps(
            {
                "spec": str(spec),
                "eco": spec.eco,
                "name": spec.name,
                "version": spec.version,
                "artifactUrl": url,
                "hash": hash_,
                "subdir": subdir,
                "fetchedAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "scan": {"findings": findings},
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    make_read_only(path)


@dataclass
class Cached:
    spec: Spec
    path: Path
    findings: int


def entries() -> list[Cached]:
    out: list[Cached] = []
    base = root()
    if not base.is_dir():
        return out
    for m in sorted(base.glob(f"*/*/*/{META}")):
        d = json.loads(m.read_text(encoding="utf-8"))
        out.append(
            Cached(
                Spec(d["eco"], d["name"], d["version"]), m.parent, len(d.get("scan", {}).get("findings", []))
            )
        )
    return out


def remove(path: Path) -> None:
    if not str(path.resolve()).startswith(str(root().resolve())):
        raise ValueError("refusing to delete outside the cache")
    make_writable(path)
    shutil.rmtree(path)
    for parent in (path.parent, path.parent.parent):
        try:
            parent.rmdir()
        except OSError:
            break


def prune_not_in_lock(locked: dict[tuple[str, str], str]) -> list[Cached]:
    gone = []
    for e in entries():
        if e.spec.eco != "gh" and locked.get((e.spec.eco, e.spec.name)) != e.spec.version:
            remove(e.path)
            gone.append(e)
    return gone


def materialise(path: Path, dest_root: Path, spec: Spec) -> Path:
    dest = dest_root / ".pkgsrc" / spec.eco / safe_name(spec.name) / (spec.version or "").replace("/", "_")
    if dest.exists():
        make_writable(dest)
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(path, dest, symlinks=True)
    make_read_only(dest)
    ignore = dest_root / ".gitignore"
    text = ignore.read_text(encoding="utf-8") if ignore.exists() else ""
    if ".pkgsrc/" not in text.split():
        ignore.write_text(
            text + ("" if not text or text.endswith("\n") else "\n") + ".pkgsrc/\n", encoding="utf-8"
        )
    return dest
