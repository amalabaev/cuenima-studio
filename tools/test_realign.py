# SPDX-License-Identifier: Apache-2.0
"""Delivery-only alignment checks. No models, GPU, network or Blender installation."""
import copy
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import wave

sys.path.insert(0, str(Path(__file__).resolve().parent))
import realign as tool


def example():
    return dict(id="demo", scene="bureau", title="A test", sr=48000, duration=2., lines=[
        dict(i=1, p="L", name="Léo", language="en", text="Big. Wait.", start=.2, end=1.,
             dry_start=.1, dry_duration=1., dry="../../private.wav", marks=[],
             pauses=[[.5, .65]], words=[["big", .2, .5], ["wait", .65, 1.]],
             prise="scene_core/line001_01", choix={"modele": "qwen", "cer": None},
             estimated=True, alignment="en-estimate",
             core={"selected": False, "alignment": "en-estimate"},
             expression={"debut": "ironique", "fin": "excuse", "dose": 70, "pivot": "Wait"},
             repere_jeu={"source": "mot", "t": .65}),
        dict(i=2, p="I", name="Julie", language="fr", text="Oui.", start=1.1, end=1.7,
             dry_start=1.05, dry_duration=.7, words=[["oui", 1.1, 1.7]],
             marks=[["o", 1.2], ["u", 1.3], ["i", 1.4]], pauses=[],
             estimated=False, alignment="fr-ctc"),
    ])


class FakeCTC:
    def listen(self, signal, text):
        assert text == "big wait"
        marks = [[c, t] for c, t in zip("big|wait", [.07, .12, .17, .31, .6, .64, .7, .75])]
        return dict(heard=text, marks=marks, cer=0., logp=-.35)


class TestRealign(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.src = self.root / "creation"
        self.src.mkdir()
        self.dest = self.root / "output"
        self.data = example()
        self.files = tool.validate(self.data, 30)

    def test_paths(self):
        self.assertNotIn("dry", self.data["lines"][0])
        self.assertEqual(self.files["L"], Path("Pistes/Léo.wav"))
        self.assertEqual(self.files["I"], Path("Pistes/I - Julie.wav"))
        for name in ("../secret", r"dir\escape", "a:b", "X.wav/../../file"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                tool.stem(dict(p="L", name=name))
        for path in (self.src, self.src / "child", self.root):
            with self.assertRaises(ValueError):
                tool.paths(self.src, path)
        self.assertFalse((self.src / "child").exists())

    def test_linked_stem(self):
        external = self.root / "outside"
        external.mkdir()
        (external / "Léo.wav").write_bytes(b"do not read")
        try:
            (self.src / "Pistes").symlink_to(external, target_is_directory=True)
        except OSError:
            # Windows standard accounts may only be permitted to create hard links.
            (self.src / "Pistes").mkdir()
            (self.src / self.files["L"]).hardlink_to(external / "Léo.wav")
        with self.assertRaises(ValueError):
            tool.checked(self.src, self.files["L"], 200)

    def test_time_and_frame_limits(self):
        for fps in (0, float("nan"), 241):
            with self.assertRaises(ValueError):
                tool.validate(self.data, fps)
        self.data["lines"][0]["end"] = 2.6
        with self.assertRaises(ValueError):
            tool.validate(self.data, 30)

    def test_excessive_character_mark(self):
        self.data["lines"][0]["marks"] = [["a" * 5000, .2]]
        with self.assertRaises(ValueError):
            tool.validate(self.data, 30)

    def test_clock_choices_and_french(self):
        before = copy.deepcopy(self.data)
        with patch.object(tool.english_ctc, "optional", return_value=(FakeCTC(), "")), \
                patch.object(tool, "samples", return_value=None) as cut:
            report = tool.refresh(self.data, self.src, self.files)
        cut.assert_called_once_with(self.src / self.files["L"], 9600, 48000)
        self.assertEqual([entry["reason"] for entry in report], ["en-ctc", "french"])
        updated, unchanged = self.data["lines"]
        self.assertEqual(unchanged, before["lines"][1])
        for k in ("p", "text", "prise", "choix", "start", "end", "dry_start", "dry_duration", "pauses"):
            self.assertEqual(updated[k], before["lines"][0][k])
        self.assertFalse(updated["core"]["selected"])
        self.assertEqual(updated["marks"][0], ["b", .27])
        self.assertEqual(updated["repere_jeu"]["t"], updated["words"][1][1])
        self.assertGreater(updated["repere_jeu"]["t"], .65)
        copy_after = copy.deepcopy(self.data)
        with patch.object(tool.english_ctc, "optional") as loader:
            tool.refresh(self.data, self.src, self.files)
            loader.assert_not_called()
        self.assertEqual(self.data, copy_after)

    def test_missing_or_unreliable_keeps_original(self):
        before = copy.deepcopy(self.data)
        class Unclear:
            def listen(self, signal, text):
                return dict(heard="bad", marks=[], cer=.8, logp=-4.)
        for model, expected in ((None, "missing"), (Unclear(), "weak")):
            with patch.object(tool.english_ctc, "optional", return_value=(model, "missing")), \
                    patch.object(tool, "samples", return_value=None):
                report = tool.refresh(self.data, self.src, self.files)
            self.assertEqual(report[0]["reason"], expected)
            self.assertEqual(self.data, before)

    def test_overlapping_lines_by_same_actor(self):
        second = copy.deepcopy(self.data["lines"][0])
        second.update(i=2, start=.65, end=1.5)
        self.data["lines"][1] = second
        with patch.object(tool.english_ctc, "optional") as loader:
            report = tool.refresh(self.data, self.src, self.files)
            loader.assert_not_called()
        self.assertTrue(all(item["reason"] == "same-role-overlap" for item in report))

    def test_pack_added_after_export(self):
        with patch.object(tool.english_ctc, "optional",
                          side_effect=[(None, "missing"), (FakeCTC(), "")]) as loader, \
                patch.object(tool, "samples", return_value=None):
            first = tool.refresh(self.data, self.src, self.files)
            self.assertIn("ctc_en", first[0]["note"])
            second = tool.refresh(self.data, self.src, self.files)
            self.assertEqual(second[0]["result"], "updated")
            self.assertEqual(loader.call_count, 2)

    @unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("soundfile", "scipy", "numpy")),
                         "Optional audio stack not installed")
    def test_export_and_blender_reader(self):
        # Reuse the standard-library reader without importing bpy.
        pkg = types.ModuleType("_studio_realign")
        pkg.__path__ = [str(tool.ROOT / "blender/extension")]
        sys.modules[pkg.__name__] = pkg
        reader = importlib.import_module(".source", pkg.__name__)
        tool.write_json(self.src / "Reperes.json", self.data)
        (self.src / "Pistes").mkdir()
        for name in ("Mix.wav", *self.files.values()):
            with wave.open(str(self.src / name), "wb") as stream:
                channels = 2 if name == "Mix.wav" else 1
                stream.setparams((channels, 2, 48000, 0, "NONE", "not compressed"))
                stream.writeframes(b"\x01\x01" * 96000 * channels)
        original = {f.relative_to(self.src): f.read_bytes()
                    for f in self.src.rglob("*") if f.is_file()}
        with patch.object(tool.english_ctc, "optional", return_value=(FakeCTC(), "")):
            tool.deliver(self.src, self.dest, 24)
        for path, content in original.items():
            self.assertEqual((self.src / path).read_bytes(), content)
            if path.suffix == ".wav":
                self.assertEqual((self.dest / path).read_bytes(), content)
        for name, fps in (("timeline.json", 24), ("timeline-30.json", 30)):
            scene = reader.read(self.dest / "Bouches" / name)
            self.assertEqual(scene.fps, fps)
            self.assertEqual(scene.roles, ("I", "L"))
            self.assertTrue(all(row["rms_source"] == "wav" for row in scene.timeline["lines"]))
        with self.assertRaises(ValueError):
            tool.deliver(self.src, self.dest, 24)
        updated = json.loads((self.dest / "Reperes.json").read_text("utf8"))
        self.assertEqual(updated["lines"][0]["alignment"], "en-ctc")
        self.assertEqual(updated["lines"][1], self.data["lines"][1])


if __name__ == "__main__":
    unittest.main()
