"""Safe extraction. Absolute paths, '..', device files and escaping links are rejected; results are read-only."""

from __future__ import annotations

import io
import os
import shutil
import stat
import tarfile
import tempfile
import zipfile
from pathlib import Path, PurePosixPath


class UnsafeArchive(Exception):
    """The archive tries to write outside its folder or contains something that is not a plain file."""


def _bad(name: str) -> bool:
    p = PurePosixPath(name.replace("\\", "/"))
    return p.is_absolute() or ".." in p.parts or (len(name) > 1 and name[1] == ":")


def _check_tar(tar: tarfile.TarFile) -> None:
    for m in tar.getmembers():
        if _bad(m.name):
            raise UnsafeArchive(f"unsafe path in archive: {m.name}")
        if m.isdev() or m.isfifo():
            raise UnsafeArchive(f"device or fifo in archive: {m.name}")
        if m.issym() or m.islnk():
            target = PurePosixPath(m.linkname)
            base = PurePosixPath(m.name).parent
            resolved = (
                PurePosixPath(os.path.normpath(str(base / target))) if not target.is_absolute() else target
            )
            if target.is_absolute() or str(resolved).startswith(".."):
                raise UnsafeArchive(f"link escapes the archive: {m.name} -> {m.linkname}")


def _strip(tmp: Path, subdir: str | None) -> Path:
    entries = [p for p in tmp.iterdir()]
    root = entries[0] if len(entries) == 1 and entries[0].is_dir() else tmp
    if subdir:
        sub = (root / subdir).resolve()
        if not str(sub).startswith(str(root.resolve())) or not sub.is_dir():
            raise UnsafeArchive(f"subdirectory '{subdir}' is not inside the archive")
        return sub
    return root


def extract(data: bytes, kind: str, dest: Path, subdir: str | None = None) -> None:
    """Extract `data` into `dest` (created fresh), dropping a single top-level folder, then make everything read-only."""
    tmp = Path(tempfile.mkdtemp(prefix="pkgsrc-"))
    try:
        if kind == "zip":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for info in z.infolist():
                    if _bad(info.filename):
                        raise UnsafeArchive(f"unsafe path in archive: {info.filename}")
                    mode = (info.external_attr >> 16) & 0o170000
                    if mode and mode not in (stat.S_IFREG, stat.S_IFDIR):
                        raise UnsafeArchive(f"special file in archive: {info.filename}")
                z.extractall(tmp)
        else:
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as tar:
                _check_tar(tar)
                tar.extractall(tmp, filter="data")
        src = _strip(tmp, subdir)
        if dest.exists():
            make_writable(dest)
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dest, symlinks=True)
        make_read_only(dest)
    except (tarfile.TarError, zipfile.BadZipFile) as exc:
        if isinstance(exc, tarfile.FilterError):
            raise UnsafeArchive(str(exc)) from exc
        raise UnsafeArchive(f"cannot read the archive: {exc}") from exc
    finally:
        make_writable(tmp)
        shutil.rmtree(tmp, ignore_errors=True)


def make_read_only(path: Path) -> None:
    for root, dirs, files in os.walk(path):
        for f in files:
            p = Path(root, f)
            if not p.is_symlink():
                p.chmod(0o444)
        for d in dirs:
            if not Path(root, d).is_symlink():
                Path(root, d).chmod(0o555)
    path.chmod(0o555)


def make_writable(path: Path) -> None:
    if not path.exists():
        return
    for root, dirs, files in os.walk(path):
        Path(root).chmod(0o755)
        for f in files:
            if not Path(root, f).is_symlink():
                Path(root, f).chmod(0o644)
        for d in dirs:
            if not Path(root, d).is_symlink():
                Path(root, d).chmod(0o755)
