# SPDX-License-Identifier: Apache-2.0
"""Invariance and scaling checks using tiny synthetic hidden states."""
import unittest
from unittest.mock import Mock
import numpy as np

from capture_english import STYLES, _prompt
from fit_english import deadpan, estimate, fit, selected


class EnglishControls(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(41)
        self.group = (np.array(list(STYLES)), rng.standard_normal((32, 3, 28, 8), dtype=np.float32))
        self.norms = {k: rng.standard_normal((2, 5, 8), dtype=np.float32) for k in list(STYLES)[:26]}
        self.norms["conversation"][:] = 0

    def test_target_scaling_and_orientation(self):
        controls = selected([self.group], self.norms)
        flipped = selected([self.group], {k: -v for k, v in self.norms.items()})
        self.assertEqual(len(controls), 26)
        for key, v in controls.items():
            np.testing.assert_array_equal(v, flipped[key])
            relative = {"ironique": 1.22, "excuse": 1.23}.get(key, 1)
            norm = lambda x: np.linalg.norm(x.reshape(2, -1), axis=1)
            np.testing.assert_allclose(norm(v), norm(self.norms[key]) * relative, rtol=1e-6)

    def test_dry_scaling(self):
        contrasts = estimate([self.group])
        ref = self.norms["ironique"]
        output = deadpan(contrasts, ref)
        np.testing.assert_allclose(np.linalg.norm(output.reshape(2, -1), axis=1),
                                   1.35 * np.linalg.norm(ref.reshape(2, -1), axis=1), rtol=1e-6)
        with self.assertRaises(ValueError):
            deadpan(contrasts, np.zeros_like(ref))

    def test_selection(self):
        styles = selected(iter([self.group]), self.norms)
        for variant, key in [("contrast", "ironique"), ("bold", "excuse")]:
            np.testing.assert_array_equal(styles[key], fit([self.group], self.norms, variant)[key])
        with self.assertRaises(ValueError):
            fit([self.group], self.norms, "unknown")

    def test_zero_contrast_rejected(self):
        labels, v = self.group
        v[1:] = v[0]
        with self.assertRaises(ValueError):
            selected([(labels, v)], self.norms)

    def test_capture_restores_private_talker(self):
        api = Mock()
        old = api.model.talker.generate = Mock()
        api.model.generate.side_effect = lambda **kwargs: api.model.talker.generate(inputs_embeds="expected")
        self.assertEqual(_prompt(api, "Sure", "Dry")["inputs_embeds"], "expected")
        self.assertIs(api.model.talker.generate, old)
        api.model.generate.side_effect = RuntimeError("failed")
        with self.assertRaises(RuntimeError):
            _prompt(api, "Sure", "Dry")
        self.assertIs(api.model.talker.generate, old)
