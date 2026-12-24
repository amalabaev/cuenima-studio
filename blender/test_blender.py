"""Portable smoke tests for the dialogue reader and the installable archive."""

import hashlib
import importlib
import importlib.util
from pathlib import Path
import sys
import tempfile
import types
import unittest
import zipfile

BASE = Path(__file__).resolve().parent
EXAMPLE = BASE / "example"

# The registered package imports bpy. Load only its Blender-independent modules.
pkg = types.ModuleType("_cuenima_studio_offline")
pkg.__path__ = [str(BASE / "extension")]
sys.modules[pkg.__name__] = pkg
source = importlib.import_module(".source", pkg.__name__)
appuis = importlib.import_module(".appuis", pkg.__name__)
cadrage = importlib.import_module(".cadrage", pkg.__name__)
spec = importlib.util.spec_from_file_location("_cuenima_studio_zip", BASE / "build.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class BlenderSmokeTest(unittest.TestCase):
    def test_dialogue(self):
        self.assertEqual(source.find(EXAMPLE / "Mix.wav"), EXAMPLE / "Bouches/timeline.json")
        with (EXAMPLE / "Mix.wav").open("rb") as stream:
            self.assertEqual(hashlib.file_digest(stream, "sha256").hexdigest(),
                             "e9566d14210f774422a85ad9435e871ccf92d0a4934caf00cc0a4bc8a3021bf8")
        for name, fps, frames, accents, pivots in (
            ("timeline.json", 24, 257, [43, 130], [79, 157, 195]),
            ("timeline-30.json", 30, 321, [54, 162], [98, 197, 243]),
        ):
            with self.subTest(fps=fps):
                scene = source.read(EXAMPLE / "Bouches" / name)
                self.assertEqual(scene.warnings, [])
                self.assertEqual(scene.fps, fps)
                self.assertEqual(scene.roles, ("I", "L"))
                self.assertEqual(scene.place, "hall")
                self.assertEqual(len(scene.timeline["lines"]), 7)
                self.assertEqual(len(scene.suggestions), 2)
                clip = source.clip(scene, 1, fps)
                self.assertEqual(clip.frames, frames)
                marks = clip.cues(closures=True)
                self.assertEqual([m[0] for m in marks if m[2] == "Bascule"], pivots)
                self.assertEqual(sum(m[2] == "Fermeture" for m in marks), 7)
                self.assertEqual([a["image"] for a in appuis.records(scene)], accents)
                shots = cadrage.prevoir(scene)
                self.assertEqual(shots[0].image, 1)
                self.assertEqual(sum(shot.duree for shot in shots), frames)

    def test_zip(self):
        with tempfile.TemporaryDirectory() as out:
            archive = builder.build(out)
            self.assertEqual(archive.name, "cuenima_studio-1.2.0.zip")
            with zipfile.ZipFile(archive) as package:
                names = package.namelist()
                self.assertIn("blender_manifest.toml", names)
                self.assertIn("__init__.py", names)
                self.assertEqual(len(names), 66)
                self.assertIn("NOTICE", names)
                self.assertIn("CC-BY-4.0.txt", names)
                self.assertIn(b"GPL-3.0-or-later", package.read("NOTICE"))
                self.assertEqual(len(set(names)), len(names))
                self.assertEqual(sum(n.endswith(".png") for n in names), 46)
                for name in names:
                    with package.open(name) as item, (BASE / "extension" / name).open("rb") as original:
                        self.assertEqual(hashlib.file_digest(item, "sha256").digest(),
                                         hashlib.file_digest(original, "sha256").digest(), name)


if __name__ == "__main__":
    unittest.main()
