# SPDX-License-Identifier: Apache-2.0
"""Fit English controls from matched VoiceDesign group archives on CPU."""
from __future__ import annotations

from pathlib import Path

import numpy as np

if __package__:
    from .export_axes import LAYERS, estimate, read_group
else:
    from export_axes import LAYERS, estimate, read_group


def fit(groups, reference, method="contrast"):
    """The reference supplies scalar phase norms only. Every coordinate is estimated in English."""
    if method not in ("plain", "contrast", "bold"):
        raise ValueError("Invalid recipe.")
    return _compose(estimate(groups), reference, method)


def _compose(learned, reference, method):
    if not set(reference) <= set(learned):
        raise ValueError("Missing English directions.")
    if method != "plain":
        irony = (learned["ironique"] + learned["irony_2"] + learned["irony_3"]) / 3
        shy = (learned["excuse"] + learned["awkward_2"] + learned["awkward_3"]) / 3
        learned["ironique"] = irony - 0.55 * learned["sincere"]
        learned["excuse"] = shy - 0.55 * learned["confident"]
    if method == "bold":
        learned["ironique"] = (0.75 * learned["irony_3"] + 0.25 * learned["irony_2"]
                               - 0.70 * learned["sincere"])
        learned["excuse"] = (0.6 * learned["awkward_3"] + 0.4 * learned["awkward_2"]
                              - 0.65 * learned["confident"])
    out = {}
    for name, ref in reference.items():
        v = learned[name]
        if ref.shape != v.shape or not np.isfinite(ref).all():
            raise ValueError("Invalid reference.")
        if name == "conversation":
            if np.any(v) or np.any(ref):
                raise ValueError("Expected neutral zeros.")
            out[name] = v
            continue
        target = np.linalg.norm(ref.reshape(2, -1), axis=1)
        current = np.linalg.norm(v.reshape(2, -1), axis=1)
        if not (target > 0).all() or not (current > 0).all():
            raise ValueError("Degenerate direction.")
        strength = 1.0
        if method == "contrast":
            strength = {"ironique": 1.22, "excuse": 1.10}.get(name, 1.0)
        elif method == "bold":
            strength = {"ironique": 1.48, "excuse": 1.23}.get(name, 1.0)
        out[name] = np.ascontiguousarray(v * (strength * target / current)[:, None, None], dtype="<f4")
        if not np.isfinite(out[name]).all():
            raise ValueError("Invalid output.")
    return out


def selected(groups, reference):
    """One recipe for the complete bank. The dev utterances are separate from testing."""
    # Keep one running float32 mean. Reuse it for both contrast recipes.
    learned = estimate(groups)
    controls = _compose(learned.copy(), reference, "contrast")
    controls["excuse"] = _compose(learned.copy(), reference, "bold")["excuse"]
    return controls


def write(path, controls):
    with Path(path).open("xb") as stream:
        np.savez_compressed(stream, suivi=np.stack(list(controls.values())),
                            noms=np.array(list(controls), dtype="<U12"),
                            couches=np.array(LAYERS, dtype="<i4"))


def read_reference(path):
    with np.load(path, allow_pickle=False) as source:
        if tuple(source["couches"]) != LAYERS:
            raise ValueError("Layer mismatch.")
        return dict(zip(source["noms"].tolist(), source["suivi"], strict=True))


def deadpan(learned, baseline):
    """A drier alternative, synthesized only from English paired differences."""
    vec = (0.65 * learned["irony_2"] + 0.35 * learned["ironique"]
           - 0.58 * learned["sincere"] + 0.22 * learned["fatigue"])
    norm = lambda x: np.linalg.norm(x.reshape(2, -1), axis=1)
    src, target = norm(vec), norm(baseline)
    if not (src > 0).all() or not (target > 0).all() or not np.isfinite(src + target).all():
        raise ValueError("Degenerate dry alternative.")
    return np.ascontiguousarray(vec * (1.35 * target / src)[:, None, None], dtype="<f4")


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups", type=Path, nargs="+")
    # Studio keeps the reviewed Core SDK under its own core/ directory.
    parser.add_argument("--reference", type=Path, default=Path(__file__).resolve().parents[1] / "core" / "cuenima_core/nuances.npz")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dry-only", action="store_true", help="Estimate only the experimental irony axis.")
    args = parser.parse_args()
    groups = map(read_group, sorted(args.groups))
    reference = read_reference(args.reference)
    if args.dry_only:
        controls = {"ironique": deadpan(estimate(groups), reference["ironique"])}
    else:
        controls = selected(groups, reference)
    write(args.output, controls)


if __name__ == "__main__":
    main()
