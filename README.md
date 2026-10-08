# sha-manifest

SHA-256 manifests for directory transfers. Build once on the sender, verify on the receiver.

## Quick start

```sh
PYTHONPATH=src python -m manifest_tool build src --out manifest.txt
PYTHONPATH=src python -m manifest_tool verify manifest.txt --root src
```

`build` writes one `<sha256>  <path>` line per regular file. Paths are sorted and relative to the root you pass.

Sample manifest:

```text
6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b  README.md
9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08  src/manifest_tool/core.py
```

## Commands

| Command | What it does |
| --- | --- |
| `build <root>` | Hashes files under `<root>` and writes a manifest. |
| `verify <manifest>` | Re-hashes files and reports missing or changed entries. |

## Flags

| Flag | Command | Meaning |
| --- | --- | --- |
| `-o, --out PATH` | `build` | Manifest output path. Default: `manifest.txt`. |
| `--exclude GLOB` | `build` | Skip relative paths matching a glob. Repeatable. |
| `-q, --quiet` | `build` | Suppress the summary line. |
| `--root PATH` | `verify` | Directory holding the listed files. Default: `.`. |
| `--json` | `verify` | Print `ok`, `checked`, `missing`, and `mismatched` as JSON. |

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Build or verification succeeded. |
| `1` | Verification found missing or changed files. |
| `2` | Bad arguments, unreadable manifest, or filesystem error. |

## Verify output

```text
$ PYTHONPATH=src python -m manifest_tool verify manifest.txt --root src
ok: 7 files verified
```

On failure, each bad path is printed to stderr with a `missing:` or `mismatch:` prefix.

## Notes

- The format is compatible with the usual `sha256sum` two-space separator.
- The output manifest is skipped when it lives inside the hashed directory.
- Symlinks are followed; only regular files are listed.
