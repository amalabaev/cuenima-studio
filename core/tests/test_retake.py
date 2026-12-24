# SPDX-License-Identifier: Apache-2.0
"""Replaying a fixed introduction does not imply that the codec is bit exact."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from cuenima_core import Plan, Reading, Take, Trace, RetakeError, retake

try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest("The retake host tests require NumPy.")

from cuenima_core._retake import _point, _join


def tone(frequency):
    return (.18 * np.sin(np.arange(24_000) * (2 * np.pi * frequency / 24_000))).astype("f")


class LastLayer:
    def __init__(self):
        self.hook = None

    def register_forward_hook(self, fn):
        self.hook = fn
        return SimpleNamespace(remove=lambda: setattr(self, "hook", None))


class TestRetake(unittest.TestCase):
    def setUp(self):
        p = Plan("Wonderful. Wait, is that yours?", "dry_irony", "embarrassment",
                 bank="en-wry", language="en", accent="Wonderful", pivot="Wait")
        self.first = np.r_[tone(195), np.zeros(9600, dtype="f"), tone(220)]
        self.second = np.r_[tone(195) * .99, np.zeros(9600, dtype="f"), tone(170)]
        self.layer = LastLayer()
        talker = SimpleNamespace(model=SimpleNamespace(layers=[None] * 27 + [self.layer]))
        self.api = SimpleNamespace(model=SimpleNamespace(talker=talker))
        self.source = Take(Reading("first", p, 400), self.first, trace=Trace("tracking", passage_s=1.4))
        self.events = []

    def render(self, api, prompt, plan, *, live):
        self.assertTrue(live)
        self.assertIs(plan, self.source.reading.plan)
        for frame in range(31):
            self.events.append(frame)
            self.layer.hook(None, None, None)
        return ([self.second], 24000), Trace("tracking", passage_s=1.5, steps=31)

    def test_preserves_original_then_uses_the_new_ending(self):
        saved = self.first.copy()
        self.first.flags.writeable = False
        self.second.flags.writeable = False
        with patch("cuenima_core._retake.generate", self.render):
            retry = retake(self.api, object(), self.source, reset_seed=self.events.append, seed=500)
        self.assertEqual(self.events[0], 400)
        i = self.events.index(500)
        self.assertEqual(self.events[i-1], retry.decoder_frame)
        self.assertIsNone(self.layer.hook)
        self.assertEqual(retry.continuation_seed, 500)
        self.assertEqual(retry.take.reading.seed, 400)
        self.assertEqual(retry.fade_samples, 720)
        self.assertTrue(1 < retry.preserved_s < 1.4)
        self.assertAlmostEqual(retry.replay_error_db, -40, places=1)
        cs, end = retry.preserved_samples, retry.preserved_samples + retry.fade_samples
        np.testing.assert_array_equal(retry.take.samples[:cs], self.first[:cs])
        np.testing.assert_array_equal(retry.take.samples[end:], self.second[end:])
        np.testing.assert_array_equal(self.first, saved)

    def test_unsafe_edits_are_refused(self):
        old = self.source
        for trace, x in [(None, self.first), (Trace("timed"), self.first),
                         (Trace("tracking", passage_s=.2), self.first),
                         (Trace("tracking", passage_s=.7), tone(200))]:
            with self.assertRaises(RetakeError):
                _point(Take(old.reading, x, trace=trace))
        frame, pause = _point(old)
        with self.assertRaises(RetakeError):
            _join(self.first, self.second[:12000], frame, pause)
        with self.assertRaises(RetakeError):
            _join(self.first, np.roll(self.second, 30), frame, pause)
        loud = self.second.copy()
        loud[24000:30000] = .2
        with self.assertRaises(RetakeError):
            _join(self.first, loud, frame, pause)
        with self.assertRaises(ValueError):
            retake(self.api, None, old, reset_seed=self.fail, seed=400)

    def test_no_hook_after_error_or_cancellation(self):
        with patch("cuenima_core._retake.generate", side_effect=RuntimeError("decoder failed")):
            with self.assertRaisesRegex(RuntimeError, "decoder failed"):
                retake(self.api, None, self.source, reset_seed=lambda s: None, seed=500)
        self.assertIsNone(self.layer.hook)

        def cancel(seed):
            if seed == 501:
                raise InterruptedError

        with patch("cuenima_core._retake.generate", self.render):
            with self.assertRaises(InterruptedError):
                retake(self.api, None, self.source, reset_seed=cancel, seed=501)
        self.assertIsNone(self.layer.hook)


    def test_busy_worker_cannot_reset_the_seed_or_install_hooks(self):
        from cuenima_core import steer
        with steer(self.api, Plan("Test")):
            with self.assertRaisesRegex(RuntimeError, "active plan"):
                retake(self.api, None, self.source, reset_seed=self.events.append, seed=500)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.layer.hook)

    def test_directed_retry_does_not_reseed_mid_line(self):
        def render(api, prompt, plan, live):
            self.assertEqual(plan.reaction_intensity, 90)
            return self.render(api, prompt, self.source.reading.plan, live=live)

        with patch("cuenima_core._retake.generate", render):
            alt = retake(self.api, None, self.source, reset_seed=self.events.append, reaction_intensity=90)
        self.assertEqual(self.events, [400, *range(31)])
        self.assertIsNone(alt.continuation_seed)
        self.assertEqual(alt.take.reading.plan.reaction_intensity, 90)
        self.assertIsNone(self.source.reading.plan.reaction_intensity)
        self.assertIsNone(self.layer.hook)
        self.assertEqual(alt.take.reading.seed, self.source.reading.seed)
        for new in (None, self.source.reading.plan.intensity):
            with self.assertRaises(ValueError):
                retake(self.api, None, self.source, reset_seed=self.fail, reaction_intensity=new)

    def test_long_pause_must_contain_the_tracker_crossing(self):
        joined = np.r_[tone(180), np.zeros(19_200, dtype="f"), tone(155)]
        inside = Take(self.source.reading, joined, trace=Trace("tracking", passage_s=1.08))
        before = Take(self.source.reading, joined, trace=Trace("tracking", passage_s=.94))
        self.assertGreater(_point(inside)[0] / 12.5, 1.)
        with self.assertRaises(RetakeError):
            _point(before)

    def test_active_speech_guard_allows_hesitation(self):
        from cuenima_core._retake import _check_ending
        before = tone(170)
        breath = np.r_[before[:12000], np.zeros(24000, dtype="f"), before[12000:]]
        _check_ending(before, breath, 0)
        for other in (np.tile(before, 2), before[:9500], before[:1000], np.zeros_like(before)):
            with self.assertRaises(RetakeError):
                _check_ending(before, other, 0)

    def test_long_unintended_reaction_returns_no_take(self):
        self.second = np.r_[self.second, tone(230)]
        with patch("cuenima_core._retake.generate", self.render):
            with self.assertRaisesRegex(RetakeError, "active speech"):
                retake(self.api, None, self.source, reset_seed=self.events.append, seed=852)
        self.assertIsNone(self.layer.hook)

    def test_no_continuation_without_tracking(self):
        with patch("cuenima_core._retake.generate", return_value=(([self.second], 24000), Trace())):
            with self.assertRaises(RetakeError):
                retake(self.api, None, self.source, reset_seed=lambda s: None, seed=500)
        self.assertIsNone(self.layer.hook)
