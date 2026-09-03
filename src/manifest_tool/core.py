from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatch
from hashlib import sha256
from pathlib import Path
from typing import Iterable, Iterator

CHUNK_SIZE = 1024 * 1024
DEFAULT_EXCLUDES = frozenset({".git", "__pycache__", ".venv", "node_modules", ".mypy_cache"})


@dataclass(frozen=True)
class FileEntry:
    path: str
    digest: str
    size: int = -1


@dataclass(frozen=True)
class VerifyResult:
    checked: int
    missing: tuple[str, ...]
    mismatched: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.missing and not self.mismatched


class ManifestError(ValueError):
    """Raised when a manifest or root directory cannot be processed."""


def sha256_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_excluded(relative: str, parts: tuple[str, ...], patterns: tuple[str, ...]) -> bool:
    if any(part in DEFAULT_EXCLUDES for part in parts):
        return True
    return any(fnmatch(relative, pattern) for pattern in patterns)


def iter_files(root: Path, excludes: Iterable[str] = ()) -> Iterator[tuple[Path, str]]:
    root = Path(root)
    if not root.is_dir():
        raise ManifestError(f"not a directory: {root}")
    patterns = tuple(excludes)
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if _is_excluded(relative, path.relative_to(root).parts, patterns):
            continue
        yield path, relative


def build_entries(root: Path, excludes: Iterable[str] = (), out_path: Path | None = None) -> list[FileEntry]:
    root = Path(root)
    output = Path(out_path).resolve() if out_path is not None else None
    entries: list[FileEntry] = []
    for path, relative in iter_files(root, excludes):
        if output is not None and path.resolve() == output:
            continue
        entries.append(FileEntry(relative, sha256_file(path), path.stat().st_size))
    return entries


def format_manifest(entries: Iterable[FileEntry]) -> str:
    return "".join(f"{entry.digest}  {entry.path}\n" for entry in entries)


def parse_manifest(text: str) -> list[FileEntry]:
    entries: list[FileEntry] = []
    seen: set[str] = set()
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            raise ManifestError(f"line {lineno}: expected '<sha256>  <path>'")
        digest, path = parts[0].strip().lower(), parts[1].strip()
        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise ManifestError(f"line {lineno}: invalid sha256 digest")
        if not path or path.startswith("/"):
            raise ManifestError(f"line {lineno}: invalid relative path")
        if ".." in Path(path).parts:
            raise ManifestError(f"line {lineno}: parent traversal is not allowed")
        if path in seen:
            raise ManifestError(f"line {lineno}: duplicate path {path}")
        seen.add(path)
        entries.append(FileEntry(path, digest))
    return entries


def verify_manifest(root: Path, entries: Iterable[FileEntry]) -> VerifyResult:
    root = Path(root)
    if not root.is_dir():
        raise ManifestError(f"not a directory: {root}")
    missing: list[str] = []
    mismatched: list[str] = []
    checked = 0
    for entry in entries:
        target = root / entry.path
        if not target.is_file():
            missing.append(entry.path)
            continue
        checked += 1
        if sha256_file(target) != entry.digest:
            mismatched.append(entry.path)
    return VerifyResult(checked, tuple(missing), tuple(mismatched))


def write_manifest(entries: Iterable[FileEntry], out_path: Path) -> Path:
    output = Path(out_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(format_manifest(entries), encoding="utf-8")
    return output
