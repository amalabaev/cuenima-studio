"""Exercise Studio's bridge without Torch, NumPy, installed models or network."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "studio"
sys.path.insert(0, str(KIT / ".analyse/jeu-vocal"))
import atelier
import core_studio as bridge
from atelier2 import core_timing, maquette, moteurs
from distribution import acteur

CORE = bridge.sdk()
IDENT = "s260101_120000_aa11"


def example(name="EN"):
    return json.loads((KIT / f"Exemple-Core-{name}.json").read_text("utf8"))


class Integration(unittest.TestCase):
    def test_standalone(self):
        self.assertEqual(CORE.__version__, "0.2.0.dev4")
        self.assertEqual(Path(CORE.__file__).resolve().parents[2], ROOT)
        self.assertEqual(len(CORE.ENGLISH_DIRECTIONS), 26)
        for voice in bridge.VOICES:
            self.assertTrue((KIT / "output/Jeu-vocal/interface/audio" / f"en-{voice}.wav").is_file())

    def test_mixed_scene(self):
        scene = atelier.normaliser(example("Mixte"), IDENT)
        self.assertEqual(scene, atelier.normaliser(scene, IDENT))
        a, b = [CORE.Plan.from_studio(x) for x in scene["lines"]]
        self.assertEqual((a.qwen_language, a.direction_bank, a.accent), ("English", "en-wry", "Bold"))
        self.assertEqual((b.qwen_language, b.direction_bank), ("French", "fr"))
        self.assertIn("/", acteur(scene, "I")[1])

    def test_no_english_on_french_routes(self):
        with self.assertRaisesRegex(ValueError, "Core"):
            maquette.preparer({"scene": example()})
        for key in ("jeu", "rapide", "vox", "qwen", "complet"):
            with self.subTest(mode=key), self.assertRaisesRegex(ValueError, "Core"):
                atelier.preparer(example(), key, ident=IDENT)

    def test_model_requirements(self):
        self.assertEqual(moteurs.manques({"qwen": True}, "core"), [])
        self.assertEqual(moteurs.manques({"qwen": True}, "core_fr"), ["calage français"])

    def test_legacy(self):
        scene = atelier.normaliser({"lines": [{"p":"I", "text":"Ça va ?"}]}, IDENT)
        self.assertFalse(bridge.required(scene["lines"][0]))
        bridge.validate(scene, "jeu", {})
        self.assertNotIn("language", scene["lines"][0])

    def test_roundtrip(self):
        scene = example()
        scene["lines"][0]["expression"]["dose_fin"] = 56
        out = atelier.normaliser(scene, IDENT)
        self.assertEqual(out, atelier.normaliser(out, IDENT))
        plan = CORE.Plan.from_studio(out["lines"][0])
        self.assertEqual(plan.reaction_intensity, 56)
        self.assertEqual(len(CORE.readings(plan, takes=4)), 5)
        self.assertEqual(out["lines"][0]["core_voice"], "leo")
        self.assertEqual(out["lines"][0]["core_retake"], 90)

    def test_invalid_controls(self):
        for name, value in (("language","de"), ("direction_bank","fr"), ("core_voice","../leo"),
                            ("core_takes",7), ("core_seed",-1), ("core_seed",True),
                            ("core_retake",70), ("core_retake",101)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                scene = example()
                scene["lines"][0][name] = value
                atelier.normaliser(scene, IDENT)
        for key in ("accent", "pivot"):
            scene = example()
            scene["lines"][0]["expression"][key] = "missing"
            with self.assertRaises(ValueError):
                atelier.normaliser(scene, IDENT)

    def test_cache_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for ext in (".json", ".wav"):
                (p / ("line001_00" + ext)).write_bytes(b"sample")
            row = dict(ids=["line001_00"])
            row["sha256"] = bridge.fingerprints(p, row["ids"])
            bridge.verify_line(p, row)
            (p / "line001_00.wav").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                bridge.verify_line(p, row)

    def test_effective_settings_for_reuse(self):
        fr, en = example("Reactions")["lines"]
        implicit = {k: v for k, v in en.items() if k != "direction_bank"}
        key = bridge.reuse_key
        self.assertEqual(key(fr), key(dict(fr, language="fr", core_takes=0)))
        self.assertEqual(key(en), key(dict(implicit, core_takes=0)))
        self.assertNotEqual(key(en), key(dict(en, core_short=False)))
        self.assertNotEqual(key(fr), key(dict(fr, core_seed=89)))
        long = dict(fr, text="Tu savais déjà ce qui allait arriver ?")
        self.assertEqual(key(long), key(dict(long, core_short=False)))

    def test_copy_checks_unselected_variants(self):
        group = "s260101_120000_aa11_core"
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge, "X", Path(tmp)):
            folder = Path(tmp) / "takes" / group
            folder.mkdir(parents=True)
            items = ["line004_00", "line004_01"]
            options = [dict(name=f"{group}/{item}") for item in items]
            for item in items:
                for suffix in (".wav", ".json"):
                    (folder / (item + suffix)).write_bytes(b"test")
            index = {"ids": items, "sha256": bridge.fingerprints(folder, items)}
            (folder / "line004.json").write_text(json.dumps(index), "utf8")
            bridge.verify_choices(options)
            with self.assertRaises(ValueError):
                bridge.verify_choices(options[:1])
            (folder / "line004_01.wav").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                bridge.verify_choices(options)

    def test_french_preview_with_a_seed_and_automatic_takes_off(self):
        doc = example("Reactions")
        doc["lines"] = [dict(doc["lines"][0], core_short=False)]
        doc["preset"] = "core"
        self.assertEqual(atelier.normaliser(doc, IDENT)["preset"], "core")
        with patch.object(maquette, "depots", side_effect=LookupError("checked")):
            with self.assertRaisesRegex(LookupError, "checked"):
                maquette.preparer({"scene": doc})

    def test_pause(self):
        words = core_timing._words("Bold haircut. Wait, you did it yourself?", .1, 3.8,
                                   [(1.1, 1.8)], dict(mode="tracking", passage_s=1.74, pivot="Wait"))
        self.assertEqual(len(words), 7)
        self.assertAlmostEqual(words[2][1], 1.8)
        self.assertTrue(all(a < b and (a >= 1.8 or b <= 1.1) for _, a, b in words))

    def test_refused_edit_keeps_original(self):
        row = example()["lines"][0]
        row["core_takes"] = 0
        raw = object()
        for reason in (CORE.RetakeError("no cut"), ValueError("invalid samples")):
            with patch.object(CORE, "generate", return_value=(([raw], 24000), None)), \
                 patch.object(CORE, "retake", side_effect=reason):
                takes, report = bridge.perform(None, None, row, lambda seed: None, lambda: None)
            self.assertIs(takes[0][0].samples, raw)
            self.assertTrue(takes[0][1]["selected"])
            self.assertTrue(takes[0][1]["warning"])
            self.assertIn("retake_refused", report)

    def test_no_eligible_take(self):
        line = example()["lines"][0]
        plan = CORE.Plan.from_studio(line)
        neutral = CORE.Take(CORE.readings(plan)[0], None)
        def audit(*args, on_take, **kwargs):
            on_take(neutral)
            return CORE.Audition(neutral, ())
        with patch.object(CORE, "audition", side_effect=audit):
            results, _ = bridge.perform(None, None, line, lambda x: None, lambda: None)
        self.assertIs(results[0][0], neutral)
        self.assertTrue(results[0][1]["selected"])
        self.assertTrue(results[0][1]["warning"])


if __name__ == "__main__":
    unittest.main()
