# SPDX-License-Identifier: Apache-2.0
"""Small CPU checks. Run from this directory with python -m unittest."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from export_axes import demo_groups, estimate, export, laughter, read_group


class ExportTests(unittest.TestCase):
    def test_paired_mean_and_layer_order(self):
        # Independently compute the full mean before selecting any coordinates.
        names = np.array(["conversation", "test", "other"])
        groups = []
        for seed in (4, 17, 31):
            rng = np.random.default_rng(seed)
            x = rng.integers(-40, 40, (3, 3, 28, 4)).astype(np.float32)
            groups.append((names, x))
        original = np.stack([x for _, x in groups])
        reference = (original - original[:, :1]).mean(axis=0)
        bank = estimate(iter(groups))
        np.testing.assert_array_equal(bank["conversation"], 0)
        for index, name in enumerate(names):
            for window, source in enumerate([0, 2]):
                want = reference[index, source, [8, 11, 14, 17, 20]]
                np.testing.assert_array_equal(bank[name][window], want)
        np.testing.assert_array_equal(np.stack([x for _, x in groups]), original)

    def test_one_gain_for_both_windows_and_all_layers(self):
        # Construct an asymmetric case where normalizing each layer would fail.
        bank = {k: np.zeros((2, 5, 2), np.float32)
                for k in ("sourire", "fragile", "enthousiasme", "appel")}
        bank["sourire"][1, 0, 0] = 3
        bank["sourire"][1, 4, 1] = 4
        bank["fragile"][1, 0, 0] = 20
        bank["enthousiasme"][0, 2, 1] = 5
        bank["appel"][0, 1, 0] = 10
        expected = np.zeros((2, 5, 2), np.float32)
        expected[1, 4, 1] = 4
        expected[0, 2, 1] = -1.2
        expected[0, 1, 0] = -2.1
        np.testing.assert_allclose(laughter(bank), expected * (1.61 * 5 / 4), rtol=1e-6)

    def test_demo_through_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            paths = []
            for i, (labels, x) in enumerate(demo_groups()):
                path = folder / f"group{i}.npz"
                np.savez(path, labels=labels, activations=x)
                paths.append(path)
            output = folder / "axes.npz"
            export(map(read_group, paths), output, add_rire=True)
            with np.load(output, allow_pickle=False) as data:
                self.assertEqual(set(data.files), {"suivi", "noms", "couches"})
                self.assertEqual(data["noms"].tolist(), [
                    "conversation", "sourire", "fragile", "enthousiasme", "appel", "rire"])
                self.assertEqual(data["couches"].tolist(), [8, 11, 14, 17, 20])
                axes = data["suivi"]
                self.assertEqual(axes.dtype, np.float32)
                self.assertEqual(axes.shape, (6, 2, 5, 2))
                np.testing.assert_array_equal(axes[1, :, 0], [[6, 8], [54, 72]])
                ratio = np.linalg.norm(axes[-1, 1]) / np.linalg.norm(axes[1, 1])
                self.assertAlmostEqual(float(ratio), 1.61, places=5)
            with self.assertRaises(FileExistsError):
                export(demo_groups(), output)

    def test_mismatches_and_invalid_inputs(self):
        names, x = next(demo_groups())
        bad = x.copy()
        bad[2, 0, 8, 1] = np.nan
        for labels, values in [
            (names[::-1], x), (names[[0, 1, 1, 3, 4]], x), (names, bad),
            (names, x[:4]), (names, x[:, :2]), (names, x[:, :, :20]),
            (names, x.astype(np.int32)), (names, x[..., :1]),
            (names[[0, 2, 1, 3, 4]], x),
        ]:
            with self.subTest(labels=labels, shape=values.shape):
                with self.assertRaises(ValueError):
                    estimate([(names, x), (labels, values)])
        with self.assertRaises(ValueError):
            estimate([])

    def test_invalid_mix(self):
        bank = estimate(demo_groups())
        bank["sourire"][1] = 0
        with self.assertRaises(ValueError):
            laughter(bank)
        with self.assertRaises(ValueError):
            laughter({**bank, "rire": bank["appel"]})
        with self.assertRaises(KeyError):
            laughter({"sourire": bank["sourire"]})


if __name__ == "__main__":
    unittest.main()
