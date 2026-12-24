# SPDX-License-Identifier: Apache-2.0
"""Estimate Qwen3-TTS control directions from matched talker activations."""

import argparse
from pathlib import Path
from zipfile import BadZipFile

import numpy as np


LAYERS = (8, 11, 14, 17, 20)


def read_group(path):
    """Each archive contains every style for a single fixed speaker and line."""
    with np.load(path, allow_pickle=False) as data:
        return data["labels"], data["activations"]


def demo_groups():
    """Two invented speaker/line groups with two hidden coordinates each."""
    labels = np.array(["conversation", "sourire", "fragile", "enthousiasme", "appel"])
    offsets = np.array([[0, 0], [3, 4], [1, 0], [0, 1], [1, 1]], dtype=np.float32)
    layers = np.arange(1, 29, dtype=np.float32)
    for baseline, strength in [(20, 1), (-8, 3)]:
        x = np.full((5, 3, 28, 2), baseline, dtype=np.float32)
        delta = strength * offsets[:, None, :]
        x[:, 0] += delta
        x[:, 1] += 100 * delta  # Deliberately large, excluded from the export.
        x[:, 2] += delta * layers[:, None]
        yield labels, x


def estimate(groups):
    """Average paired contrasts, giving each speaker/line group equal weight."""
    names = None
    total = None
    for count, (labels, x) in enumerate(groups, start=1):
        if labels.ndim != 1 or labels.dtype.kind != "U" or len(labels) < 2:
            raise ValueError("labels must be a Unicode vector with at least two styles")
        if labels[0] != "conversation" or len(set(labels)) != len(labels):
            raise ValueError("use unique labels with conversation first")
        if any(not label.strip() for label in labels):
            raise ValueError("empty style label")
        if x.ndim != 4 or x.shape[:3] != (len(labels), 3, 28) or not x.shape[-1]:
            raise ValueError("expected activations of shape (styles, 3, 28, width)")
        if x.dtype.kind != "f" or not np.isfinite(x).all():
            raise ValueError("activations must be finite floating-point values")

        # Broadcast the two window indices against the five layer indices.
        chosen = x[:, [[0], [2]], LAYERS].astype(np.float32, copy=False)
        if total is None:
            names = labels.copy()
            total = np.zeros_like(chosen)
        elif not np.array_equal(labels, names) or chosen.shape != total.shape:
            raise ValueError("all groups must share label order and hidden width")
        chosen -= chosen[[0]]
        total += chosen

    if total is None:
        raise ValueError("at least one group is required")
    total /= count
    if not np.isfinite(total).all():
        raise ValueError("contrast overflow in float32")
    return dict(zip(names.tolist(), total))


def laughter(bank):
    """Reproduce the experimental sourire2 mix exported under the name rire."""
    if "rire" in bank:
        raise ValueError("rire already exists")
    smile = bank["sourire"]
    mix = (smile - 0.15 * bank["fragile"] - 0.24 * bank["enthousiasme"]
           - 0.21 * bank["appel"])
    # One continuation norm across all five layers. Apply the same gain to onset.
    reference = float(np.linalg.norm(smile[1]))
    norm = float(np.linalg.norm(mix[1]))
    if not (0 < reference < np.inf and 0 < norm < np.inf):
        raise ValueError("rire needs nonzero finite continuation norms")
    return (mix * (1.61 * reference / norm)).astype(np.float32)


def export(groups, output, *, add_rire=False):
    """Write a new research archive. Leave any existing file untouched."""
    with np.errstate(over="raise", invalid="raise"):
        bank = estimate(groups)
        if add_rire:
            bank["rire"] = laughter(bank)
        axes = np.stack(list(bank.values()))
        if not np.isfinite(axes).all():
            raise ValueError("non-finite output")
    with Path(output).open("xb") as stream:
        np.savez_compressed(stream, suivi=axes, noms=np.array(list(bank)),
                            couches=np.array(LAYERS, dtype=np.int64))
    return axes.shape


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("groups", type=Path, nargs="*", help="one NPZ per matched group")
    parser.add_argument("--demo", action="store_true", help="use tiny synthetic groups")
    parser.add_argument("--add-rire", action="store_true", help="append the laughter mix")
    parser.add_argument("-o", "--output", type=Path, required=True, help="new output NPZ")
    args = parser.parse_args()
    if args.demo == bool(args.groups):
        parser.error("supply either --demo or one or more group archives")
    groups = demo_groups() if args.demo else map(read_group, args.groups)
    try:
        shape = export(groups, args.output, add_rire=args.add_rire)
    except (OSError, ValueError, KeyError, TypeError, FloatingPointError, BadZipFile) as exc:
        parser.error(str(exc))
    print(f"{args.output}  suivi {shape}  float32")


if __name__ == "__main__":
    main()
