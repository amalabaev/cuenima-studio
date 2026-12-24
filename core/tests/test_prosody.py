# SPDX-License-Identifier: Apache-2.0
"""Compare a localized opening accent with the original English gain curve."""
from dataclasses import replace
import json
import math
import io
from contextlib import redirect_stdout
import unittest
from unittest.mock import patch

from cuenima_core import Plan, Trace, FRAMES, LAYERS, FRAME_RATE
from cuenima_core._tracking import _Progress
from cuenima_core.__main__ import main
from examples.compare import compare_prosody


def line(**kwargs):
    return Plan("Sure, I love group chats. Oh, you started it.", "dry_irony",
                "embarrassment", language="en", bank="en-wry", pivot="Oh", **kwargs)


class ProsodyTests(unittest.TestCase):
    def test_reaction_does_not_change_the_opening(self):
        ref = line(accent="love", intensity=70)
        high = replace(ref, reaction_intensity=95)
        low = replace(ref, reaction_intensity=0)
        self.assertEqual(ref.gains, replace(ref, reaction_intensity=70).gains)
        self.assertEqual(ref.switch_s, high.switch_s)
        self.assertEqual(ref.spoken_text, high.spoken_text)
        self.assertNotIn("dose_fin", ref.to_studio()["expression"])
        self.assertEqual(Plan.from_studio(high.to_studio()), high)
        self.assertEqual(high.to_studio()["expression"]["dose_fin"], 95)
        for i, (a, b) in enumerate(ref.gains):
            self.assertEqual(a, high.gains[i][0])
            self.assertEqual(a, low.gains[i][0])
            if i / FRAME_RATE <= ref.switch_s - .10:
                self.assertEqual((a, b), high.gains[i])
                self.assertEqual((a, b), low.gains[i])
        i = round((ref.switch_s + 1) * FRAME_RATE)
        self.assertGreater(ref.gains[i][1], 0)
        self.assertAlmostEqual(high.gains[i][1] / ref.gains[i][1], 95 / 70)
        self.assertEqual(low.gains[i][1], 0)

    def test_reaction_uses_the_live_progress(self):
        for pause in (True, False):
            ref = line(accent="love", intensity=64)
            p = _Progress(ref, pause, Trace())
            q = _Progress(replace(ref, reaction_intensity=92), pause, Trace())
            changed = []
            for i in range(48):
                # Delay the observed handover beyond the estimate.
                levels = [-3. if i < 33 else 2.] * 16
                base = p.update(i, levels, [.72] * 16)
                adjusted = q.update(i, levels, [.72] * 16)
                self.assertEqual(adjusted[0], base[0])
                if p.fraction <= .5:
                    self.assertEqual(adjusted, base)
                if p.fraction == 1:
                    self.assertAlmostEqual(adjusted[1] / base[1], 92 / 64)
                if adjusted != base:
                    changed.append(i)
            self.assertEqual(p.trace.passage_s, q.trace.passage_s)
            self.assertEqual(changed[0], round(p.trace.passage_s * FRAME_RATE))

    def test_reaction_validation_and_cli(self):
        for value in [True, "30", -1, 100.01, float("inf"), float("nan")]:
            with self.assertRaises(ValueError):
                line(reaction_intensity=value)
        for kwargs in [dict(start="neutral"), dict(end="fear"), dict(intensity=0),
                       dict(pivot=None), dict(bank="fr")]:
            with self.assertRaises(ValueError):
                replace(line(), reaction_intensity=72, **kwargs)
        with self.assertRaises(ValueError):
            Plan("Génial. Pardon.", "ironique", "excuse", pivot="Pardon", reaction_intensity=80)
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            main(["--language", "en", "--text", line().text, "--start", "dry_irony",
                  "--end", "embarrassment", "--pivot", "Oh", "--reaction-intensity", "88", "--json"])
        self.assertEqual(json.loads(stdout.getvalue())["line"]["expression"]["dose_fin"], 88)

    def test_envelope_and_focus(self):
        original = line()
        peaks = []
        for word in ("Sure", "love", "chats"):
            cue = line(accent=word)
            self.assertEqual(cue.switch_s, original.switch_s)
            self.assertEqual(cue.spoken_text, original.spoken_text)
            self.assertEqual(len(cue.gains), FRAMES)
            self.assertEqual([b for a, b in original.gains], [b for a, b in cue.gains])
            self.assertAlmostEqual(cue.gains[0][0] / original.gains[0][0], 0.18, places=4)
            peak = max(range(FRAMES), key=lambda i: cue.gains[i][0])
            self.assertLess(peak / FRAME_RATE, cue.switch_s)
            self.assertGreater(cue.gains[peak][0], original.gains[peak][0])
            peaks.append(peak)
            for layer in LAYERS:
                self.assertNotEqual(cue.vector(layer, 0), original.vector(layer, 0))
                self.assertEqual(cue.vector(layer, 38), original.vector(layer, 38))
        self.assertTrue(peaks[0] < peaks[1] < peaks[2])

    def test_pivot_follower_changes_only_initial_gain(self):
        for pause in (True, False):
            cue = line(accent="Sure")
            a, b = _Progress(line(), pause, Trace()), _Progress(cue, pause, Trace())
            for step in range(44):
                values = [-3.0 if step < 22 else 2.0] * 16
                dry = a.update(step, values, [0.7] * 16)
                shaped = b.update(step, values, [0.7] * 16)
                self.assertEqual(shaped, (dry[0] * cue._accent[step], dry[1]))
            self.assertIsNotNone(a.trace.passage_s)
            self.assertEqual(a.trace.passage_s, b.trace.passage_s)

    def test_validation_and_neutral(self):
        for word in ("", True, 2, [], "group chats", "?", "missing", "art", "Oh", "started"):
            with self.assertRaises(ValueError, msg=str(word)):
                line(accent=word)
        for args in (("Oui", "ironique", "fr", "Oui"), ("Yes", "cold", "en", "Yes"),
                     ("Yes, yes.", "ironique", "en", "Yes"), ("Can't", "ironique", "en", "Can")):
            with self.assertRaises(ValueError):
                Plan(args[0], args[1], language=args[2], accent=args[3])
        self.assertFalse(any(a or b for a, b in line(accent="Sure", intensity=0).gains))
        self.assertEqual(line().gains, replace(line(accent="Sure"), accent=None).gains)

    def test_scene_and_cli(self):
        self.assertNotIn("accent", line().to_studio()["expression"])
        cue = line(accent="Sure")
        self.assertEqual(Plan.from_studio(cue.to_studio()), cue)
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            main(["--language", "en", "--bank", "en-wry", "--start", "dry_irony",
                  "--end", "embarrassment", "--text", cue.text, "--accent", "Sure",
                  "--pivot", "Oh", "--json", "--intensity", "68"])
        self.assertEqual(Plan.from_studio(json.loads(stdout.getvalue())["line"]), cue)

    def test_paired_example(self):
        cue = line(accent="love")
        calls = []
        with patch("examples.compare.generate", side_effect=lambda a, p, q, **kw: (q, kw["live"])):
            pair = compare_prosody(None, None, cue, reset_seed=calls.append, seed=68, live=True)
        self.assertEqual(pair, ((line(), True), (cue, True)))
        self.assertEqual(calls, [68, 68])
        for invalid in (line(), line(accent="love", intensity=0)):
            with self.assertRaises(ValueError):
                compare_prosody(None, None, invalid, reset_seed=self.fail)


class PauseTests(unittest.TestCase):
    def test_only_the_marked_gap_changes(self):
        from cuenima_core import retime_pause
        for sr in (8000, 24000, 44100):
            beat = [0.24] * (sr // 5)
            air = [0.002] * (sr // 2)
            original = beat + air + beat + air + beat
            for length in (0.12, 0.3, 0.5, 0.811, 1.3):
                paced = retime_pause(iter(original), sr, at_s=0.4, duration_s=length)
                self.assertEqual(len(paced), len(original) + round(sr * length) - len(air))
                edge = sr // 25
                self.assertEqual(paced[:len(beat)+edge], (beat+air)[:len(beat)+edge])
                suffix = air[-edge:] + beat + air + beat
                self.assertEqual(paced[-len(suffix):], suffix)
                self.assertLessEqual(max(map(abs, paced)), 0.24)
                if length == 0.5:
                    self.assertEqual(paced, original)
            self.assertEqual(original, beat + air + beat + air + beat)

    def test_refuse_speech_edges_bad_samples_and_short_bursts(self):
        from cuenima_core import retime_pause
        beat, air = [0.2] * 1600, [0.0] * 4000
        line = beat + air + beat
        invalid = [(line, 8000, 0, 0.5), (line, 8000, -1, 0.5),
                   (line, 8000, 0.4, 0.1), (line, 8000, 0.4, math.nan),
                   (line, 8000, 0.4, 10), (line, 8050, 0.4, 0.3),
                   (air + beat, 8000, 0.2, 0.3), (beat + air, 8000, 0.4, 0.3),
                   (beat + [math.nan] + air + beat, 8000, 0.3, 0.2)]
        burst = list(line)
        burst[3600:3680] = [0.2] * 80
        invalid.append((burst, 8000, 0.4, 0.2))
        for samples, sr, at, target in invalid:
            with self.assertRaises(ValueError):
                retime_pause(samples, sr, at_s=at, duration_s=target)

    def test_retain_breath_when_quieter_splice_exists(self):
        from cuenima_core import retime_pause
        beat = [0.4] * 1600
        breath = [0.009] * 1024
        air = [0.0] * 6400
        air[880:880 + len(breath)] = breath
        wav = beat + air + beat
        result = retime_pause(wav, 8000, at_s=0.55, duration_s=0.42)
        self.assertEqual(result[:1600 + 1904], wav[:1600 + 1904])
        self.assertEqual(len(result), 6560)
