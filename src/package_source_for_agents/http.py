"""HTTPS only, known hosts only, size-capped, with retries."""

from __future__ import annotations

import gzip
import json
import os
import time
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlsplit

from . import __version__

HOSTS = {
    "registry.npmjs.org",
    "pypi.org",
    "files.pythonhosted.org",
    "index.crates.io",
    "static.crates.io",
    "crates.io",
    "codeload.github.com",
    "github.com",
}
MAX_JSON = 20 * 1024 * 1024
MAX_ARTIFACT = 200 * 1024 * 1024


class FetchError(Exception):
    """A request failed; the message says what to do."""


def check(url: str) -> None:
    parts = urlsplit(url)
    extra = {h for h in os.environ.get("PKGSRC_ALLOW_HOSTS", "").split(",") if h}
    if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in extra):
        raise FetchError(f"refusing {url}: only https is allowed")
    if parts.hostname not in HOSTS | extra:
        raise FetchError(f"refusing {url}: {parts.hostname} is not a known registry host")


def get(url: str, limit: int = MAX_ARTIFACT, retries: int = 2) -> bytes:
    check(url)
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            url, headers={"User-Agent": f"package-source-for-agents/{__version__}", "Accept-Encoding": "gzip"}
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = resp.read(limit + 1)
                if len(body) > limit:
                    raise FetchError(f"{url} is larger than {limit // 1024 // 1024} MB")
                return gzip.decompress(body) if resp.headers.get("Content-Encoding") == "gzip" else body
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 500, 502, 503) and attempt < retries:
                time.sleep(min(float(exc.headers.get("Retry-After", "1") or 1), 10))
                continue
            raise FetchError(f"HTTP {exc.code} for {url}") from exc
        except urllib.error.URLError as exc:
            if attempt < retries:
                time.sleep(1)
                continue
            raise FetchError(f"cannot reach {urlsplit(url).hostname}: {exc.reason}") from exc
    raise FetchError(f"gave up on {url}")


def get_json(url: str) -> Any:
    return json.loads(get(url, MAX_JSON))
