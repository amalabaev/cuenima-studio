# SPDX-License-Identifier: Apache-2.0
"""Create or use a writable Cuenima Studio workspace from the installed kit."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import zipfile

from . import __version__

PACKAGE = Path(__file__).resolve().parent
START = "tools/start.py"
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³])", re.I)


def _members(archive):
    """Require unambiguous relative paths on both POSIX and Windows."""
    entries = archive.infolist()
    if len(entries) > 4096 or sum(e.file_size for e in entries) > 512 * 1024**2:
        raise ValueError("Unexpected Studio archive size")
    files, folders, seen = {}, {}, set()
    for entry in entries:
        name = entry.orig_filename
        directory = entry.is_dir()
        kind = stat.S_IFMT(entry.external_attr >> 16)
        if (name != entry.filename or entry.flag_bits & 1 or entry.external_attr & 0x400
                or kind not in (0, stat.S_IFDIR if directory else stat.S_IFREG)):
            raise ValueError(f"Unsupported archive entry: {name!r}")
        parts = name.removesuffix("/").split("/")
        for part in parts:
            if (not part or part.endswith((" ", "."))
                    or re.search(r'[\\:\x00-\x1f*?"<>|]', part)
                    or DEVICE.fullmatch(part.partition(".")[0].rstrip())):
                raise ValueError(f"Unsafe archive path: {name!r}")
        key = "/".join(parts).casefold()
        if key in seen or (not directory and key in folders):
            raise ValueError(f"Duplicate archive path: {name!r}")
        seen.add(key)
        for i in range(1, len(parts) + int(directory)):
            folder = "/".join(parts[:i])
            alias = folder.casefold()
            if alias in files or folders.setdefault(alias, folder) != folder:
                raise ValueError(f"Conflicting archive paths: {name!r}")
        if not directory:
            files[key] = entry
    if START not in files or files[START].filename != START:
        raise ValueError("The Studio launcher is missing from the kit")
    return files.values()


def _plain(path: Path, *, directory: bool):
    mode = path.lstat()
    check = stat.S_ISDIR if directory else stat.S_ISREG
    if not check(mode.st_mode) or getattr(mode, "st_file_attributes", 0) & 0x400:
        raise ValueError(f"Expected a regular path without links or junctions: {path}")


def _prepare(root: Path, initialize: bool):
    """Verify original files before launch. Extra runtime data must be trusted."""
    expected = (PACKAGE / "kit.sha256").read_text("ascii").strip().lower()
    with (PACKAGE / "kit.zip").open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Studio kit SHA-256 mismatch. Reinstall cuenima-studio.")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            entries = _members(archive)
            if initialize:
                root.mkdir(parents=True, exist_ok=True)
            _plain(root, directory=True)
            if initialize and any(root.iterdir()):
                raise ValueError(f"Choose a new or empty folder. Kept existing files in {root}")
            for entry in entries:
                target = root / entry.filename
                folder = root
                for part in Path(entry.filename).parts[:-1]:
                    folder /= part
                    if initialize:
                        folder.mkdir(exist_ok=True)
                    _plain(folder, directory=True)
                with archive.open(entry) as source:
                    if initialize:
                        with target.open("xb") as output:
                            shutil.copyfileobj(source, output)
                    else:
                        _plain(target, directory=False)
                        with target.open("rb") as existing:
                            if (hashlib.file_digest(source, "sha256").digest() !=
                                    hashlib.file_digest(existing, "sha256").digest()):
                                raise ValueError(f"Changed Studio file: {target}. "
                                                 "Use a fresh workspace for this version.")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="cuenima-studio", description=__doc__, allow_abbrev=False,
        epilog="Use only your own trusted workspaces. Extra files and models are not verified.")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    actions = parser.add_subparsers(dest="action", required=True)
    init = actions.add_parser("init", help="Extract Studio offline into a new or empty folder")
    init.add_argument("workspace", type=Path, metavar="DIRECTORY")
    for name, help_text in (
        ("check", "Verify an existing kit offline"),
        ("plan", "Show model download sizes on Windows"),
        ("edit", "Open the local editor"),
        ("cpu", "Set up or open the French CPU preview on Windows"),
        ("gpu", "Set up or open the GPU voice engine on Windows"),
    ):
        command = actions.add_parser(name, help=help_text, allow_abbrev=False)
        command.add_argument("--workspace", required=True, type=Path, metavar="DIRECTORY")
        command.add_argument("--fr", action="store_true", help="Use French prompts")
        if name in ("plan", "gpu"):
            command.add_argument("--profile", choices=("rapide", "bilingue", "qwen", "studio", "tout"))
        if name in ("cpu", "gpu"):
            command.add_argument("--install-only", action="store_true", help="Skip server startup")
            command.add_argument("--yes", action="store_true", help="Allow required downloads")
    args = parser.parse_args(argv)
    try:
        root = Path(os.path.abspath(args.workspace.expanduser()))
        initialize = args.action == "init"
        _prepare(root, initialize)
        if initialize:
            print(f'Studio ready in {root}\ncuenima-studio check --workspace "{root}"')
            return 0
        command = [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(root / START), args.action]
        if getattr(args, "profile", None):
            command.extend(["--profile", args.profile])
        for flag in ("fr", "yes", "install_only"):
            if getattr(args, flag, False):
                command.append("--" + flag.replace("_", "-"))
        return subprocess.run(command, cwd=root).returncode
    except (OSError, ValueError, zipfile.BadZipFile, NotImplementedError, EOFError) as exc:
        print(f"cuenima-studio: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
