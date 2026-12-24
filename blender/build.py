"""Build the installable Blender extension with Python 3.11+ and no dependencies."""

import argparse
import sys
import json
import re
import shutil
import tempfile
import tomllib
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXTENSION = HERE / "extension"
DEFAULT_OUT = HERE.parents[1] / "dist"
MODULES = (
    "__init__", "animation", "appuis", "cadrage", "corps", "etat", "jeu",
    "liaisons", "lieux", "nuances", "panneau", "plateau", "presence", "source",
)
BACKDROPS = {"Bureau", "Cafe", "Chambre", "Gare", "Hall", "Jardin", "Wagon"}


def members():
    """Limit the package to the manifest, source modules, license, guide and artwork."""
    catalog = json.loads((EXTENSION / "papier/catalogue.json").read_bytes())
    images = (set(catalog) - {"pivots"}) | BACKDROPS
    if len(images) != 46 or not all(re.fullmatch(r"[a-zA-Z0-9_]+", n) for n in images):
        raise ValueError("Unexpected artwork catalog")
    files = ["blender_manifest.toml", "LICENSE", "NOTICE", "CC-BY-4.0.txt", "LISEZ-MOI.md", "papier/catalogue.json"]
    files.extend(f"{name}.py" for name in MODULES)
    files.extend(f"papier/{name}.png" for name in sorted(images))
    for name in files:
        src = EXTENSION / name
        if src.resolve() != src or not src.is_file() or src.stat().st_size == 0:
            raise ValueError(f"Missing, empty or linked file: {name}")
        if src.suffix == ".py":
            compile(src.read_bytes(), name, "exec")
    return files


def build(out_dir=DEFAULT_OUT):
    files = members()
    manifest = tomllib.loads((EXTENSION / "blender_manifest.toml").read_text("utf-8"))
    if manifest["id"] != "cuenima_studio" or not re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"]):
        raise ValueError("Unexpected extension ID or version")
    target = Path(out_dir).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    archive = target / f"{manifest['id']}-{manifest['version']}.zip"
    # Fixed metadata keeps timestamps and local file permissions out of the ZIP.
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        stage = Path(tmp) / archive.name
        with zipfile.ZipFile(stage, "w") as package:
            for name in files:
                info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                info.compress_type = zipfile.ZIP_DEFLATED
                with (EXTENSION / name).open("rb") as src, package.open(info, "w") as dest:
                    shutil.copyfileobj(src, dest, 128 * 1024)
        stage.replace(archive)
    return archive


if __name__ == "__main__":
    # Redirected Windows output may inherit a code page without French glyphs.
    if hasattr(sys.stdout, "reconfigure") and sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT, help="Directory for the ZIP")
    print(build(parser.parse_args().out_dir))
