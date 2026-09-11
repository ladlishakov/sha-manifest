from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import ManifestError, build_entries, parse_manifest, verify_manifest, write_manifest


def _build(args: argparse.Namespace) -> int:
    entries = build_entries(args.root, args.exclude, args.out)
    output = write_manifest(entries, args.out)
    if not args.quiet:
        print(f"wrote {len(entries)} entries to {output}")
    return 0


def _verify(args: argparse.Namespace) -> int:
    manifest = Path(args.manifest)
    try:
        entries = parse_manifest(manifest.read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"error: cannot read {manifest}: {exc}", file=sys.stderr)
        return 2
    result = verify_manifest(args.root, entries)
    if args.json:
        payload = {
            "ok": result.ok,
            "checked": result.checked,
            "missing": list(result.missing),
            "mismatched": list(result.mismatched),
        }
        print(json.dumps(payload, indent=2))
    elif result.ok:
        print(f"ok: {result.checked} files verified")
    else:
        for path in result.missing:
            print(f"missing: {path}", file=sys.stderr)
        for path in result.mismatched:
            print(f"mismatch: {path}", file=sys.stderr)
    return 0 if result.ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="manifest-tool", description="Build and verify SHA-256 manifests.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build = subparsers.add_parser("build", help="write a manifest for a directory")
    build.add_argument("root", help="directory to hash")
    build.add_argument("-o", "--out", default="manifest.txt", help="manifest path (default: manifest.txt)")
    build.add_argument("--exclude", action="append", default=[], metavar="GLOB", help="skip matching relative paths")
    build.add_argument("-q", "--quiet", action="store_true", help="suppress the summary line")
    build.set_defaults(func=_build)

    verify = subparsers.add_parser("verify", help="check files against a manifest")
    verify.add_argument("manifest", help="manifest file to read")
    verify.add_argument("--root", default=".", help="directory containing the listed files")
    verify.add_argument("--json", action="store_true", help="emit machine-readable results")
    verify.set_defaults(func=_verify)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ManifestError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
