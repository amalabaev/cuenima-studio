# SPDX-License-Identifier: Apache-2.0
import json
import unittest
from dataclasses import replace
from unittest.mock import patch

from cuenima_core import Plan, Reading, Take, Trace, generate, rank_takes, readings


def line():
    return Plan("Genius. Wait, you wrote that?", "dry_irony", "embarrassment",
                language="en", bank="en-wry", accent="Genius", pivot="Wait", intensity=70)


class Recipe(unittest.TestCase):
    def test_schedule_is_plain_python(self):
        p = line()
        parts = readings(p, seed=98)
        self.assertEqual([item.name for item in parts], [
            "neutral", "accent", "wry", "standard", "accent-alt", "lighter", "wry-alt"])
        self.assertEqual([item.seed for item in parts], [98, 98, 98, 98, 99, 99, 99])
        self.assertIs(parts[1].plan, p)
        self.assertEqual(parts[4].plan, p)
        self.assertEqual([item.plan.direction_bank for item in parts],
                         ["en", "en-wry", "en-wry", "en", "en-wry", "en", "en-wry"])
        self.assertEqual([item.plan.accent for item in parts],
                         [None, "Genius", None, None, "Genius", None, None])
        self.assertEqual(parts[5].plan.intensity, 60.2)
        self.assertIsNone(parts[0].plan.pivot)
        self.assertFalse(any(a or b for a, b in parts[0].plan.gains))
        for item in parts[1:]:
            self.assertEqual(item.plan.pivot, p.pivot)
            self.assertEqual(item.plan.spoken_text, p.spoken_text)
            self.assertEqual(Plan.from_studio(json.loads(json.dumps(item.plan.to_studio()))), item.plan)
        for count in range(2, 7):
            self.assertEqual(readings(p, seed=98, takes=count), parts[:count + 1])

    def test_compact_is_a_subset_of_the_full_recipe(self):
        full = readings(line(), seed=87)
        chosen = readings(line(), seed=87, takes="compact")
        self.assertEqual(chosen, tuple(full[i] for i in [0, 1, 3, 4, 5]))
        self.assertEqual({t.seed for t in chosen}, {87, 88})
        self.assertEqual(chosen[0].name, "neutral")
        with self.assertRaises(ValueError):
            readings(line(), takes="4")

    def test_only_the_tested_direction(self):
        for plan in [
            Plan("Bien.", "ironique"), Plan("Good!", "smile", language="en"),
            replace(line(), intensity=0), replace(line(), bank="en"),
            replace(line(), accent=None), replace(line(), end="fear"),
            replace(line(), pivot=None, center=50),
        ]:
            with self.assertRaises(ValueError):
                readings(plan)
        with self.assertRaises(TypeError):
            readings("bad")
        for seed in (True, -1, 3.5, 2**63 - 1):
            with self.assertRaises(ValueError):
                readings(line(), seed=seed)
        for count in (True, "2", 1, 7, 4.0):
            with self.assertRaises(ValueError):
                readings(line(), takes=count)

    def test_input_checks_precede_model_use(self):
        control, a, b = [Take(item, []) for item in readings(line(), takes=2)]
        with self.assertRaises(TypeError):
            rank_takes(None, None, "bad", [a, b])
        for takes in [
            [], [b], [a, a], [a, replace(b, sample_rate=16_000)],
            [a, Take(Reading("other", replace(b.reading.plan, text="Wait, is it?"), 1), [])],
            [a, Take(Reading("other", replace(b.reading.plan, pivot="wrote"), 1), [])],
            [a, Take(Reading(" ", b.reading.plan, 1), [])],
            [a, Take(Reading("other", b.reading.plan, -1), [])],
        ]:
            with self.assertRaises(ValueError):
                rank_takes(None, None, control, takes)
        with self.assertRaises(ValueError):
            rank_takes(None, None, a, [control, b])
        with self.assertRaises(TypeError):
            rank_takes(None, None, control, [a, replace(b, trace="tracking")])

    def test_packaged_renderer_matches_checkout(self):
        from examples.qwen_local import generate as example
        self.assertIs(example, generate)
        api = type("Host", (), {})()
        trace = Trace("inactive")
        with patch("cuenima_core._render.steer") as ctx, patch.object(
                api, "generate_voice_clone", create=True, return_value=("wav", 24000)) as call:
            ctx.return_value.__enter__.return_value = trace
            audio, result = generate(api, "prompt", line())
            self.assertEqual(audio, ("wav", 24000))
            self.assertIs(result, trace)
            self.assertEqual(call.call_args.kwargs["text"], [line().spoken_text])
            self.assertEqual(call.call_args.kwargs["voice_clone_prompt"], ["prompt"])
            self.assertEqual(call.call_args.kwargs["language"], ["English"])
            self.assertTrue(call.call_args.kwargs["non_streaming_mode"])
            ctx.return_value.__exit__.assert_called_once()
