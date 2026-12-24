# SPDX-License-Identifier: Apache-2.0
"""Offline tests. All decoder, prompt and attention objects are synthetic."""
from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
import math
from pathlib import Path
import re
import runpy
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock

from cuenima_core import FRAMES, LAYERS, PALETTE, Plan, Trace, steer
from cuenima_core.__main__ import main
from cuenima_core._tracking import _Progress
from cuenima_core._vectors import _read_bank

TEXT = "Chut, elle arrive. Cache le gâteau !"


def example():
    return Plan(TEXT, "secret", "peur", pivot="Cache", intensity=60)


class Planning(unittest.TestCase):
    def test_time_and_studio_roundtrip(self):
        p = example()
        self.assertEqual((p.duration_s, p.switch_s), (1.806, 0.937))
        self.assertEqual(p.spoken_text, "Chut, elle arrive. Cache le gâteau!")
        row = {"text": TEXT, "p": "I", "expression": {
            "debut": "secret", "fin": "peur", "pivot": "Cache", "dose": 60}}
        self.assertEqual(Plan.from_studio(row), p)
        self.assertEqual(p.to_studio(), {k: row[k] for k in ("text", "expression")})
        p.to_studio()["expression"]["dose"] = 0
        self.assertEqual(p.intensity, 60)

    def test_pivot_and_percentage(self):
        a = Plan("L’été, il s’en va.", "complice", "fragile", pivot="il s'en")
        b = Plan("L’été, il s’en va.", "complice", "fragile", pivot="IL S’EN")
        self.assertEqual(a.switch_s, b.switch_s)
        self.assertEqual(a.spoken_text, "L'été, il s'en va.")
        c = Plan(TEXT, "decu", "sourire", pivot="GATEAU")
        self.assertGreater(c.switch_s, example().switch_s)
        self.assertAlmostEqual(Plan(TEXT, "decu", "sourire", center=25).switch_s,
                               c.duration_s / 4, delta=0.001)
        self.assertIsNone(Plan(TEXT).switch_s)

    def test_invalid_settings(self):
        for options in ({"pivot": "elle", "center": 55}, {"pivot": "rive"}, {"pivot": " "},
                        {"center": True}, {"center": 4.9}, {"center": 96}, {"center": math.nan},
                        {"intensity": -1}, {"intensity": 101}, {"intensity": math.inf},
                        {"intensity": False}, {"intensity": "60"}, {"intensity": math.nan}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                Plan(TEXT, "secret", "peur", **options)
        for text in ("", "?!", "a"*166, "<|role|>", "a\0", None):
            with self.subTest(text=text), self.assertRaises(ValueError):
                Plan(text)
        with self.assertRaises(ValueError):
            Plan("Oui, oui.", "secret", "peur", pivot="oui")
        with self.assertRaises(ValueError):
            Plan(TEXT, "unknown")
        with self.assertRaises(ValueError):
            Plan(TEXT, "secret", pivot="elle")
        with self.assertRaises(ValueError):
            Plan.from_studio({"text": TEXT, "expression": {"debut": "peur", "typo": 3}})

    def test_interpolation_and_release(self):
        p = example()
        self.assertEqual(len(p.gains), FRAMES)
        self.assertAlmostEqual(p.gains[0][0], 1.23)
        self.assertEqual(p.gains[0][1], 0.0)
        self.assertAlmostEqual(p.gains[12][0], 0.2444298, places=6)
        self.assertAlmostEqual(p.gains[12][1], 0.6634178, places=6)
        self.assertEqual(p.gains[15][0], 0.0)
        self.assertLess(p.gains[-1][1], 1e-8)
        for cue in (Plan(TEXT), Plan(TEXT, "peur", intensity=0)):
            self.assertFalse(any(any(pair) for pair in cue.gains))
            self.assertFalse(any(cue.vector(8, 0)))

    def test_actual_vectors_and_phase_boundary(self):
        p = example()
        self.assertEqual(LAYERS, (8, 11, 14, 17, 20))
        self.assertEqual(len(PALETTE), 26)
        for step, first, norm in ((0, 0.20995484, 6.3217673), (1, 0.017145895, 0.63462868),
                                  (12, 0.0029855014, 0.6145811)):
            v = p.vector(14, step)
            self.assertEqual((len(v), v.itemsize), (2048, 4))
            self.assertAlmostEqual(v[0], first, places=7)
            self.assertAlmostEqual(math.hypot(*v), norm, places=6)
            v[0] = 42
            self.assertNotEqual(p.vector(14, step)[0], 42)
        for layer, step in ((9, 1), (8, -1), (14, FRAMES), (20, False)):
            with self.assertRaises(ValueError):
                p.vector(layer, step)

    def test_damaged_bank_rejected_before_extraction(self):
        fake = MagicMock()
        fake.stat.return_value.st_size = 1_670_561
        fake.read_bytes.return_value = b"bad data"
        with self.assertRaisesRegex(ValueError, "checksum"):
            _read_bank(fake)

    def test_every_direction_in_the_archive(self):
        for name in PALETTE:
            plan = Plan(TEXT, name)
            with self.subTest(name=name):
                for layer in LAYERS:
                    for phase in (0, 1):
                        length = math.hypot(*plan.vector(layer, phase))
                        self.assertTrue(math.isfinite(length))
                        self.assertEqual(length > 0, name != "conversation")

    def test_cli(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            main(["--pivot", "Cache", "--json"])
        doc = json.loads(stream.getvalue())
        self.assertEqual(Plan.from_studio(doc["line"]), example())
        self.assertEqual(len(doc["gains"]), 184)
        self.assertAlmostEqual(doc["samples"][0]["layer_14_norm"], 6.3217673)


class Layer:
    def __init__(self):
        self.hooks = []

    def register_forward_hook(self, callback, **kwargs):
        self.hooks.append(callback)
        return SimpleNamespace(remove=lambda: self.hooks.remove(callback))


class Row(list):
    def __add__(self, other):
        return Row(a + b for a, b in zip(self, other, strict=True))


class State:
    def __init__(self, tokens=1, batch=1):
        self.shape = (batch, tokens, 2048)
        self.last = Row([1.0] * 2048)

    def clone(self):
        return State(self.shape[1])

    def new_tensor(self, v):
        return Row(v)

    def __getitem__(self, indices):
        assert indices == (slice(None), -1, slice(None))
        return self.last

    def __setitem__(self, indices, value):
        assert indices == (slice(None), -1, slice(None))
        self.last = value


class Decoder(unittest.TestCase):
    def setUp(self):
        self.layers = [Layer() for _ in range(28)]
        self.attention = Layer()
        self.attention.rope_scaling = dict(mrope_section=[1], interleaved=False)
        self.attention.scaling = 0.125
        self.attention.q_norm = Layer()
        self.attention.k_norm = Layer()
        self.layers[3].self_attn = self.attention
        talker = SimpleNamespace(config=SimpleNamespace(hidden_size=2048),
                                 model=SimpleNamespace(layers=self.layers))
        def tokenizer(text, **kwargs):
            return {"offset_mapping": [m.span() for m in re.finditer(r"\S+", text)]}
        self.api = SimpleNamespace(model=SimpleNamespace(talker=talker),
                                   processor=SimpleNamespace(tokenizer=tokenizer))
        self.prompt = SimpleNamespace(icl_mode=True, ref_code=SimpleNamespace(shape=(7, 16)))

    def tearDown(self):
        for layer in [*self.layers, self.attention, self.attention.q_norm, self.attention.k_norm]:
            self.assertEqual(layer.hooks, [])

    def step(self, tokens=1):
        state, cache = State(tokens), object()
        deltas = {}
        for index in LAYERS:
            layer = self.layers[index]
            changed, rest = layer.hooks[0](layer, (), (state, cache))
            self.assertIs(rest, cache)
            self.assertEqual(state.last[0], 1.0)
            deltas[index] = changed.last[0] - 1
        return deltas

    def test_hook_and_generation_example(self):
        generate = runpy.run_path(str(Path(__file__).resolve().parents[1] / "examples/qwen_local.py"))["generate"]
        p = example()

        def fake_generate(**options):
            self.assertEqual(options["text"], [p.spoken_text])
            self.assertEqual(options["voice_clone_prompt"], [self.prompt])
            self.assertTrue(options["non_streaming_mode"])
            for t in range(2):
                offsets = self.step(10 if t == 0 else 1)
                self.assertAlmostEqual(offsets[8], p.vector(8, t)[0])
            return ([], 24000)

        self.api.generate_voice_clone = fake_generate
        result, trace = generate(self.api, self.prompt, p)
        self.assertEqual((result, trace.mode, trace.steps), (([], 24000), "timed", 2))

    def test_cleanup_exit_partial_and_wrong_layout(self):
        with self.assertRaisesRegex(RuntimeError, "single token"):
            with steer(self.api, example()):
                self.step(3)
                self.step(2)
        with self.assertRaisesRegex(RuntimeError, "active plan"):
            with steer(self.api, example()):
                with steer(self.api, example()):
                    self.fail()
        with self.assertRaisesRegex(RuntimeError, "injected"):
            self.layers[17].register_forward_hook = MagicMock(side_effect=RuntimeError("injected"))
            with steer(self.api, example()):
                self.fail()
        with self.assertRaises(ValueError):
            with steer(object(), example()):
                self.fail()


    def test_reserved_talker_rejects_nested_and_parallel_calls(self):
        from concurrent.futures import ThreadPoolExecutor
        from cuenima_core._qwen import _reserve
        other = SimpleNamespace(model=SimpleNamespace(talker=object()))
        same = SimpleNamespace(model=SimpleNamespace(talker=self.api.model.talker))

        def use(api):
            with steer(api, Plan("Salut.")) as t:
                return t.mode

        with _reserve(self.api):
            self.assertEqual(use(same), "inactive")
            with self.assertRaisesRegex(RuntimeError, "active plan"):
                with _reserve(same):
                    self.fail()
            with ThreadPoolExecutor(max_workers=1) as pool:
                with self.assertRaisesRegex(RuntimeError, "active plan"):
                    pool.submit(use, same).result(timeout=5)
                self.assertEqual(pool.submit(use, other).result(timeout=5), "inactive")
        with steer(self.api, Plan("Salut.")):
            with self.assertRaisesRegex(RuntimeError, "active plan"):
                with _reserve(same):
                    self.fail()
            with self.assertRaisesRegex(RuntimeError, "active plan"):
                use(same)
        self.assertEqual(use(same), "inactive")

    def test_effective_noop_and_fallback(self):
        with steer(None, Plan(TEXT)) as trace:
            self.assertEqual(trace.mode, "inactive")
        with steer(self.api, example(), follow=object()) as trace:
            self.assertEqual(trace.mode, "timed")
            self.assertTrue(trace.reason)
            self.step()

    def test_causal_transition_with_and_without_pause(self):
        for pause in (True, False):
            trace = Trace()
            tracker = _Progress(example(), pause, trace)
            fractions = []
            for t, level in enumerate([-3, -3, -3, 2, 2, -3, -3]):
                tracker.update(t, [level]*16, [0.7]*16)
                fractions.append(tracker.fraction)
            self.assertEqual(fractions[:3], [0.0]*3)
            self.assertEqual(fractions[3], 0.47)
            self.assertEqual(sorted(fractions), fractions)
            self.assertEqual(fractions[-1], 1.0)
            self.assertEqual(trace.passage_s, 0.32)

    def test_tracking_hook_order_and_cleanup(self):
        # The simulated normalized queries and keys supply fixed head summaries.
        q, k = MagicMock(), MagicMock()
        q.shape, k.shape = (1, 16, 32, 128), (1, 8, 32, 128)
        keys = k[:, :, 17:24, :].transpose(-1, -2).repeat_interleave(2, dim=1).contiguous()
        logits = (q[:, :, -1:] @ keys).squeeze(-2).float() * 0.125
        values = logits.softmax(dim=-1).new_empty((2, 16))
        values.detach().tolist.return_value = [[2.0]*16, [0.9]*16]
        with steer(self.api, example(), follow=self.prompt, rotary=lambda *args: (q, k)) as trace:
            self.assertEqual((trace.mode, trace.pivot_token), ("tracking", 3))
            for t in range(5):
                for norm in (self.attention.q_norm, self.attention.k_norm):
                    norm.hooks[0](norm, (), MagicMock())
                self.attention.hooks[0](self.attention, (), {"position_embeddings": (1, 2)}, None)
                offsets = self.step(32 if not t else 1)
            self.assertEqual(trace.passage_s, 0.24)
            self.assertNotAlmostEqual(offsets[14], example().vector(14, 4)[0])


if __name__ == "__main__":
    unittest.main()
