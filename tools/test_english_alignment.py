# SPDX-License-Identifier: Apache-2.0
"""Offline regression checks for English timing. No model download, GPU or Blender."""
from __future__ import annotations

from importlib.util import find_spec
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT / "studio"
ENGINE = KIT / ".analyse" / "jeu-vocal"
sys.path[:0] = [str(ENGINE), str(ROOT / "core")]

from atelier2 import core_timing, english_ctc
from atelier2.english_numbers import expand
from calage_blender import anglais, francais
from calage_blender.projet import read_project

AUDIO = all(find_spec(name) is not None for name in ("numpy", "soundfile", "scipy"))


def marks(word, step=.04):
    return [(letter, round(.15 + i * step, 4)) for i, letter in enumerate(word)]


def line(**fields):
    row = dict(i=1, p="I", language="en", text="Pip", start=.1, end=1.4)
    return {**row, **fields}


def estimate(text, pauses=()):
    words = core_timing._words(text, .1, 1.4, pauses, None)
    return dict(text=text, start=.1, end=1.4, pauses=pauses, words=words, marks=[],
                alignment="en-estimate", estimated=True, cer=None, heard="", logp=None)


def recording(text, heard=None, *, stamps=None, cer=0.0):
    """Stand in for an English decoder. Stamps are already in WAV seconds."""
    source = text.replace(" ", "|")
    peaks = list(zip(source, stamps, strict=True)) if stamps is not None else marks(source)
    decoder = Mock()
    decoder.listen.return_value = dict(heard=text if heard is None else heard,
                                       marks=peaks, cer=cer, logp=-.17)
    return decoder


class EnglishPronunciation(unittest.TestCase):
    def test_a_doubled_bilabial_shares_one_contact(self):
        for word, letter in (("happy", "p"), ("rabbit", "b"), ("summer", "m")):
            peaks = marks(word, step=.06)
            hits = [t for t in anglais.anchors(peaks) if t.pose == "b"]
            self.assertEqual(len(hits), 1)
            first = word.index(letter)
            expected = (peaks[first][1] + peaks[first+1][1])*.5
            self.assertAlmostEqual(hits[0].time, expected)
            plain = [t for t in anglais.anchors(peaks, measured=False) if t.pose == "b"]
            self.assertAlmostEqual(plain[0].time, peaks[first][1])

    def test_closures_and_silent_letters(self):
        for word, expected in (("pip", "pp"), ("bob", "bb"), ("mom", "mm"),
                               ("debt", ""), ("phone", ""), ("psychology", ""),
                               ("thumb", "m"), ("bomb", "bm")):
            with self.subTest(word=word):
                tags = anglais.anchors(marks(word))
                self.assertEqual("".join(t.letter for t in tags if t.pose == "b"), expected)
        for word, count in (("phone", 1), ("knife", 1), ("five", 2), ("move", 1)):
            with self.subTest(word=word):
                self.assertEqual(sum(t.pose == "f" for t in anglais.anchors(marks(word))), count)

    def test_contractions_and_unlisted_names(self):
        self.assertEqual(anglais.pronunciation("I’m"), anglais.pronunciation("i'm"))
        self.assertEqual(anglais.pronunciation("I'm")[-1], "M")
        # A fictional name with both PH and a final silent B.
        name = "phraglimb"
        self.assertNotIn(name, anglais.lexicon())
        tags = anglais.anchors(marks(name))
        self.assertEqual(tags[0].pose, "f")
        self.assertEqual([t.letter for t in tags if t.pose == "b"], ["m"])
        self.assertTrue(all(t.pose in francais.ORDER for t in tags))
        self.assertEqual(sorted(tags, key=lambda t: t.time), tags)

    def test_compressed_glide(self):
        # AY may occupy two poses, unless that would create a single-frame flash.
        # Use an unambiguous stressed AY (the contraction "I'd").
        def contraction(seconds, pauses=()):
            peaks = [("i", .15), ("'", .15 + seconds / 2), ("d", .15 + seconds)]
            return "".join(t.pose for t in anglais.anchors(peaks, pauses))
        self.assertEqual(contraction(.04), "ad")
        self.assertEqual(contraction(.20), "aid")
        self.assertEqual(contraction(.30, [(.20, .40)]), "ad")

    def test_dispatch_per_line_and_legacy_french(self):
        original = line(marks=marks("pip"), p="L", i=2)
        del original["language"]
        project = read_project(dict(duration=1.5, lines=[line(marks=marks("pip")), original]))
        en, fr = project.lines
        self.assertEqual((en.language, fr.language), ("en", "fr"))
        self.assertEqual(fr.tags, francais.anchors(fr.marks, fr.pauses))
        self.assertEqual([tag.pose for tag in en.tags].count("b"), 2)
        self.assertEqual([tag.pose for tag in fr.tags].count("b"), 1)


class NumberReadings(unittest.TestCase):
    def test_cardinals_thousands_and_fractional_digits(self):
        cases = {
            "0": "zero",
            "I’m 21.": "I’m twenty one.",
            "I bought 105.": "I bought one hundred five.",
            "1,002,010": "one million two thousand ten",
            "3.005 plus 0.25": "three point zero zero five plus zero point two five",
            "12,000.55": "twelve thousand point five five",
            "999999999": ("nine hundred ninety nine million nine hundred ninety nine thousand "
                          "nine hundred ninety nine"),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(expand(text), expected)
                self.assertEqual(expand(expected), expected)

    def test_dollars_cents_and_percent(self):
        cases = {
            "I paid $55 for 2 coffees.": "I paid fifty five dollars for two coffees.",
            "$1.01": "one dollar and one cent",
            "$0.05": "five cents",
            "$0.00": "zero dollars",
            "$1.00": "one dollar",
            "$1,250.10": "one thousand two hundred fifty dollars and ten cents",
            "5.2% of $80": "five point two percent of eighty dollars",
            "100 %!": "one hundred percent!",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(expand(text), expected)

    def test_ambiguous_and_malformed_numbers_stay_intact(self):
        for text in ("007", "12,34", "1.2.3", "12..5", "12,00,001", "1,000,000,000",
                     "$19.239", "$1 million", "US$2.50", "€3", "1.15 GBP", "-20%", "2/3",
                     "03/02/2025", "Dec. 3, 2024", "in 1492", "1984", "6:30 pm", "2–4",
                     "Flight AA 209", "Room 234", "100 Main St.", "(212) 555-5555",
                     "4th place", "B52", "5G", "Qwen3-TTS", "order #45"):
            with self.subTest(text=text):
                self.assertEqual(expand(text), text)
        self.assertEqual(expand("Room 203 has 4 beds."), "Room 203 has four beds.")

    def test_alignment_speaks_count_and_keeps_original_subtitle(self):
        text = "I’m 21."
        spoken = "i'm twenty one"
        model = recording(spoken)
        timing = english_ctc.align(None, estimate(text), model)
        model.listen.assert_called_once_with(None, spoken)
        self.assertEqual(timing["text"], text)
        self.assertEqual(timing["alignment"], "en-ctc")
        item, = read_project(dict(duration=1.5, lines=[line(**timing)])).lines
        self.assertEqual(item.text, text)
        self.assertEqual([w for w, _, _ in item.words], spoken.split())
        self.assertTrue(any(tag.word == "twenty" for tag in item.tags))
        self.assertTrue(any(tag.word == "one" for tag in item.tags))


class WordClock(unittest.TestCase):
    def test_two_breaks_and_an_isolated_short_word(self):
        pauses = [(.89, 1.53), (1.73, 2.22)]
        words = core_timing._words("Genius. Wait, that was your plan?", .14, 3.1, pauses,
                                    dict(mode="tracking", pivot="Wait", passage_s=1.49))
        self.assertEqual(words[:2], [["genius", .14, .89], ["wait", 1.53, 1.73]])
        self.assertEqual(words[2][1], 2.22)
        self.assertEqual(words[-1][-1], 3.1)
        self.assertTrue(all(a < b for _, a, b in words))
        self.assertTrue(all(w[2] <= v[1] for w, v in zip(words, words[1:])))

    def test_merged_pauses_do_not_receive_letters(self):
        row = line(text="I'm back", words=[["i'm", .1, .33], ["back", .33, 1.4]],
                   pauses=[(.64, .86), (.43, .65), (.86, .89)])
        sample, = read_project(dict(duration=1.5, lines=[row])).lines
        self.assertEqual(sample.method, "words")
        self.assertEqual(sample.pauses, [(.43, .89)])
        self.assertEqual("".join(c for c, _ in sample.marks), "i'm|back")
        for c, t in sample.marks:
            if c.isalpha():
                self.assertFalse(.43 < t < .89)
        self.assertTrue(all(not .43 < t.time < .89 for t in sample.tags))

    def test_unsupported_transcript_is_not_forced(self):
        self.assertEqual(english_ctc.target("I’m back. Aren’t you?"), "i'm back aren't you")
        for text in ("Give me €50.", "Café?", "Two + two", "Can you read 12:15?"):
            with self.subTest(text=text):
                model = Mock()
                result = english_ctc.align(None, estimate(text), model)
                self.assertTrue(result["estimated"])
                self.assertEqual(result["alignment_reason"], "unsupported")
                model.listen.assert_not_called()

    def test_optional_model_missing_or_broken(self):
        # Control the location even if the developer already installed the real model.
        path = Mock()
        fake = SimpleNamespace(english_folder=lambda: path)
        with patch.dict(sys.modules, {"atelier2.moteurs": fake}), \
                patch.object(english_ctc, "EnglishCTC", side_effect=ValueError("bad hash")) as loader:
            path.exists.return_value = False
            self.assertEqual(english_ctc.optional(), (None, "missing"))
            loader.assert_not_called()
            path.exists.return_value = True
            self.assertEqual(english_ctc.optional(), (None, "unavailable"))
            loader.assert_called_once_with(path)

    def test_model_errors_keep_estimates(self):
        original = estimate("Go home.")
        model = Mock()
        model.listen.side_effect = RuntimeError("local inference failed")
        for decoder, reason in ((None, "missing"), (model, "inference")):
            result = english_ctc.align(None, original, decoder)
            self.assertEqual(result["alignment_reason"], reason)
            self.assertEqual(result["words"], original["words"])
            self.assertEqual(result["marks"], [])
            self.assertIsNone(result["cer"])
            self.assertTrue(result["estimated"])

    def test_reject_unreliable_evidence_preserve_transcript(self):
        original = estimate("Go home.")
        for model in (recording("go home", "go now", cer=.50), recording("go one"),
                      recording("go home", stamps=[.13, .2, .4, .52, .61, .74, 1.97])):
            result = english_ctc.align(None, original, model)
            self.assertEqual(result["alignment"], "en-estimate")
            self.assertEqual(result["marks"], [])
            self.assertEqual(result["words"], original["words"])
            self.assertEqual(result["heard"], model.listen.return_value["heard"])
            self.assertEqual(result["cer"], model.listen.return_value["cer"])

    def test_short_article_preserved_around_a_measured_pause(self):
        original = estimate("I go.", pauses=[(.24, .91)])
        model = recording("i go", stamps=[.18, .44, .92, 1.21])
        result = english_ctc.align(None, original, model)
        self.assertEqual(result["alignment"], "en-ctc")
        self.assertFalse(result["estimated"])
        self.assertEqual([w[0] for w in result["words"]], ["i", "go"])
        self.assertLessEqual(result["words"][0][2], .24)
        self.assertGreaterEqual(result["words"][1][1], .91)
        self.assertTrue(all(a < b for _, a, b in result["words"]))
        self.assertEqual(original["marks"], [])  # The fallback stays reusable.

    def test_grapheme_in_silence_cannot_anchor_a_pose(self):
        source = estimate("Pop.", pauses=[(.30, .90)])
        model = recording("pop", stamps=[.22, .51, .98])
        result = english_ctc.align(None, source, model)
        self.assertTrue(result["estimated"])
        self.assertEqual(result["alignment_reason"], "silence")
        self.assertEqual(result["marks"], [])

    def test_low_global_cer_can_hide_missing_words(self):
        for target, heard, error in (("oh you heard that", "you heard that", .1429),
                                     ("he did not do it", "he did do it", .25),
                                     ("wait did you do it", "wait did you", .2857)):
            with self.subTest(text=target):
                model = recording(target, heard, cer=error)
                result = english_ctc.align(None, estimate(target), model)
                self.assertTrue(result["estimated"])
                self.assertEqual(result["alignment_reason"], "omission")
                self.assertEqual(result["heard"], heard)
                self.assertEqual(result["marks"], [])

    def test_a_shorter_replacement_can_hide_two_whole_words(self):
        for text, heard in (("i found my big blue bag", "i found a blue bag"),
                            ("i packed my bags today", "i pack bags today")):
            result = english_ctc.align(None, estimate(text), recording(text, heard, cer=.27))
            self.assertEqual(result["alignment_reason"], "omission")
            self.assertEqual(result["marks"], [])

    def test_no_vowel_can_bridge_a_long_pause(self):
        model = recording("book", stamps=[.18, .24, 1.11, 1.21])
        timing = english_ctc.align(None, estimate("book", pauses=[(.30, .93)]), model)
        self.assertEqual(timing["alignment_reason"], "silence")
        self.assertFalse(timing["marks"])

    def test_ambiguous_numeric_intervals_survive_for_energy_fallback(self):
        for text in ("007", "1984.", "6:30", "12/31/2024", "Call 911."):
            sample = read_project(dict(duration=1.5, lines=[line(**estimate(text))]))
            row, = sample.lines
            self.assertEqual(row.text, text)
            self.assertEqual(row.words[-1][-1], 1.4)
            self.assertTrue(any("nombre anglais" in w for w in sample.warnings))
            if text == "Call 911.":
                self.assertEqual(row.words[-1][0], "911")
                self.assertEqual({t.word for t in row.tags}, {"call"})
            else:
                self.assertEqual(row.method, "energy")
                self.assertFalse(row.tags)
        with self.assertRaisesRegex(ValueError, "hors réplique"):
            read_project(dict(duration=1.5, lines=[line(text="007", words=[["007", 8., 9.]])]))

    def test_tokenization_difference_is_not_an_omission(self):
        for text, heard in (("i'm fine", "im fine"), ("bold haircut", "bold hair cut")):
            with self.subTest(text=text):
                result = english_ctc.align(None, estimate(text), recording(text, heard))
                self.assertEqual(result["alignment"], "en-ctc")


@unittest.skipUnless(AUDIO, "optional local audio stack")
class AudioAlignment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The model supervisor would initialise caches. Alignment only needs its path.
        local = SimpleNamespace(ROOT=ENGINE, checkpoint=lambda: None, env=lambda: None)
        # Restore just these Python modules. Unloading NumPy or SciPy during
        # patch.dict cleanup can invalidate their native extension state.
        for name in ("garde", "regie", "aligner"):
            if name in sys.modules:
                cls.addClassCleanup(sys.modules.__setitem__, name, sys.modules[name])
            else:
                cls.addClassCleanup(sys.modules.pop, name, None)
        sys.modules["garde"] = local
        import aligner
        cls.aligner = aligner

    def test_ctc_uses_english_alphabet_and_collapses_repetitions(self):
        import numpy as np
        vocabulary = {"|": 4, "b": 5, "e": 6}
        sequence = [0, 5, 5, 0, 6, 6, 0, 6, 0]
        logits = np.full((len(sequence), 7), -25.)
        logits[np.arange(len(sequence)), sequence] = 0.
        self.assertEqual(self.aligner.recognized(logits, {v: k for k, v in vocabulary.items()}), "bee")
        peaks, _ = self.aligner.viterbi(logits, "Bee!", vocabulary)
        self.assertEqual("".join(c for c, _ in peaks), "bee")
        self.assertLess(peaks[1][1], peaks[2][1])
        self.assertEqual(self.aligner.viterbi(logits[:2], "bee", vocabulary), ([], None))

    def test_final_fricative_bridges_only_a_continuous_weak_valley(self):
        import numpy as np

        def edge(envelope):
            return core_timing._soft_edges(envelope, "five", .2, .6, .006)[1]

        # 5 ms level bins only. A weak valley is still well above the floor.
        levels = np.zeros(200)
        levels[120:141] = .002
        levels[123:125] = .0009
        self.assertEqual(edge(np.repeat(levels, 80)), .705)
        cut = levels.copy()
        cut[123:125] = 0.
        self.assertEqual(edge(np.repeat(cut, 80)), .6)
        transient = levels.copy()
        transient[128:] = 0.
        self.assertEqual(edge(np.repeat(transient, 80)), .6)
        twice = levels.copy()
        twice[134:136] = .0009
        self.assertEqual(edge(np.repeat(twice, 80)), .67)
        gate = core_timing._soft_edges(np.repeat(levels, 80), "stop", .2, .6, .006)
        self.assertEqual(gate, (.2, .6))

    def test_final_nasal_stays_closed_until_its_release(self):
        from calage_blender import mouvement
        import numpy as np

        # The letter peak is close to the vowel. A held /m/ continues after
        # it. A one-frame closure followed by a new open vowel is incorrect.
        tags = anglais.anchors([("h", .10), ("o", .28), ("m", .32), ("e", .48)])
        for fps in (24, 30, 60):
            clock = (np.arange(round(.53*fps))+.5)/fps
            rms = np.full(len(clock), .062)
            poses = mouvement._realize(tags, clock, rms, fps, False, english=True)
            self.assertTrue(np.all(poses[clock > .41] == "b"), (fps, poses))
            self.assertIn("o", poses[clock < .33])
            rms[clock > .41] = 0.
            muted = mouvement._realize(tags, clock, rms, fps, False, english=True)
            self.assertEqual(muted[-1], "x")

    def test_soft_fricative_retained_without_extending_a_stop(self):
        import numpy as np
        # A level envelope at 16 kHz, 100 ms quiet edges around 400 ms of speech.
        envelope = np.zeros(16000)
        envelope[3200:12800] = .002
        envelope[4800:11200] = .2
        start, end, pauses, threshold = self.aligner.bounds(envelope, 16000)
        self.assertAlmostEqual(start, .3)
        self.assertAlmostEqual(end, .7)
        for text, expected in (("Five!", (.2, .8)), ("Bob.", (.3, .7))):
            actual = core_timing._soft_edges(envelope, text, start, end, threshold)
            self.assertEqual(actual, expected)

        with patch.object(self.aligner, "audio", return_value=envelope):
            timing = core_timing.evaluate(None, "5!")
        self.assertEqual(timing["text"], "5!")
        self.assertEqual((timing["start"], timing["end"]), (.2, .8))

    def test_short_low_energy_fricative_does_not_split_a_word(self):
        import numpy as np
        pauses = [[.33, .51]]
        peaks = [["l", .28], ["p", .36], ["f", .46], ["u", .56]]
        silence = np.zeros(16000)
        # Level fixture. Mock sign changes to exercise the fricative test
        # without requiring a microphone, speech model or audio synthesis.
        weak = np.full(16000, .002)
        self.assertEqual(english_ctc._soft_contact(silence, pauses, peaks, .006), pauses)
        self.assertEqual(english_ctc._soft_contact(weak, pauses, peaks, .006), pauses)
        with patch.object(np, "signbit", side_effect=[np.array([True]), np.array([False])]):
            self.assertEqual(english_ctc._soft_contact(weak, pauses, peaks, .006), [])
        for boundary in ([["|", .43]], [["s", .4], ["|", .45]]):
            across = peaks[:2] + boundary + peaks[2:]
            with patch.object(np, "signbit", side_effect=AssertionError("crossed a word boundary")):
                self.assertEqual(english_ctc._soft_contact(weak, pauses, across, .006), pauses)

    def test_late_m_peak_needs_a_measured_low_frequency_run(self):
        import numpy as np
        def values():
            return [["a", .18], ["|", .48], ["m", .57], ["e", .59]]
        for samples, pauses in ((np.zeros(16000), []), (np.full(16000, .1), [[.22, .49]])):
            peaks = values()
            english_ctc._nasal_contact(samples, .1, pauses, peaks, .006)
            self.assertEqual(peaks, values())
        q = values()
        def spectrum(frames, n, axis=-1):
            data = np.zeros((len(frames), n//2+1))
            data[:, 10] = 1
            return data
        with patch.object(np.fft, "rfft", side_effect=spectrum):
            english_ctc._nasal_contact(np.full(16000, .1), .1, [], q, .006)
        self.assertEqual(q[0], values()[0])
        self.assertTrue(.18 < q[1][1] < q[2][1] < .30 < q[3][1] < .59)

    def test_ambiguous_suffix_uses_loudness_and_respects_pauses(self):
        import numpy as np
        from calage_blender import mouvement
        sample, = read_project(dict(duration=1.5, lines=[
            line(text="Call 911.", pauses=[(.8, .98)], words=[("call", .1, .5), ("911", .5, 1.4)])
        ])).lines
        with patch.object(mouvement, "_energy", return_value=(np.full(39, .095), "wav")):
            motion = mouvement.solve(sample, 30, 45)
        self.assertEqual(set(motion.ph[13:19]), {"e"})
        self.assertEqual(set(motion.ph[22:26]), {"x"})
        self.assertEqual(set(motion.ph[-6:]), {"e"})

    def test_english_final_stop_is_not_duplicated(self):
        from calage_blender.mouvement import solve
        from itertools import groupby
        for text, peaks, count in (("up", [("u", .1), ("p", .2)], 1),
                                   ("am", [("a", .1), ("m", .2)], 1),
                                   ("bob", [("b", .04), ("o", .13), ("b", .23)], 2)):
            row, = read_project(dict(duration=.46, lines=[
                line(text=text, marks=peaks, start=0., end=.46)
            ])).lines
            for fps in (24, 30, 60):
                result = solve(row, fps, round(.46 * fps))
                self.assertEqual(sum(k == "b" for k, _ in groupby(result.ph)), count, result.ph)

    def test_public_english_clip_to_absolute_blender_frames(self):
        from calage_blender.export import _build
        path = KIT / "output/Jeu-vocal/interface/audio/en-ben.wav"
        timing = core_timing.evaluate(path, "Bold haircut. Wait, you did it yourself?")
        self.assertEqual(timing["alignment_reason"], "missing")
        self.assertIsNone(timing["cer"])
        self.assertTrue(timing["pauses"])
        self.assertEqual(timing["words"][2][0], "wait")
        self.assertEqual(timing["words"][2][1], timing["pauses"][0][1])
        # Offset the take in the scene. Every point in the project is absolute.
        origin = .71
        row = line(text=timing["text"], dry=str(path), dry_start=origin,
                   start=origin + timing["start"], end=origin + timing["end"],
                   words=[[w, origin + a, origin + b] for w, a, b in timing["words"]],
                   pauses=[[origin + a, origin + b] for a, b in timing["pauses"]])
        project = read_project(dict(duration=origin + timing["d"] + .2, lines=[row]))
        for fps in (23.976, 24, 30, 60):
            with self.subTest(fps=fps):
                timeline, summary = _build(project, fps)
                item, = timeline["lines"]
                self.assertEqual((item["language"], item["source"], item["rms_source"]),
                                 ("en", "words", "wav"))
                self.assertEqual((summary["ctc"], summary["closures"], summary["matched"]), (0, 1, 1))
                self.assertEqual(item["bilabials"][0]["letter"], "b")
                track = timeline["tracks"]["I"]
                for k, pose in enumerate(track["ph"]):
                    center = (k + .5) / fps
                    if any(a <= center < b for a, b in row["pauses"]):
                        self.assertEqual((pose, track["open"][k]), ("x", 0))
                json.dumps(timeline, allow_nan=False)

    def test_estimate_and_measured_number_use_the_same_words(self):
        import numpy as np
        from calage_blender.export import _build

        # Only a level fixture and a scripted decoder. No synthetic utterance.
        levels = np.full(16000, .1, dtype=np.float32)
        spoken = "i'm twenty one"
        model = recording(spoken)
        with patch.object(self.aligner, "audio", return_value=levels):
            estimated = core_timing.evaluate("age.wav", "I’m 21.")
            measured = core_timing.evaluate("age.wav", "I’m 21.", english=(model, ""))
        for source, timing in (("words", estimated), ("ctc", measured)):
            with self.subTest(source=source):
                project = read_project(dict(duration=1.1, lines=[line(**timing)]))
                timeline, _ = _build(project, 30)
                item, = timeline["lines"]
                self.assertEqual(item["text"], "I’m 21.")
                self.assertEqual(item["source"], source)
                self.assertEqual([w for w, _, _ in item["words"]], spoken.split())
                for _, lo, hi in item["words"][1:]:
                    self.assertTrue(set(timeline["tracks"]["I"]["ph"][lo:hi]) - {"x", "h"})

    def test_fast_utterance_and_shared_frame(self):
        from calage_blender.export import _build
        rows = [line(start=.021, end=.067, text="Me", marks=[("m", .026), ("e", .047)]),
                line(i=2, start=.067, end=.106, text="Up", marks=[("u", .08), ("p", .095)])]
        for fps in (24, 30, 60):
            timeline, report = _build(read_project(dict(duration=.21, lines=rows)), fps)
            self.assertEqual(report["closures"], 2)
            self.assertEqual(report["missing"], 0)
            self.assertEqual(report["same_actor_conflicts"], [])
            self.assertEqual(len(timeline["tracks"]["I"]["ph"]), report["frames"])
            for item in timeline["lines"]:
                self.assertGreater(item["z"], item["a"])
                self.assertIn("b", item["ph"])
                self.assertEqual(item["phonetics"], "cmudict-en")


if __name__ == "__main__":
    unittest.main()
