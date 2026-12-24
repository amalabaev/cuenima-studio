# SPDX-License-Identifier: Apache-2.0
"""Offline checks for the English estimator, independent of voice calibration."""
from __future__ import annotations

import unittest

from cuenima_core._timing_en import estimate


def onset(line, word):
    return estimate(line, line.index(word))[1]


class EnglishTiming(unittest.TestCase):
    def test_ordered_onsets_in_original_text(self):
        line = "“I’ll go…” she said. Wait!"
        duration, unused = estimate(line)
        self.assertIsNone(unused)
        words = ["I’ll", "go", "she", "said", "Wait"]
        times = [onset(line, word) for word in words]
        self.assertEqual(len(set(times)), len(words))
        self.assertEqual(times, sorted(times))
        self.assertGreaterEqual(times[0], 0)
        self.assertLess(times[-1], duration)
        self.assertEqual(estimate(line, 0), (duration, times[0]))
        self.assertEqual(estimate(line, line.index("Wait"))[0], duration)

    def test_boundary_belongs_before_the_next_word(self):
        variants = ["Go now", "Go, now", "Go. Now", "Go… now"]
        times = [onset(line.lower(), "now") for line in variants]
        self.assertTrue(all(a < b for a, b in zip(times, times[1:])))
        self.assertEqual(estimate("Go... now"), estimate("Go… now"))
        self.assertEqual(estimate("Go?! Now!"), estimate("Go. Now"))
        self.assertEqual(onset("Go now", "Go"), onset("Go… now", "Go"))
        self.assertGreater(onset("Go — now", "now"), onset("Go now", "now"))

    def test_contractions_and_reduced_words(self):
        self.assertEqual(estimate("I’m here!"), estimate("I'm here!"))
        self.assertLess(onset("I'm here", "here"), onset("I am here", "here"))
        self.assertLess(onset("can't wait", "wait"), onset("couldn't wait", "wait"))
        self.assertLess(onset("the door", "door"), onset("red door", "door"))
        self.assertGreater(onset("re-enter now", "enter"), onset("re-enter now", "re"))

    def test_count_pronounced_syllables_instead_of_characters(self):
        self.assertLess(onset("through here", "here"), onset("banana here", "here"))
        self.assertLess(onset("stopped here", "here"), onset("started here", "here"))
        self.assertGreater(onset("table here", "here"), onset("tape here", "here"))

    def test_numbers_are_speech(self):
        def at_end(value):
            return onset(f"Call {value} now", "now")

        self.assertEqual(at_end("5"), at_end("five"))
        self.assertEqual(at_end("7"), at_end("seven"))
        self.assertLess(at_end("5"), at_end("42"))
        self.assertLess(at_end("5"), at_end("005"))
        self.assertLess(at_end("5"), at_end("5.07"))
        self.assertEqual(at_end("1,200"), at_end("1200"))
        self.assertGreater(at_end("123456789"), at_end("123"))

    def test_no_word_after_offset(self):
        with self.assertRaises(ValueError):
            estimate("Wait!", 4)


if __name__ == "__main__":
    unittest.main()
