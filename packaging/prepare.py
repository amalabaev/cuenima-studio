# SPDX-License-Identifier: Apache-2.0
"""Build the local kit from the reviewed Git index. Never crawl runtime folders."""
from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODULE = HERE / "cuenima_studio"
NOTICES = {"LICENSE", "NOTICE", "LICENSING.md", "LICENSES/CC-BY-4.0.txt",
           "LICENSES/CC-BY-SA-4.0.txt"}
INCLUDE = NOTICES | {"Start.cmd", "SECURITY.md", "demo/README.md", "demo/NOTICE",
                     "demo/reel/the-part.json", "CHANGELOG.md", "CONTRIBUTING.md"}


def sources():
    # Read tracked bytes so private recordings, ignored prompts and caches stay out.
    entries = subprocess.check_output(
        ["git", "ls-files", "--stage", "-z"], cwd=ROOT).decode("utf8")
    data = {}
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for row in entries.rstrip("\0").split("\0"):
            meta, name = row.split("\t", 1)
            if name not in INCLUDE and not name.startswith(
                    ("studio/", "core/", "tools/", "docs/", "blender/", "research/")):
                continue
            mode, digest, stage = meta.split()
            if mode not in ("100644", "100755") or stage != "0":
                raise RuntimeError(f"Unexpected Git entry {name}")
            proc.stdin.write((digest + "\n").encode("ascii"))
            proc.stdin.flush()
            oid, kind, size = proc.stdout.readline().split()
            content = proc.stdout.read(int(size))
            if (oid.decode() != digest or kind != b"blob" or len(content) != int(size)
                    or proc.stdout.read(1) != b"\n"):
                raise RuntimeError(f"Invalid Git content for {name}")
            data[name] = content
        proc.stdin.close()
    if proc.returncode or INCLUDE - data.keys():
        raise RuntimeError("Incomplete source checkout")
    data["README.md"] = (HERE / "README.md").read_bytes()
    data["demo/index.html"] = (HERE / "demo.html").read_bytes()
    return data


def main():
    data = sources()
    for name in NOTICES:
        target = HERE / name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(data[name])
    kit = MODULE / "kit.zip"
    with zipfile.ZipFile(kit, "w") as archive:
        for name in sorted(data):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data[name], compress_type=zipfile.ZIP_DEFLATED)
    with kit.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    kit.with_suffix(".sha256").write_bytes((digest + "\n").encode("ascii"))
    print(f"{len(data)} files, {kit.stat().st_size} bytes, SHA-256 {digest}")


if __name__ == "__main__":
    main()
