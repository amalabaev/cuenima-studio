# SPDX-License-Identifier: Apache-2.0
"""Regression tests for short acting variants, ranking and the Studio bridge."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "studio"
ENGINE = KIT / ".analyse" / "jeu-vocal"
sys.path[:0] = [str(ENGINE), str(ROOT / "core")]

import atelier
import core_studio
from atelier2 import short_lines as short, short_listen as listen

core = core_studio.sdk()
Plan = core.Plan
AUDIO = all(importlib.util.find_spec(name) for name in ("numpy", "soundfile", "scipy"))


def feature(**kw):
    return dict(dict(portrait=.971, register=8., span=5., slope=2., breath=0.,
                     duration=.74, active=.53, cer=0., faults=[]), **kw)


def example():
    return json.loads((KIT / "Exemple-Core-Reactions.json").read_text("utf-8"))


class Eligibility(unittest.TestCase):
    def test_default_only_on_eligible_core_lines(self):
        a, b = example()["lines"]
        for row in (a, b):
            plan = Plan.from_studio(row)
            self.assertTrue(short.enabled(row, plan))
            self.assertTrue(short.enabled(dict(row, core_short=True), plan))
            for spec in (dict(core_short=False), dict(accent="you"), dict(core_takes=2), dict(core_retake=0)):
                self.assertFalse(short.enabled(dict(row, **spec), plan))
        self.assertTrue(short.eligible(Plan("I can’t wait for this!", "enthusiasm", language="en")))
        self.assertFalse(short.eligible(Plan("I can't wait for that again!", "enthusiasm", language="en")))

    def test_single_direction_only(self):
        for plan in (Plan("Oh?", "neutral"), Plan("Hi!", "laugh"), Plan("Oh...", "sob"),
                     Plan("Oh?", "doute", intensity=20), Plan("No. You did.", "ironique"),
                     Plan("Oui. « Non ! »", "doute"), Plan("No! — Let go!", "peur"),
                     Plan("Yes! (Really?)", "doute"),
                     Plan("Really?", "surprise", "doute"), Plan("x"*45, "froid"),
                     Plan("Oh, perfect.", "dry_irony", language="en", accent="perfect")):
            with self.subTest(plan=plan):
                self.assertFalse(short.eligible(plan))
                with self.assertRaises(ValueError):
                    list(short.variants(plan, 0))

    def test_variants_retain_words_and_first_take(self):
        for language, bank in (("fr", "fr"), ("en", "en"), ("en", "en-wry")):
            for direction in core.ENGLISH_DIRECTIONS:
                text = "I’m fine!" if language == "en" else "Je vais bien !"
                plan = Plan(text, direction, language=language, bank=bank, intensity=94.)
                if not short.eligible(plan):
                    continue
                with self.subTest(language=language, direction=direction, bank=bank):
                    trials = list(short.variants(plan, 2**31 - 1))
                    self.assertEqual(len(trials), 4)
                    self.assertIs(trials[0][1], plan)
                    self.assertEqual(trials[0][2], 2**31 - 1)
                    self.assertEqual(len({seed for _, _, seed in trials}), 4)
                    self.assertEqual(trials, list(short.variants(plan, 2**31 - 1)))
                    for _, variant, seed in trials:
                        self.assertTrue(0 <= seed < 2**31)
                        self.assertEqual((variant.language, variant.direction_bank), (language, bank))
                        self.assertEqual(short.WORD.findall(variant.text), short.WORD.findall(plan.text))
                        self.assertLessEqual(variant.intensity, 100)

    def test_strict_scene_option(self):
        scene = example()
        for val in (None, 0, 1, "true", {}):
            scene["lines"][1]["core_short"] = val
            with self.assertRaisesRegex(ValueError, "booléen"):
                atelier.normaliser(scene, "s260101_120000_aa11")
        for val in (True, False):
            scene["lines"][1]["core_short"] = val
            row = atelier.normaliser(scene, "s260101_120000_aa11")["lines"][1]
            self.assertIs(row.get("core_short", True), val)

    def test_four_readings_one_reset_per_take_and_opt_out(self):
        row = example()["lines"][1]
        baseline = Plan.from_studio(row)
        for flag, count in ((True, 4), (False, 1)):
            resets, called = [], []
            def stub(api, prompt, plan, *, live):
                self.assertFalse(live)
                self.assertEqual(len(resets), len(called)+1)
                called.append(plan)
                return ([object()], 24000), None
            with patch.object(core, "generate", side_effect=stub), \
                    patch.object(short, "speaker_match", return_value=.98):
                results, report = core_studio.perform(None, None, dict(row, core_short=flag),
                                                      resets.append, lambda: None)
            self.assertEqual(len(results), count)
            self.assertEqual(called[0], baseline)
            self.assertEqual(resets[0], row["core_seed"])
            self.assertEqual(bool(report.get("pending_alignment")), flag)
            self.assertTrue(results[0][1]["selected"])
            self.assertEqual([m["seed"] for t, m in results], resets)
            for (t, meta), command in zip(results, called):
                if flag:
                    self.assertEqual(meta["performance"], command.to_studio())
                    self.assertEqual(meta["portrait"], .98)


class SaferAudition(unittest.TestCase):
    def test_same_audio_different_intent(self):
        flat = feature(slope=-3., span=4., duration=.86, register=7.)
        rising = feature(slope=9., span=10., duration=.72, register=11.)
        pair = [flat, rising]
        self.assertEqual(listen.recommend("ironique", pair)[0], 0)
        self.assertEqual(listen.recommend("surprise", pair)[0], 1)
        self.assertEqual(listen.recommend("surprise", [flat, flat.copy()])[0], 0)

    def test_a_final_pitch_turn_is_not_an_absolute_pitch_boost(self):
        plain = feature(register=6., span=6., slope=2., rise=0.)
        dip = dict(plain, rise=9.)
        self.assertEqual(listen.recommend("surprise", [plain, dip])[0], 1)
        self.assertEqual(listen.recommend("surprise", [dip, dict(dip, rise=18.)])[0], 0)
        self.assertEqual(listen.recommend("contenu", [plain, dip])[0], 0)
        self.assertEqual(listen.recommend("surprise", [plain, dict(dip, portrait=.7)])[0], 0)

    def test_upward_octave_uncertainty_protects_only_a_clean_original(self):
        unusual = feature(ambiguous_rise=True, slope=-1.)
        other = feature(rise=9., slope=9., span=10.)
        self.assertEqual(listen.recommend("surprise", [unusual, other])[0], 0)
        self.assertEqual(listen.recommend("surprise", [dict(unusual, faults=["onset"]), other])[0], 1)

    def test_two_similar_flat_readings_are_treated_conservatively(self):
        first = feature(span=2., slope=0.)
        second = feature(span=2.1, slope=-2.5)
        choice, scores, reasons = listen.recommend("soulagement", [first, second])
        self.assertGreater(scores[1]-scores[0], .065)
        self.assertLess(scores[1]-scores[0], .10)
        self.assertEqual(choice, 0)

    def test_transcript_and_timbre_override_energy(self):
        exciting = feature(slope=9., span=11.)
        for bad in (dict(portrait=.88), dict(portrait=None), dict(cer=.4),
                    dict(faults=["onset"]), dict(faults=["omission"]), dict(faults=["click"])):
            with self.subTest(bad=bad):
                chosen, scores, reasons = listen.recommend("surprise", [feature(), dict(exciting, **bad)])
                self.assertEqual(chosen, 0)
                self.assertIsNone(scores[1])
                self.assertTrue(reasons[1])

    def test_a_broken_take_cannot_set_the_portrait_baseline(self):
        invalid = feature(portrait=.99, faults=["click"])
        others = [invalid, invalid, feature(portrait=.95), invalid]
        choice, scores, flags = listen.recommend("surprise", others)
        self.assertEqual(choice, 2)
        self.assertTrue(scores[2] is not None and not flags[2])

    def test_an_isolated_asr_failure_is_not_an_advantage(self):
        choice, scores, flags = listen.recommend("doute", [feature(cer=.20), feature(cer=None)])
        self.assertEqual(choice, 0)
        self.assertIsNone(scores[1])
        self.assertIn("unchecked", flags[1])

    def test_outliers_and_missing_asr(self):
        pair = [feature(cer=None), feature(cer=None)]
        cases = [*pair, feature(duration=2.6), feature(register=21.), feature(active=.13)]
        idx, scores, reasons = listen.recommend("froid", cases)
        self.assertEqual(idx, 0)
        self.assertEqual(reasons[2:], [["pace"], ["register"], ["pace"]])
        self.assertTrue(all(s is None for s in scores[2:]))

    def test_review_preserves_order_and_manual_alternatives(self):
        reads = ("direct", *short.LABELS)
        options = [dict(core=dict(reading=read, selected=not i), name=i, revoir=[]) for i, read in enumerate(reads)]
        bad = feature(faults=["lead", "tail"])
        listen.apply_reviews("surprise", options, [bad, bad, feature(), bad])
        self.assertEqual([o["name"] for o in options], list(range(4)))
        self.assertEqual([o["core"]["selected"] for o in options], [False, False, True, False])
        self.assertEqual([o["cout"] for o in options], [1, 1, 0, 1])
        self.assertTrue(options[0]["revoir"])
        self.assertFalse(options[2]["revoir"])
        self.assertIsNotNone(options[2]["core"]["review"]["score"])
        json.dumps(options, allow_nan=False)

    def test_all_failed_requires_listening(self):
        options = [dict(core=dict(reading=read), revoir=[]) for read in ("direct", *short.LABELS)]
        listen.apply_reviews("surprise", options, [feature(cer=.6) for _ in options])
        self.assertTrue(options[0]["core"]["selected"])
        self.assertIsNone(options[0]["core"]["review"]["score"])
        self.assertIn("Original conservé", options[0]["core"]["warning"])
        with self.assertRaises(ValueError):
            listen.apply_reviews("surprise", options, [feature()])


@unittest.skipUnless(AUDIO, "Optional NumPy, SciPy and soundfile")
class RealAudio(unittest.TestCase):
    def test_unusable_alternates_do_not_break_the_scene(self):
        import numpy as np
        from types import SimpleNamespace
        row = example()["lines"][1]
        samples = np.linspace(-.2, .2, 8400, dtype="float32")
        voice = np.ones(2048, dtype="float32")
        api = SimpleNamespace(model=SimpleNamespace(
            extract_speaker_embedding=lambda audio, sr: voice))
        prompt = SimpleNamespace(ref_spk_embedding=voice)
        series = iter([samples, np.zeros_like(samples), samples, samples * np.nan])
        ticks = []
        with patch.object(core, "generate", side_effect=lambda *a, **kw: (([next(series)], 24000), None)):
            results, report = core_studio.perform(api, prompt, row, lambda s: None, lambda: ticks.append(1))
        self.assertEqual(len(ticks), 4)
        self.assertEqual([r[0].name for r in results], ["direct", "reply-arc"])
        self.assertEqual(report["skipped"], ["reply-alt", "reply-beat"])
        self.assertEqual(results[0][1]["portrait"], 1.)
        with patch.object(core, "generate", return_value=(([samples[:10]], 24000), None)):
            with self.assertRaises(short.InvalidRecording):
                core_studio.perform(api, prompt, row, lambda s: None, lambda: None)

    def test_only_persistent_high_narrow_peaks_trigger_a_tone_warning(self):
        import numpy as np
        spectrum = np.ones((9, 769))
        band = np.ones(2880)
        with patch.object(np.fft, "rfft", return_value=spectrum):
            self.assertFalse(listen._tonal_leader(band, 24000))
            spectrum[:, 5] = 100.
            self.assertFalse(listen._tonal_leader(band, 24000))
            spectrum[:, 5] = 1.
            spectrum[:2, 55] = 100.
            self.assertFalse(listen._tonal_leader(band, 24000))
            spectrum[:, 55] = 100.
            self.assertTrue(listen._tonal_leader(band, 24000))

    def test_bad_descriptor_does_not_erase_the_take(self):
        import numpy as np
        from types import SimpleNamespace
        api = SimpleNamespace(model=SimpleNamespace(
            extract_speaker_embedding=lambda audio, sr: np.zeros(2048)))
        take = SimpleNamespace(samples=np.full(9600, .1), sample_rate=24000)
        self.assertIsNone(short.speaker_match(api, None, take))
        for invalid in (np.zeros(4800), np.ones((9600, 2)), np.full(4800, np.inf),
                        np.ones(24000*12+1), np.ones(2399)):
            with self.assertRaises(short.InvalidRecording):
                short.speaker_match(api, None, SimpleNamespace(samples=invalid, sample_rate=24000))

    def test_portraits_are_not_modified(self):
        import soundfile as sf
        from aligner import bounds
        for name in core_studio.VOICES:
            p = KIT / "output/Jeu-vocal/interface/audio" / f"en-{name}.wav"
            x, sr = sf.read(p, dtype="float32")
            before = x.tobytes()
            start, end, pauses, _ = bounds(x, sr)
            q = dict(start=start, end=end, pauses=pauses, marks=[], cer=None)
            result = listen.measure(x, sr, q, .97)
            self.assertEqual(x.tobytes(), before)
            self.assertIsNotNone(result["register"])
            json.dumps(result, allow_nan=False)

    def test_faults_never_become_usable_scores(self):
        import numpy as np
        import soundfile as sf
        from aligner import bounds
        p = KIT / "output/Jeu-vocal/interface/audio/en-june.wav"
        x, sr = sf.read(p, dtype="float32")
        start, end, pauses, _ = bounds(x, sr)
        q = dict(start=start, end=end, pauses=pauses, text="You knew?", heard="you you knew")
        self.assertIn("repetition", listen.measure(x, sr, q, .97)["faults"])
        self.assertIn("signal", listen.measure(np.zeros_like(x), sr, q, .97)["faults"])
        with self.assertRaises(ValueError):
            listen.measure(x[:60], sr, q, .97)
        x[9] = np.nan
        with self.assertRaises(ValueError):
            listen.measure(x, sr, q, .97)


if __name__ == "__main__":
    unittest.main()
