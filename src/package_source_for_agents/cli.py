"""pkgsrc: path, fetch, list, rm, prune, sources, scan."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import cache, sources
from .extract import UnsafeArchive
from .fetch import fetch
from .http import FetchError
from .locks import locked_versions, norm_py, resolve
from .registries import HashMismatch, NotFound
from .scan import scan_dir
from .spec import Spec, SpecError, parse


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pkgsrc", description=__doc__)
    p.add_argument(
        "--cwd", type=Path, default=Path.cwd(), help="project folder for lockfiles (default: current folder)"
    )
    p.add_argument("--json", action="store_true")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("path", "fetch"):
        s = sub.add_parser(
            name, help="fetch if needed; `path` prints one absolute path per spec and nothing else"
        )
        s.add_argument("specs", nargs="+")
        s.add_argument("--local", action="store_true", help="copy into ./.pkgsrc/")
        s.add_argument("--subdir", help="gh: only this folder of the repository")
    sub.add_parser("list", help="every cached version")
    r = sub.add_parser("rm", help="remove one cached version, or --all of a package")
    r.add_argument("spec")
    r.add_argument("--all", action="store_true")
    pr = sub.add_parser("prune", help="drop cached versions the lockfile no longer uses")
    pr.add_argument("--not-in-lock", action="store_true", required=True)
    sub.add_parser("sources", help="write .pkgsrc/SOURCES.md for the locked packages that are cached")
    sc = sub.add_parser("scan", help="scan a spec or a folder for agent instructions and invisible Unicode")
    sc.add_argument("target")
    return p


def err(msg: str) -> None:
    print(msg, file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    cwd = args.cwd.resolve()
    try:
        if args.cmd in {"path", "fetch"}:
            for text in args.specs:
                spec = resolve(cwd, parse(text))
                path, findings, was_cached = fetch(spec, args.subdir)
                shown = path
                if args.local:
                    shown = cache.materialise(path, cwd, Spec(spec.eco, spec.name, path.name))
                if findings:
                    err(f"warning: {spec} has {len(findings)} scan finding(s) (pkgsrc scan {spec})")
                if args.cmd == "path":
                    print(shown)
                else:
                    print(f"{spec} -> {shown}{' (cached)' if was_cached else ''}")
            return 0
        if args.cmd == "list":
            items = cache.entries()
            if args.json:
                print(
                    json.dumps(
                        [
                            {"spec": str(c.spec), "path": str(c.path), "scanFindings": c.findings}
                            for c in items
                        ],
                        indent=2,
                    )
                )
            else:
                for c in items:
                    print(f"{c.spec}  {c.path}{f'  ({c.findings} scan findings)' if c.findings else ''}")
            return 0
        if args.cmd == "rm":
            spec = parse(args.spec)
            hits = [
                c
                for c in cache.entries()
                if c.spec.eco == spec.eco
                and c.spec.name == spec.name
                and (args.all or c.spec.version == spec.version)
            ]
            if not hits or (not args.all and not spec.version):
                err("nothing matched; use name@version, or --all to remove every cached version")
                return 1
            for c in hits:
                cache.remove(c.path)
                print(f"removed {c.spec}")
            return 0
        if args.cmd == "prune":
            gone = cache.prune_not_in_lock(locked_versions(cwd))
            print("\n".join(f"removed {c.spec}" for c in gone) or "nothing to prune")
            return 0
        if args.cmd == "sources":
            locked = locked_versions(cwd)
            items = [
                c
                for c in cache.entries()
                if locked.get((c.spec.eco, norm_py(c.spec.name) if c.spec.eco == "pypi" else c.spec.name))
                == c.spec.version
            ]
            print(sources.write(cwd, items))
            return 0
        target = Path(args.target)
        if target.is_dir():
            found, label = scan_dir(target), str(target)
        else:
            spec = resolve(cwd, parse(args.target))
            path, _, _ = fetch(spec)
            found, label = scan_dir(path), str(spec)
        for f in found:
            print(
                f"{label} {f.file}:{f.line} {f.kind} {f.snippet!r}"
                if not args.json
                else json.dumps(f.__dict__)
            )
        if not found:
            print(f"{label}: no findings")
        return 0
    except SpecError as exc:
        err(f"error: {exc}")
        return 2
    except UnsafeArchive as exc:
        err(f"error: unsafe archive rejected: {exc}")
        return 3
    except (NotFound, HashMismatch, FetchError) as exc:
        err(f"error: {exc}")
        return 1
