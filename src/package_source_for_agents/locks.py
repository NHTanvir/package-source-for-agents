"""Resolve versions from the lockfiles in a project."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from .spec import Spec

Locked = dict[tuple[str, str], str]


def norm_py(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _npm(root: Path, out: Locked) -> None:
    f = root / "package-lock.json"
    if not f.is_file():
        return
    data = json.loads(f.read_text(encoding="utf-8"))
    for path, info in (data.get("packages") or {}).items():
        if path.startswith("node_modules/") and "version" in info and not info.get("link"):
            out[("npm", path.rsplit("node_modules/", 1)[1])] = info["version"]
    for name, info in (data.get("dependencies") or {}).items():
        out.setdefault(("npm", name), info.get("version", ""))


def _pnpm_yarn(root: Path, out: Locked) -> None:
    f = root / "pnpm-lock.yaml"
    if f.is_file():
        for m in re.finditer(
            r"^\s{2,4}'?/?((?:@[^/@\s]+/)?[^@\s'/]+)@(\d[^\s(:'\"]*)", f.read_text(encoding="utf-8"), re.M
        ):
            out.setdefault(("npm", m.group(1)), m.group(2))
    y = root / "yarn.lock"
    if y.is_file():
        for m in re.finditer(
            r'^"?((?:@[^/@\s]+/)?[^@\s"]+)@[^\n]*:\n(?:\s+.*\n)*?\s+version "?([^"\n]+)"?',
            y.read_text(encoding="utf-8"),
            re.M,
        ):
            out.setdefault(("npm", m.group(1)), m.group(2))


def _toml_packages(file: Path, eco: str, out: Locked, norm: bool) -> None:
    if not file.is_file():
        return
    data = tomllib.loads(file.read_text(encoding="utf-8"))
    for p in data.get("package", []):
        if "name" in p and "version" in p:
            out[(eco, norm_py(p["name"]) if norm else p["name"])] = p["version"]


def _requirements(root: Path, out: Locked) -> None:
    for f in root.glob("requirements*.txt"):
        for line in f.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?\s*==\s*([A-Za-z0-9._+!-]+)", line)
            if m:
                out.setdefault(("pypi", norm_py(m.group(1))), m.group(2))


def locked_versions(root: Path) -> Locked:
    out: Locked = {}
    _npm(root, out)
    _pnpm_yarn(root, out)
    _toml_packages(root / "uv.lock", "pypi", out, True)
    _toml_packages(root / "poetry.lock", "pypi", out, True)
    _toml_packages(root / "Cargo.lock", "crates", out, False)
    _requirements(root, out)
    return out


def resolve(root: Path, spec: Spec) -> Spec:
    """Fill in the version from the lockfile when the spec has none. Latest is used only when nothing is locked."""
    if spec.version or spec.eco == "gh":
        return spec
    key = norm_py(spec.name) if spec.eco == "pypi" else spec.name
    version = locked_versions(root).get((spec.eco, key))
    return Spec(spec.eco, spec.name, version) if version else spec
