"""Offline release checks for Python 3.11. No model or Blender install required."""

import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(label, folder, *args, flags="-IBS"):
    print(f"\n--- {label} ---", flush=True)
    cmd = [sys.executable, flags, "-X", "utf8", *args]
    subprocess.run(cmd, cwd=ROOT / folder, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-numpy", action="store_true",
                        help="Require the Core NumPy and research suites")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("Python 3.11 or newer required")
    numpy = importlib.util.find_spec("numpy") is not None
    if args.require_numpy and not numpy:
        parser.error("NumPy is required for the research suite")

    run("Studio allowlist and checksums", "tools", "studio_manifest.py")
    run("Studio and export license checks", "tools", "test_rights.py", "-v")
    run("Offline kit and example dialogues", "tools", "start.py", "check")
    run("Studio and Core bridge", "tools", "test_core_studio.py", "-v")
    for label, suite in (("English alignment", "test_english_alignment.py"),
                          ("Short replies", "test_short_lines.py"),
                          ("Realign delivered scenes", "test_realign.py")):
        run(label, "tools", suite, "-v", flags="-IB")
    run("Studio installer with mock downloads",
        "studio/.analyse/jeu-vocal/distribution_base", "test_hors_ligne.py", "-v")
    # Keep the local package importable while excluding site packages.
    run("Core", "core", "-m", "unittest", "discover", "-s", "tests", "-v", flags="-EBS")
    run("Blender reader and temporary extension archive", "blender", "test_blender.py", "-v")
    if numpy:
        run("Core with NumPy", "core", "-m", "unittest", "discover", "-s", "tests", "-v", flags="-B")
        run("Research", "research", "-m", "unittest", "discover", "-s", ".", "-v", flags="-B")
    else:
        print("SKIP Core NumPy and research suites (optional NumPy dependency unavailable)")
    print("\nOffline checks completed.")


if __name__ == "__main__":
    # Redirected Windows output may inherit a code page without French glyphs.
    if hasattr(sys.stdout, "reconfigure") and sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
