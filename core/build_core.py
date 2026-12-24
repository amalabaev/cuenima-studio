# SPDX-License-Identifier: Apache-2.0
"""Small offline PEP 517 backend. Build only the reviewed files in this component."""
from __future__ import annotations

from base64 import urlsafe_b64encode
from hashlib import sha256
from pathlib import Path
import tarfile
import tomllib
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text("utf8"))["project"]
STEM = PROJECT["name"].replace("-", "_") + "-" + PROJECT["version"]
INFO = STEM + ".dist-info"
PACKAGE = "cuenima_core/"
# These exact paths also exist in the sdist. A demo-only license stays in Git.
LEGAL = tuple(PROJECT["license-files"])
if LEGAL != ("LICENSE", "NOTICE", "LICENSES/CC-BY-SA-4.0.txt", "cuenima_core/NOTICE.md"):
    raise ValueError("Review changes to the license file list before packaging")
FILES = tuple(PACKAGE + f for f in (
    "__init__.py", "__main__.py", "_debit_fr.py", "_timing_en.py", "_plan.py", "_vectors.py", "_qwen.py",
    "_tracking.py", "_review.py", "_render.py", "_retake.py", "_audition.py", "_listening.py", "audition_en.npy",
    "nuances.npz", "nuances_en.npz", "irony_en.npz", "irony_wry.npz", "poids_debit.json", "LICENSE-APACHE-2.0.txt", "NOTICE.md",
))


def _packaged_doc(path):
    # The full Git checkout also contains an interactive player and research files.
    doc = (ROOT / path).read_text("utf8")
    start, marker, rest = doc.partition("<!-- checkout -->")
    if marker:
        _, end, tail = rest.partition("<!-- /checkout -->")
        if not end:
            raise ValueError("Missing end of checkout block")
        doc = start.rstrip() + "\n\n" + tail.lstrip()
    return doc


def _metadata():
    return (
        f"Metadata-Version: 2.4\nName: {PROJECT['name']}\nVersion: {PROJECT['version']}\n"
        f"Summary: {PROJECT['description']}\nRequires-Python: {PROJECT['requires-python']}\n"
        f"Author: {PROJECT['authors'][0]['name']}\n"
        f"License-Expression: {PROJECT['license']}\n"
        + "".join(f"License-File: {path}\n" for path in LEGAL)
        + "Description-Content-Type: text/markdown\n\n"
        + _packaged_doc(PROJECT["readme"])
    ).encode("utf8")


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    filename = STEM + "-py3-none-any.whl"
    with ZipFile(Path(wheel_directory) / filename, "w") as archive:
        records = []

        def write(name, data):
            info = ZipInfo(name)
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
            digest = urlsafe_b64encode(sha256(data).digest()).decode().rstrip("=")
            records.append(f"{name},sha256={digest},{len(data)}\n")

        for path in FILES:
            write(path, (ROOT / path).read_bytes())
        for path in LEGAL:
            write(INFO + "/licenses/" + path, (ROOT / path).read_bytes())
        write(INFO + "/METADATA", _metadata())
        write(INFO + "/WHEEL", b"Wheel-Version: 1.0\nGenerator: build_core\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        record = INFO + "/RECORD"
        write(record, ("".join(records) + record + ",,\n").encode())
    return filename


def build_sdist(sdist_directory, config_settings=None):
    from io import BytesIO
    from gzip import GzipFile
    filename = STEM + ".tar.gz"
    with (
        (Path(sdist_directory) / filename).open("wb") as stream,
        GzipFile(filename="", fileobj=stream, mode="wb", mtime=0) as gzip,
        tarfile.open(fileobj=gzip, mode="w", format=tarfile.PAX_FORMAT) as archive,
    ):
        for path in (*FILES, *(p for p in LEGAL if p not in FILES), "README.md", "README.fr.md", "pyproject.toml", "build_core.py",
                     "VALIDATION.md", "examples/qwen_local.py", "examples/compare.py", "tests/test_core.py",
                     "tests/test_compare.py", "tests/test_licenses.py", "tests/test_english.py", "tests/test_banks.py",
                     "tests/test_timing_en.py", "tests/test_prosody.py", "tests/test_audition.py",
                     "tests/test_listening.py", "tests/test_retake.py", "PKG-INFO"):
            if path == "PKG-INFO":
                data = _metadata()
            elif path in {"README.md", "README.fr.md", "VALIDATION.md"}:
                data = _packaged_doc(path).encode("utf8")
            else:
                data = (ROOT / path).read_bytes()
            entry = tarfile.TarInfo(STEM + "/" + path)
            entry.size = len(data)
            archive.addfile(entry, BytesIO(data))
    return filename
