# SPDX-License-Identifier: Apache-2.0
"""Exercise the PyPI launcher with a miniature local kit and no downloads."""
import contextlib
import hashlib
import io
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cuenima_studio import __main__ as cli


class LauncherTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "Essai animé"
        swap = patch.object(cli, "PACKAGE", self.base)
        swap.start()
        self.addCleanup(swap.stop)
        self.kit()

    def kit(self, *extra):
        path = self.base / "kit.zip"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as kit:
            kit.writestr("tools/", "")
            kit.writestr("tools/start.py", 'import sys\nsys.exit(0 if sys.argv[1:] == ["check"] else 7)\n')
            kit.writestr("studio/.analyse/voix.py", "# Voice sample\n")
            for entry in extra:
                if isinstance(entry, str):
                    # Preserve deliberately hostile names across Windows ZIP writers.
                    raw = zipfile.ZipInfo(entry)
                    raw.filename = entry
                    entry = raw
                kit.writestr(entry, b"sample")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        (self.base / "kit.sha256").write_text(digest + "\n", encoding="ascii")

    def launch(self, *args):
        stream = io.StringIO()
        with contextlib.redirect_stderr(stream), contextlib.redirect_stdout(stream):
            result = cli.main([str(arg) for arg in args])
        self.output = stream.getvalue()
        return result

    def test_version(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as status:
            cli.main(["--version"])
        self.assertEqual(status.exception.code, 0)
        self.assertIn("0.2.0a2", output.getvalue())

    def test_init_then_check_and_preserve_extra_files(self):
        self.assertEqual(self.launch("init", self.root), 0)
        self.assertTrue((self.root / "studio/.analyse/voix.py").is_file())
        note = self.root / "notes.txt"
        note.write_text("My creation", encoding="utf8")
        self.assertEqual(self.launch("check", "--workspace", self.root), 0)
        self.assertEqual(self.launch("init", self.root), 1)
        self.assertEqual(note.read_text("utf8"), "My creation")

    def test_empty_destination_and_forwarded_arguments(self):
        self.root.mkdir()
        self.assertEqual(self.launch("init", self.root), 0)
        with patch.object(cli.subprocess, "run") as run:
            run.return_value.returncode = 4
            self.assertEqual(self.launch("gpu", "--workspace", self.root, "--profile",
                                         "bilingue", "--fr", "--install-only"), 4)
            run.assert_called_once_with(
                [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(self.root / "tools/start.py"),
                 "gpu", "--profile", "bilingue", "--fr", "--install-only"], cwd=self.root)

    def test_no_implicit_download_permission(self):
        self.assertEqual(self.launch("init", self.root), 0)
        with patch.object(cli.subprocess, "run") as run:
            run.return_value.returncode = 0
            for action in ("plan", "edit", "cpu", "gpu"):
                self.assertEqual(self.launch(action, "--workspace", self.root), 0)
                self.assertNotIn("--yes", run.call_args.args[0])
            self.assertEqual(self.launch("cpu", "--workspace", self.root, "--yes"), 0)
            self.assertIn("--yes", run.call_args.args[0])

    def test_digest_mismatch_writes_nothing(self):
        (self.base / "kit.sha256").write_text("0" * 64, encoding="ascii")
        self.assertEqual(self.launch("init", self.root), 1)
        self.assertIn("SHA-256", self.output)
        self.assertFalse(self.root.exists())

    def test_bad_paths_fail_before_extraction(self):
        for member in ("../escape", "studio/../../escape", "/top", "E:/abs", r"dir\escape",
                       "bad//path", "x/./y", "file:stream", "file.", "PRN.txt", "nul ",
                       "TOOLS/START.PY", "tools", "tools/start.py/other", "Tools/next"):
            with self.subTest(member=member):
                self.kit(member)
                self.assertEqual(self.launch("init", self.root), 1)
                self.assertFalse(self.root.exists())
                self.assertFalse((self.base / "escape").exists())

    def test_archive_symlink(self):
        link = zipfile.ZipInfo("link")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.kit(link)
        self.assertEqual(self.launch("init", self.root), 1)
        self.assertFalse(self.root.exists())

    def test_truncated_kit(self):
        (self.base / "kit.zip").write_bytes(b"")
        (self.base / "kit.sha256").write_text(hashlib.sha256(b"").hexdigest(), encoding="ascii")
        self.assertEqual(self.launch("init", self.root), 1)
        self.assertFalse(self.root.exists())

    def test_changed_workspace_refuses_to_run(self):
        self.assertEqual(self.launch("init", self.root), 0)
        with patch.object(cli.subprocess, "run") as run:
            (self.root / "studio/.analyse/voix.py").write_text("changed", encoding="ascii")
            self.assertEqual(self.launch("check", "--workspace", self.root), 1)
            (self.root / "tools/start.py").unlink()
            self.assertEqual(self.launch("edit", "--workspace", self.root), 1)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
