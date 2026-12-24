# SPDX-License-Identifier: Apache-2.0
"""Fit one within-line preference axis from synthetic English performances.

Inputs are locally prepared groups, each with one fixed sentence and speaker.
The output is a regression coefficient vector. Nothing is written to Qwen.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np


def _directions(x):
    a = np.asarray(x)
    if a.ndim != 2 or a.dtype.kind != "f" or not np.isfinite(a).all():
        raise ValueError("Expected a matrix of finite floating-point descriptors.")
    a = a.astype(np.float64)
    norms = np.linalg.norm(a, axis=1, keepdims=True)
    if np.any(norms < 1e-8) or not np.isfinite(norms).all():
        raise ValueError("Zero or invalid descriptor.")
    return a / norms


def fit(groups):
    """Fit a regularized linear regressor in the smaller, observation space."""
    rows, targets = [], []
    for whole, onset, scores in groups:
        full, first = _directions(whole), _directions(onset)
        y = np.asarray(scores)
        if (len(full) < 2 or full.shape != first.shape or full.shape[1] == 0
                or (rows and full.shape[1] != rows[0].shape[1])
                or y.shape != (len(full),) or y.dtype.kind not in "fiu"
                or not np.isfinite(y).all() or y.min() < 0 or y.max() > 4):
            raise ValueError("Expected matching takes and preference ratings from 0 to 4.")
        x = 0.8 * full + 0.2 * first
        rows.append(x - x.mean(axis=0))
        y = y.astype(np.float64)
        targets.append((y - y.mean()) / max(1.0, float(y.std())))
    if not rows:
        raise ValueError("No groups.")
    design, ratings = np.concatenate(rows), np.concatenate(targets)
    gram = design @ design.T
    penalty = float(gram.diagonal().mean())
    if penalty < 1e-10:
        raise ValueError("No useful variation between takes.")
    dual = np.linalg.solve(gram + penalty * np.eye(len(gram)), ratings)
    axis = design.T @ dual
    if not np.isfinite(axis).all() or np.linalg.norm(axis) < 1e-8:
        raise ValueError("Preferences do not identify a direction.")
    return axis.astype("<f4")


def read_groups(paths):
    for path in sorted(paths):
        with np.load(path, allow_pickle=False) as data:
            if sorted(data.files) != ["onset", "ratings", "whole"]:
                raise ValueError("Each group needs whole, onset and ratings only.")
            yield data["whole"], data["onset"], data["ratings"]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("groups", nargs="+", type=Path)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    if args.output.suffix != ".npy":
        cli.error("Expected a .npy output.")
    coeffs = fit(read_groups(args.groups))
    if coeffs.shape != (2048,):
        cli.error("This runtime expects 2,048 coordinates.")
    with args.output.open("xb") as out:
        np.save(out, coeffs, allow_pickle=False)


if __name__ == "__main__":
    main()
