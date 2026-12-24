# SPDX-License-Identifier: Apache-2.0
"""Check that component rights travel with the Studio, its add-on and the data."""
import hashlib
import json
from pathlib import Path
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "blender/extension"
J = ROOT / "studio/.analyse/jeu-vocal"


class TestRights(unittest.TestCase):
    def test_terms_and_core(self):
        for name in ("LICENSE", "NOTICE", "LICENSING.md", "studio/CREDITS.md",
                     "docs/ATTRIBUTIONS.md", "demo/NOTICE", "core/NOTICE"):
            self.assertGreater((ROOT / name).stat().st_size, 200)
        self.assertEqual((ROOT / "LICENSE").read_bytes(), (ROOT / "core/LICENSE").read_bytes())
        for name, folder in (("nuances.npz", "atelier2/expression"),
                             ("poids_debit.json", "prosodie")):
            self.assertEqual((ROOT / "core/cuenima_core" / name).read_bytes(),
                             (J / folder / name).read_bytes())
        terms = "LICENSES/CC-BY-SA-4.0.txt"
        self.assertEqual((ROOT / terms).read_bytes(), (ROOT / "core" / terms).read_bytes())
        self.assertIn("SUMM-RE", (ROOT / "core/cuenima_core/NOTICE.md").read_text("utf8"))

    def test_cmudict_source_and_terms(self):
        source = J / "calage_blender/cmudict"
        revision = "74790861f652b15e4ac49015a90074ad62a27690"
        records = (ROOT / "docs/ATTRIBUTIONS.md").read_text("utf8")
        for name, expected in {
            "cmudict.dict": "81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22",
            "LICENSE": "bd4ce8e44170a5f9f481310ca85c51de3c4f851a65e679b40e603b143bd3542a",
        }.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((source / name).read_bytes()).hexdigest(), expected)
                self.assertIn(expected, records)
        for path in ("studio/CREDITS.md", "docs/ATTRIBUTIONS.md", "LICENSING.md"):
            doc = (ROOT / path).read_text("utf8")
            self.assertIn(revision, doc)
            self.assertIn("calage_blender/cmudict/LICENSE", doc)
        owner = (source / "LICENSE").read_text("utf8").splitlines()[0]
        self.assertIn(owner, (ROOT / "NOTICE").read_text("utf8"))

    def test_optional_english_alignment_source(self):
        inventory = J / "distribution_base"
        model = json.loads((inventory / "modeles.json").read_text("utf8"))["ctc_en"]
        self.assertEqual(model["repo"], "facebook/wav2vec2-base-960h")
        self.assertEqual(model["revision"], "22aad52d435eb6dbaf354bdad9b0da84ce7d6156")
        self.assertEqual(model["license"], "Apache-2.0")
        files = {item["path"]: item for item in model["files"]}
        # Test the pinned download record offline. No model installation is required.
        self.assertEqual(files["README.md"]["sha256"],
                         "fc52a0adfa64e446800f9944c6cf9b90da3127aba548860ea5714516ec8c18c7")
        self.assertEqual(files["model.safetensors"]["sha256"],
                         "8aa76ab2243c81747a1f832954586bc566090c83a0ac167df6f31f0fa917d74a")
        for path in (inventory / "INVENTAIRE.md", ROOT / "studio/CREDITS.md",
                     ROOT / "docs/ATTRIBUTIONS.md", ROOT / "LICENSING.md"):
            with self.subTest(path=path.name):
                doc = path.read_text("utf8")
                self.assertIn(model["repo"] + "/tree/" + model["revision"], doc)
                self.assertIn("ctc_en", doc)
                self.assertIn(model["license"], doc)

    def test_blender_and_portable_importer(self):
        data = tomllib.loads((EXT / "blender_manifest.toml").read_text("utf8"))
        self.assertIn("SPDX:GPL-3.0-or-later", data["license"])
        self.assertEqual((ROOT / "LICENSES/CC-BY-4.0.txt").read_bytes(),
                         (EXT / "CC-BY-4.0.txt").read_bytes())
        portable = J / "calage_blender"
        terms = (portable / "LICENCES-CUENIMA.txt").read_text("utf8")
        for f in [*EXT.glob("*.py"), portable / "import_blender.py"]:
            self.assertIn("SPDX-License-Identifier: GPL-3.0-or-later", f.read_text("utf8"))
        for f in [ROOT / "LICENSE", EXT / "LICENSE"]:
            self.assertIn(f.read_text("utf8").strip(), terms)

    def test_local_adapter_and_credits(self):
        source = J / "entrainement/runs/voix-fr"
        credits = (source / "CREDITS.md").read_text("utf8")
        for credit in ("SIWIS", "CML-TTS", "VoxCPM2", "CC BY 4.0"):
            self.assertIn(credit, credits)
        best = json.loads((source / "best.json").read_text("utf8"))
        self.assertEqual(best["step"], 72)
        blob = (source / "step-00072/lora_weights.safetensors").read_bytes()
        self.assertEqual(hashlib.sha256(blob).hexdigest(), best["sha256"])
        header = json.loads(blob[8:8 + int.from_bytes(blob[:8], "little")])
        header.pop("__metadata__")
        self.assertEqual(len(header), 72)
        self.assertTrue(all(name.endswith((".lora_A", ".lora_B")) for name in header))


if __name__ == "__main__":
    unittest.main()
