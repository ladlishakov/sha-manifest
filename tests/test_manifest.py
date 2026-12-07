import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from manifest_tool.cli import main
from manifest_tool.core import (
    ManifestError,
    build_entries,
    parse_manifest,
    verify_manifest,
    write_manifest,
)


class ManifestTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "a.txt").write_text("alpha\n", encoding="utf-8")
        nested = self.root / "nested"
        nested.mkdir()
        (nested / "b.txt").write_text("beta\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_build_and_verify_round_trip(self) -> None:
        entries = build_entries(self.root)
        self.assertEqual([entry.path for entry in entries], ["a.txt", "nested/b.txt"])
        manifest = self.root / "manifest.txt"
        write_manifest(entries, manifest)
        parsed = parse_manifest(manifest.read_text(encoding="utf-8"))
        self.assertEqual(
            [(entry.path, entry.digest) for entry in parsed],
            [(entry.path, entry.digest) for entry in entries],
        )
        result = verify_manifest(self.root, parsed)
        self.assertTrue(result.ok)
        self.assertEqual(result.checked, 2)

    def test_tamper_is_reported(self) -> None:
        entries = build_entries(self.root)
        (self.root / "a.txt").write_text("changed\n", encoding="utf-8")
        result = verify_manifest(self.root, entries)
        self.assertFalse(result.ok)
        self.assertEqual(result.mismatched, ("a.txt",))

    def test_missing_file_is_reported(self) -> None:
        entries = build_entries(self.root)
        (self.root / "nested" / "b.txt").unlink()
        result = verify_manifest(self.root, entries)
        self.assertFalse(result.ok)
        self.assertEqual(result.missing, ("nested/b.txt",))

    def test_parse_rejects_parent_traversal(self) -> None:
        line = f"{'0' * 64}  ../secret\n"
        with self.assertRaises(ManifestError):
            parse_manifest(line)

    def test_parse_rejects_duplicate_path(self) -> None:
        digest = "0" * 64
        line = f"{digest}  a.txt\n{digest}  a.txt\n"
        with self.assertRaises(ManifestError):
            parse_manifest(line)

    def test_exclude_glob_is_applied(self) -> None:
        entries = build_entries(self.root, excludes=("nested/*",))
        self.assertEqual([entry.path for entry in entries], ["a.txt"])

    def test_output_file_is_skipped(self) -> None:
        output = self.root / "manifest.txt"
        write_manifest(build_entries(self.root), output)
        entries = build_entries(self.root, out_path=output)
        self.assertNotIn("manifest.txt", [entry.path for entry in entries])

    def test_cli_build_then_verify(self) -> None:
        output = self.root / "manifest.txt"
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["build", str(self.root), "--out", str(output), "--quiet"]), 0)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["verify", str(output), "--root", str(self.root)]), 0)

    def test_cli_verify_failure_exits_one(self) -> None:
        output = self.root / "manifest.txt"
        write_manifest(build_entries(self.root), output)
        (self.root / "a.txt").write_text("changed\n", encoding="utf-8")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(main(["verify", str(output), "--root", str(self.root)]), 1)

    def test_cli_missing_manifest_exits_two(self) -> None:
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(["verify", str(self.root / "missing.txt")]), 2)


if __name__ == "__main__":
    unittest.main()
