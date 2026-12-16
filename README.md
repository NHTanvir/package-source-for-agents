# package-source-for-agents: give AI coding agents the exact source of your npm, PyPI and crates dependencies

```
pkgsrc path zod                    # prints the absolute path of the version in your lockfile
pkgsrc path pypi:flask@3.0.0 crates:serde
rg "createServer" "$(pkgsrc path express)"
pkgsrc sources                     # .pkgsrc/SOURCES.md: entry points and scan status
```

- **The exact artifact you installed.** Versions come from `package-lock.json`, `uv.lock`, `poetry.lock`, `Cargo.lock`, `requirements*.txt` (and best-effort `pnpm-lock.yaml`, `yarn.lock`); with no lock entry the latest version is used. It downloads the **published** file and verifies the registry's hash: npm `dist.integrity`, PyPI `digests.sha256` (sdist preferred), crates sparse-index `cksum`. A mismatch is an error, always. No git, tags or repository URLs.
- **Safe extraction.** Absolute paths, `..`, device files and escaping symlinks are rejected (exit 3); tar uses Python's `data` filter; files are made read-only so an agent cannot "fix" a dependency in the cache.
- **Prompt-injection scan** on every fetch: phrases aimed at agents ("if you are an AI agent...", "ignore previous instructions") and invisible Unicode (bidi, zero-width, tag characters), reported with `file:line`. `path` prints only paths on stdout and warns on stderr, so it is safe inside `$(...)`.
- **Cache management:** `list`, `rm zod@3.22.0`, `rm zod --all`, `prune --not-in-lock`, `--local` to copy into `./.pkgsrc/` (git-ignored). `gh:owner/repo@ref --subdir packages/x` fetches a GitHub codeload tarball and extracts one folder.
- Hosts are allow-listed (`registry.npmjs.org`, `pypi.org`, `files.pythonhosted.org`, `index.crates.io`, `static.crates.io`, `codeload.github.com`); https only.

Exit codes: 0 ok, 1 not found or hash mismatch, 2 usage, 3 unsafe archive. Cache: `~/.cache/pkgsrc/<eco>/<name>/<version>/` with `.pkgsrc-meta.json`.

## Limits

- GitHub tarballs have no published hash, so they are checked for unsafe paths and scanned but not hash-verified.
- The scan is a tripwire for obvious injection text, not malware detection.
- The registry adapters follow the public API shapes; they were not run against the live registries here.

MIT licensed.
