# SPDX-License-Identifier: Apache-2.0
"""Audio path tests run only with the optional NumPy dependency."""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from cuenima_core import Plan, Take, Trace, audition, rank_takes, readings

try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest("The audition host tests require NumPy.")

from cuenima_core import _listening as listen


def speaker(index=0):
    result = np.zeros(2048, dtype="f")
    result[index] = 1
    return result


def sine(hz=150, seconds=3, volume=.32):
    t = np.arange(round(24000 * seconds)) / 24000
    return (volume * np.sin(2 * np.pi * hz * t)).astype("f")


def encode(*, audio, sr):
    assert sr == 24000
    # A different invented voice for loud sections. Weak signals are the
    # target, no real model, speaker or downloaded parameters are required.
    return speaker(int(np.mean(np.abs(audio)) > .32))


class TestListening(unittest.TestCase):
    def setUp(self):
        self.api = SimpleNamespace(model=SimpleNamespace(extract_speaker_embedding=encode))
        self.voice = SimpleNamespace(ref_spk_embedding=speaker())
        self.cue = Plan("Clever.", "dry_irony", language="en", bank="en-wry", accent="Clever")
        self.readings = readings(self.cue)
        self.original = sine()

    def rank(self, *parts, base=None):
        control = Take(self.readings[0], self.original if base is None else base)
        return rank_takes(self.api, self.voice, control,
                          (Take(self.readings[j + 1], part) for j, part in enumerate(parts)))

    def test_all_identical_and_json(self):
        self.original.flags.writeable = False
        result = self.rank(self.original, self.original)
        self.assertEqual(result.selected.take.name, "accent")
        self.assertIs(result.selected.take.samples, self.original)
        self.assertEqual(result.alternate.take.name, "wry")
        self.assertIn("close-call", result.warnings)
        summary = json.dumps(result.report(), allow_nan=False)
        for word in ("Clever", "samples", "embedding", "ref_spk"):
            self.assertNotIn(word, summary)
        self.assertEqual(json.loads(summary)["selected"], result.selected.take.name)
        self.assertNotIn("array(", repr(result))

    def test_clear_voice_change_at_both_edges(self):
        for start in (0, 2):
            data = self.original.copy()
            data[start * 24000:(start + 1) * 24000] = sine(seconds=1, volume=.8)
            result = self.rank(data, self.original)
            self.assertEqual(result.selected.take.name, "wry")
            self.assertIn("edge-drift", result.ranked[-1].issues)
            self.assertAlmostEqual(result.ranked[-1].check_at_s, 0. if not start else 1.9)
            self.assertIsNone(result.alternate)
            self.assertIn("only-one-eligible", result.warnings)

    def test_interior_change(self):
        data = sine(seconds=5)
        data[48000:72000] = sine(seconds=1, volume=.85)
        result = self.rank(data, sine(seconds=5), base=sine(seconds=5))
        item = result.ranked[-1]
        self.assertEqual(item.portrait, 1.0)
        self.assertEqual(item.onset, 1.0)
        self.assertEqual(item.ending, 1.0)
        self.assertIn("interior-drift", item.issues)
        self.assertTrue(1.4 < item.check_at_s < 3)

    def test_neutral_is_not_infallible(self):
        result = self.rank(self.original, sine(volume=.84), base=sine(volume=.85))
        self.assertEqual(result.selected.take.name, "accent")
        self.assertIn("weak-control", result.warnings)
        self.assertIn("portrait-drift", result.ranked[-1].issues)
        result = self.rank(self.original, self.original, base=np.zeros(25000))
        self.assertIn("control-too-little-speech", result.warnings)
        self.assertIsNone(result.selected.neutral)
        json.dumps(result.report(), allow_nan=False)

    def test_defective_candidates_and_abstention(self):
        result = self.rank(np.zeros(20000), np.full(20000, np.nan),
                           np.ones(20000), sine(seconds=.2), sine(volume=.82))
        self.assertIsNone(result.selected)
        self.assertIsNone(result.alternate)
        self.assertIn("no-safe-selection", result.warnings)
        self.assertTrue(all(not item.eligible for item in result.ranked))
        self.assertTrue({"too-little-speech", "non-finite", "overload", "unsupported-duration",
                         "portrait-drift"}.issubset({issue for r in result.ranked for issue in r.issues}))
        self.assertIsNone(json.loads(json.dumps(result.report(), allow_nan=False))["selected"])
        self.assertIsNone(self.rank(sine(seconds=.1), sine(seconds=18)).selected)
        self.assertEqual(self.rank(np.ones(24000), self.original).selected.take.name, "wry")

    def test_speech_timing_and_register(self):
        pause = np.concatenate([sine(seconds=1), np.zeros(33600), sine(seconds=1)])
        result = self.rank(self.original, pause, sine(300), sine(seconds=.5))
        by = {item.take.name: item for item in result.ranked}
        self.assertIn("excessive-gap", by["wry"].issues)
        self.assertAlmostEqual(by["wry"].longest_gap_s, 1.4)
        self.assertIn("opening-register", by["standard"].warnings)
        self.assertTrue(by["standard"].eligible)
        self.assertIn("speech-duration", by["accent-alt"].issues)

    def test_invalid_encoder_and_channel_count(self):
        with self.assertRaises(ValueError):
            self.rank(self.original[:, None], self.original)
        with self.assertRaises(ValueError):
            self.rank(self.original.astype("i"), self.original)
        for value in (np.zeros(2048), np.ones(1024), np.full(2048, np.inf)):
            self.api.model.extract_speaker_embedding = lambda **kwargs: value
            with self.assertRaises(ValueError):
                self.rank(self.original, self.original)
        with self.assertRaises(TypeError):
            audition(self.api, None, self.cue, reset_seed=self.fail)
        with self.assertRaises(TypeError):
            audition(self.api, self.voice, self.cue, reset_seed=None)

    def test_projection_integrity(self):
        self.assertFalse(listen._axis().flags.writeable)
        listen._axis.cache_clear()
        with patch.object(listen, "_AXIS", "modified"):
            with self.assertRaises(ValueError):
                audition(self.api, self.voice, self.cue, reset_seed=self.fail)
        self.assertEqual(listen._axis().shape, (2048,))


    def test_audition_checks_the_worker_before_calling_reset(self):
        from cuenima_core import steer
        with steer(self.api, Plan("Test")):
            with self.assertRaisesRegex(RuntimeError, "active plan"):
                audition(self.api, self.voice, self.cue, reset_seed=self.fail)

    def test_on_take_cannot_start_another_audition(self):
        blocked = []

        def callback(take):
            with self.assertRaisesRegex(RuntimeError, "active plan"):
                audition(self.api, self.voice, self.cue, reset_seed=self.fail)
            blocked.append(take.name)

        with patch("cuenima_core._audition.generate",
                   return_value=(([self.original], 24000), Trace("inactive"))):
            audition(self.api, self.voice, self.cue, takes=2,
                     reset_seed=lambda x: None, on_take=callback)
        self.assertEqual(blocked, ["neutral", "accent", "wry"])

    def test_compact_budget_limits_generation_calls(self):
        steps = []
        with patch("cuenima_core._audition.generate",
                   return_value=(([self.original], 24000), Trace("inactive"))) as render:
            result = audition(self.api, self.voice, self.cue, seed=81, takes="compact",
                              reset_seed=steps.append)
        self.assertEqual(render.call_count, 5)
        self.assertEqual(steps, [81, 81, 81, 82, 82])
        self.assertEqual(len(result.ranked), 4)

    def test_real_recipe_with_fake_renderer(self):
        cue = Plan("Great. Oh, really?", "dry_irony", "embarrassment", pivot="Oh",
                   language="en", bank="en-wry", accent="Great")
        resets, captured, live_calls = [], [], []

        def render(api, prompt, plan, *, live):
            live_calls.append(live)
            return ([self.original], 24000), Trace("timed")

        with patch("cuenima_core._audition.generate", render):
            result = audition(self.api, self.voice, cue, seed=17, takes=4,
                              reset_seed=resets.append, on_take=captured.append)
        self.assertEqual(resets, [17, 17, 17, 17, 18])
        self.assertEqual(live_calls, [False, True, True, True, True])
        self.assertEqual([t.name for t in captured], [r.name for r in readings(cue, takes=4)])
        self.assertIn("unconfirmed-pivot", result.selected.warnings)

    def test_callback_cancellation_stops_work(self):
        seen = []

        def stop(take):
            seen.append(take.name)
            raise InterruptedError("cancelled by caller")

        with patch("cuenima_core._audition.generate",
                   return_value=(([self.original], 24000), Trace())) as mock:
            with self.assertRaises(InterruptedError):
                audition(self.api, self.voice, self.cue, reset_seed=lambda _: None, on_take=stop)
        self.assertEqual(mock.call_count, 1)
        self.assertEqual(seen, ["neutral"])
