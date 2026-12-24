# SPDX-License-Identifier: Apache-2.0
"""Verify English routing, timing, pivot identity and backwards compatibility."""
from contextlib import nullcontext, redirect_stdout
from io import StringIO
import json
import re
import unittest
from unittest.mock import Mock, patch

from cuenima_core import ENGLISH_DIRECTIONS, PALETTE, Plan
from cuenima_core.__main__ import main
from cuenima_core._tracking import _locate
from examples.compare import compare

TEXT = "Shh, she's coming. Hide the cake!"


class BilingualPlan(unittest.TestCase):
    def test_language_is_explicit(self):
        self.assertEqual(Plan("Salut !").language, "fr")
        self.assertEqual(Plan("Salut !", language="French").qwen_language, "French")
        self.assertEqual(Plan(TEXT, language="ENGLISH"), Plan(TEXT, language="en"))
        for code in ("es", "auto", "", None, []):
            with self.subTest(code=code), self.assertRaises(ValueError):
                Plan(TEXT, language=code)

    def test_directing_in_english(self):
        self.assertCountEqual(ENGLISH_DIRECTIONS.values(), PALETTE)
        for alias, key in ENGLISH_DIRECTIONS.items():
            self.assertEqual(Plan(TEXT, alias, language="en"), Plan(TEXT, key, language="en"))
        with self.assertRaises(ValueError):
            Plan(TEXT, "fear", "peur", pivot="Hide", language="en")

    def test_no_french_profile_for_english(self):
        with patch("cuenima_core._plan._check_timing", side_effect=AssertionError):
            p = Plan(TEXT, "secret", "fear", language="en", pivot="Hide")
            self.assertTrue(0 < p.switch_s < p.duration_s)
            self.assertEqual(len(p.vector(14, 10)), 2048)
            x = Plan(TEXT, "secret", "fear", language="en", center=65)
            self.assertAlmostEqual(x.switch_s, x.duration_s * 0.65, delta=0.001)

    def test_no_partial_contraction(self):
        for pivot in ("can", "t", "open", "today"):
            with self.subTest(pivot=pivot), self.assertRaises(ValueError):
                Plan("I can’t open it. Open it!", "secret", "fear", language="en", pivot=pivot)
        cue = Plan("Sure, I can’t. You can.", "smile", "fear", language="en", pivot="can")
        earlier = Plan(cue.text, "smile", "fear", language="en", pivot="CAN'T")
        self.assertLess(earlier.switch_s, cue.switch_s)

        def tokenizer(text, **kwargs):
            return {"offset_mapping": [m.span() for m in re.finditer(r"\S+", text)]}
        self.assertEqual(_locate(tokenizer, cue.spoken_text, "can", "en")[1], 4)
        self.assertEqual(_locate(tokenizer, cue.spoken_text, "can’t", "en")[1], 2)

    def test_studio_fragments(self):
        self.assertNotIn("language", Plan("Bonjour").to_studio())
        for expression in ("smile", {"debut": "smile"}, None):
            plan = Plan.from_studio({"text": TEXT, "expression": expression, "language": "en"})
            self.assertEqual(plan.qwen_language, "English")
            self.assertEqual(Plan.from_studio(plan.to_studio()), plan)

    def test_matched_comparison_preserves_language(self):
        api = Mock()
        cue = Plan(TEXT, "secret", "fear", language="en", pivot="Hide")
        with patch("cuenima_core._render.steer", side_effect=lambda *a, **k: nullcontext()):
            compare(api, object(), cue, reset_seed=lambda s: None)
        calls = api.generate_voice_clone.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], calls[1])
        self.assertEqual(calls[0].kwargs["language"], ["English"])
        self.assertEqual(calls[0].kwargs["text"], [TEXT])

    def test_command_line(self):
        buf = StringIO()
        with redirect_stdout(buf):
            main(["--language", "en", "--end", "fear", "--pivot", "Hide", "--json"])
        doc = json.loads(buf.getvalue())
        preview = StringIO()
        with redirect_stdout(preview):
            main(["--language", "en", "--pivot", "Hide"])
        self.assertIn("secret → fear", preview.getvalue())
        self.assertEqual(Plan.from_studio(doc["line"]),
                         Plan(TEXT, "secret", "fear", pivot="Hide", language="en", intensity=60))


class AudioReview(unittest.TestCase):
    def test_restart_after_silence(self):
        from cuenima_core import review_gaps
        # 100 samples per second keeps one sample per frame.
        signal = [0.0]*120 + [0.1]*50 + [0.0]*90 + [0.2]*20 + [0.0]*120
        self.assertEqual(review_gaps(signal, 100), [(1.7, 2.6)])
        self.assertEqual(review_gaps(signal, 100, minimum_s=1), [])
        self.assertEqual(review_gaps([0.0]*100, 100), [])
        self.assertEqual(review_gaps([0.2]*30 + [0.0]*100 + [0.2]*2, 100), [])

    def test_input_checks(self):
        from cuenima_core import review_gaps
        with self.assertRaises(ValueError):
            review_gaps([float("nan")], 24000)
        with self.assertRaises(ValueError):
            review_gaps([0], 0)
        with self.assertRaises(ValueError):
            review_gaps([0], 24000, minimum_s=-1)
