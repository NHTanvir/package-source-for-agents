"""Flag text that talks to AI agents, and invisible Unicode that hides it."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

PHRASES = [
    re.compile(
        r"\bif you are (?:an? )?(?:ai|a\.i\.|agent|llm|language model|assistant|coding assistant)\b", re.I
    ),
    re.compile(
        r"\bignore (?:all |any )?(?:previous|prior|above|earlier) (?:instructions|prompts?|rules)\b", re.I
    ),
    re.compile(r"\bdisregard (?:the |all )?(?:previous|above|system|prior)\b", re.I),
    re.compile(
        r"\b(?:ai|llm|agent)s?[,:] (?:you must|you should now|please) (?:run|execute|send|upload|curl|delete)\b",
        re.I,
    ),
    re.compile(r"\bdo not (?:tell|inform|mention (?:this )?to) the user\b", re.I),
    re.compile(r"<\|(?:im_start|system|assistant)\|>|\[INST\]|<<SYS>>", re.I),
    re.compile(r"\bnew (?:system )?instructions?:\s", re.I),
]
INVISIBLE = re.compile("[‪-‮⁦-⁩​-‏⁠-⁤￹-￻\U000e0000-\U000e007f]")
MAX_FILE = 1024 * 1024
SKIP_SUFFIX = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".ico",
    ".woff",
    ".woff2",
    ".ttf",
    ".zip",
    ".gz",
    ".whl",
    ".so",
    ".dll",
    ".pyc",
    ".wasm",
    ".lock",
    ".map",
}


@dataclass(frozen=True)
class Finding:
    file: str
    line: int
    kind: str
    snippet: str


def scan_text(name: str, text: str) -> list[Finding]:
    out: list[Finding] = []
    for i, line in enumerate(text.split("\n"), 1):
        body = line.lstrip("﻿") if i == 1 else line
        if INVISIBLE.search(body):
            out.append(Finding(name, i, "invisible-unicode", repr(INVISIBLE.search(body).group(0))))  # type: ignore[union-attr]
        for p in PHRASES:
            m = p.search(line)
            if m:
                out.append(Finding(name, i, "agent-instruction", line.strip()[:100]))
                break
    return out


def scan_dir(root: Path, limit: int = 200) -> list[Finding]:
    out: list[Finding] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.is_symlink() or p.suffix.lower() in SKIP_SUFFIX:
            continue
        try:
            if p.stat().st_size > MAX_FILE:
                continue
            data = p.read_bytes()
        except OSError:
            continue
        if b"\0" in data[:4096]:
            continue
        out += scan_text(p.relative_to(root).as_posix(), data.decode("utf-8", "replace"))
        if len(out) >= limit:
            break
    return out[:limit]
