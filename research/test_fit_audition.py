# SPDX-License-Identifier: Apache-2.0
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from fit_audition import fit, read_groups


class TestAuditionFit(unittest.TestCase):
    @staticmethod
    def example():
        a = np.array([[1., 0., -1.], [1., 0., 0.], [1., 0., 1.]])
        b = np.array([[0., 2., -.4], [0., 2., 0.], [0., 2., .4]])
        return [(a, a * 10, [0, 1, 2]), (b, b * .5, [2, 3, 4])]

    def test_ignores_group_offsets_and_volume(self):
        g = self.example()
        coeff = fit(g)
        self.assertEqual(coeff.dtype, np.dtype("<f4"))
        self.assertGreater(coeff[2], 0)
        np.testing.assert_allclose(coeff[:2], 0., atol=1e-7)
        changed = [(a * 3, b * .75, [1, 2, 3]) for a, b, _ in reversed(g)]
        np.testing.assert_allclose(coeff, fit(changed), atol=1e-7)

    def test_order_and_reversed_ratings(self):
        g = self.example()
        permuted = [(a[::-1], b[::-1], y[::-1]) for a, b, y in g]
        np.testing.assert_allclose(fit(g), fit(permuted), atol=1e-12)
        reversed_scores = [(a, b, y[::-1]) for a, b, y in g]
        np.testing.assert_allclose(-fit(g), fit(reversed_scores), atol=1e-12)

    def test_bad_data(self):
        a, b, y = self.example()[0]
        for bad in [[], [(a, b, [1, 1, 1])], [(a, b, y[:2])], [(a, b, [0, 1, 5])],
                    [(a, b, [0, 1, np.nan])], [(a, b[:, :2], y)], [(a, 0 * b, y)],
                    [(a * np.nan, b, y)], [(a.astype("i"), b, y)], [(a[:1], b[:1], [1])],
                    [(a, b, y), (a[:, :2], b[:, :2], y)]]:
            with self.assertRaises(ValueError):
                fit(bad)

    def test_group_schema(self):
        a, b, y = self.example()[0]
        with TemporaryDirectory() as folder:
            p = Path(folder) / "g.npz"
            np.savez(p, whole=a, onset=b, ratings=y)
            np.testing.assert_allclose(fit(read_groups([p])), fit([(a, b, y)]))
            np.savez(p, whole=a, onset=b, ratings=y, text="extraneous")
            with self.assertRaises(ValueError):
                fit(read_groups([p]))
            np.savez(p, whole=a.astype(object), onset=b, ratings=y)
            with self.assertRaises(ValueError):
                fit(read_groups([p]))
