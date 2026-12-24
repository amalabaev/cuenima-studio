# SPDX-License-Identifier: Apache-2.0
import unittest
from unittest.mock import patch
from examples.compare import compare
from cuenima_core import Plan


class Comparison(unittest.TestCase):
    def test_pair(self):
        events = []
        def record(api, prompt, cue, *, live=False):
            events.append((api, prompt, cue.spoken_text, any(a or b for a, b in cue.gains), live))
            return len(events)
        cue = Plan("Tu viens ?", "sourire")
        with patch("examples.compare.generate", record):
            pair = compare("model", "voice", cue, reset_seed=events.append, seed=123, live=True)
        self.assertEqual(pair, (2, 4))
        self.assertEqual(events, [123, ("model", "voice", cue.spoken_text, False, False),
                                  123, ("model", "voice", cue.spoken_text, True, True)])

    def test_inactive_rejected(self):
        with self.assertRaises(ValueError):
            compare(None, None, Plan("Tu viens ?", "conversation"), reset_seed=self.fail)


class ExternalComparison(unittest.TestCase):
    def setUp(self):
        from cuenima_core import Audition, Review, Take, readings
        plan = Plan("Nice job.", "dry_irony", language="en", bank="en-wry", accent="Nice")
        neutral, *items = readings(plan, takes=4)
        reviews = tuple(Review(Take(r, []), 5 - i, 0., .98, .98, .98, .98, .2, None,
                               ("portrait-drift",) if i == 3 else ())
                        for i, r in enumerate(items))
        self.session = Audition(Take(neutral, []), reviews)
        self.scores = {"accent": (.70, .83), "wry": (.76, .81), "standard": (.77, .83)}

    def test_keeps_highest_ranked_near_the_reference(self):
        from examples.compare import suggest_voice_alternative as suggest
        alt = suggest(self.session, self.scores)
        self.assertEqual(alt.take.name, "wry")
        self.assertEqual(self.session.selected.take.name, "accent")
        self.assertEqual(suggest(self.session, self.scores, portrait_slack=0.).take.name, "standard")
        self.assertIsNone(suggest(self.session, self.scores, min_gain=.08))
        self.scores["standard"] = (.91, .70)
        self.assertEqual(suggest(self.session, self.scores).take.name, "wry")
        self.scores["wry"] = (.70, .90)
        self.assertIsNone(suggest(self.session, self.scores, min_gain=0.))

    def test_no_recommendation_when_blocked_or_invalid(self):
        from examples.compare import suggest_voice_alternative as suggest
        from dataclasses import replace
        blocked = replace(self.session, ranked=(self.session.ranked[-1],))
        self.assertIsNone(suggest(blocked, {}))
        for bad in [None, (1,), (float("nan"), .5), (True, .5), (1.3, -.2)]:
            with self.assertRaises(ValueError):
                suggest(self.session, dict(self.scores, wry=bad))
        with self.assertRaises(TypeError):
            suggest(None, [])
        with self.assertRaises(ValueError):
            suggest(self.session, self.scores, neutral_slack=-.1)
        with self.assertRaises(ValueError):
            suggest(self.session, {})
