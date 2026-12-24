# SPDX-License-Identifier: Apache-2.0
"""Portrait projection tests with synthetic features and no model dependency."""
from pathlib import Path
import tempfile
import unittest

import numpy as np

from fit_timbre import (PROFILES, STYLES, basis_and_contrast, candidates,
                        load_lines, remove_portrait, scale)


class TimbreTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(492)
        self.data = rng.normal(size=(len(PROFILES), len(STYLES), 2, 5, 24))
        self.ref = rng.normal(size=(2, 5, 24))

    def test_separate_portrait_projection(self):
        # Independent axes for each phase and layer, with rank deficiency.
        portraits = np.zeros((len(PROFILES), 2, 5, 24))
        expected = self.ref.copy()
        for i, j in np.ndindex((2, 5)):
            k = 5 * i + j
            portraits[:, i, j, k] = np.arange(len(PROFILES)) - 4.5
            expected[i, j, k] = 0
        before = self.ref.copy()
        np.testing.assert_allclose(remove_portrait(self.ref, portraits), expected, atol=1e-12)
        np.testing.assert_array_equal(self.ref, before)
        for rank in (False, 0, len(PROFILES)):
            with self.assertRaises(ValueError):
                remove_portrait(self.ref, portraits, rank)
        with self.assertRaises(ValueError):
            remove_portrait(self.ref, portraits * 0)

    def test_invariance_and_scaling(self):
        a = candidates([self.data], self.ref, self.ref)["wry"]
        b = candidates([self.data[::-1] + 1], -self.ref, -self.ref)["wry"]
        np.testing.assert_allclose(a, b, atol=1e-6)
        self.assertEqual(a.dtype, np.dtype("<f4"))
        for phase, gain in enumerate((0.68, 0.98)):
            self.assertAlmostEqual(np.linalg.norm(a[phase]) / np.linalg.norm(self.ref[phase]),
                                   gain, places=6)
        with self.assertRaises(ValueError):
            scale(self.ref * 0, self.ref, 1, 1)

    def test_bad_groups(self):
        for lines in ([], [self.data[:-1]], [self.data, self.data[..., :-1]],
                      [np.full_like(self.data, np.nan)]):
            with self.assertRaises(ValueError):
                basis_and_contrast(lines)

    def test_closed_set(self):
        with tempfile.TemporaryDirectory() as root:
            files = []
            for i, portrait in enumerate(PROFILES):
                path = Path(root) / f"{i}.npz"
                np.savez(path, text="Sure", portrait=portrait, labels=list(STYLES),
                         activations=self.data[i])
                files.append(path)
            result, = load_lines(reversed(files))
            np.testing.assert_array_equal(result, self.data)
            for group in (files[:-1], files + files[:1]):
                with self.assertRaises(ValueError):
                    list(load_lines(group))
