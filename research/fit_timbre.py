# SPDX-License-Identifier: Apache-2.0
"""Estimate an irony offset while suppressing neutral portrait variation."""
from __future__ import annotations

from pathlib import Path
import numpy as np

if __package__:
    from .portrait_design import PROFILES, STYLES
else:
    from portrait_design import PROFILES, STYLES


def load_lines(paths):
    """Each line has one activation file per portrait with the same speech prefix."""
    by_line = {}
    for path in sorted(paths):
        with np.load(path, allow_pickle=False) as group:
            line, portrait = str(group["text"]), str(group["portrait"])
            if not line or portrait not in PROFILES or group["labels"].tolist() != list(STYLES):
                raise ValueError("Unexpected group metadata.")
            rows = by_line.setdefault(line, {})
            if portrait in rows:
                raise ValueError("Duplicate portrait for line.")
            rows[portrait] = group["activations"]
    for line in sorted(by_line):
        group = by_line.pop(line)
        if len(group) != len(PROFILES):
            raise ValueError("Missing portrait.")
        yield np.stack([group[desc] for desc in PROFILES])


def basis_and_contrast(lines):
    """Input layout is portrait, style, phase, layer, hidden coordinate."""
    portraits = contrasts = None
    count = 0
    for x in lines:
        if (x.ndim != 5 or x.shape[:4] != (len(PROFILES), len(STYLES), 2, 5)
                or not x.shape[-1] or x.dtype.kind != "f" or not np.isfinite(x).all()):
            raise ValueError("Invalid group.")
        if count == 0:
            portraits = np.zeros_like(x[:, 0], dtype=np.float64)
            contrasts = np.zeros_like(x[0], dtype=np.float64)
        if portraits.shape != x[:, 0].shape:
            raise ValueError("Mismatched hidden width.")
        neutral = x[:, 0].astype(np.float64)
        portraits += neutral - neutral.mean(0)
        contrasts += (x - neutral[:, None]).mean(0)
        count += 1
    if not count:
        raise ValueError("Missing calibration lines.")
    return portraits / count, dict(zip(STYLES, contrasts / count, strict=True))


def remove_portrait(axis, portraits, rank=8):
    """Fit a separate low-rank subspace per phase and decoder block."""
    if (axis.ndim != 3 or not axis.shape[-1] or portraits.shape[1:] != axis.shape or type(rank) is not int
            or not 1 <= rank < len(portraits) or not np.isfinite(axis).all()
            or not np.isfinite(portraits).all()):
        raise ValueError("Incompatible portrait basis.")
    residual = axis.astype(np.float64, copy=True)
    for phase, layer in np.ndindex(axis.shape[:2]):
        block = portraits[:, phase, layer].astype(np.float64)
        _, s, vt = np.linalg.svd(block, full_matrices=False)
        if s[0] <= 0:
            raise ValueError("No portrait variation.")
        basis = vt[:min(rank, int((s > s[0] * 1e-6).sum()))]
        v = residual[phase, layer]
        v -= (basis @ v) @ basis
    return residual


def scale(axis, reference, onset, later):
    """Match phase norms separately, allowing weaker onset than continuation."""
    def norms(x):
        return np.linalg.norm(x.reshape(2, -1), axis=1)
    if axis.ndim != 3 or axis.shape[0] != 2 or axis.shape != reference.shape:
        raise ValueError("Incompatible direction shapes.")
    src, target = norms(axis), norms(reference)
    if (axis.shape != reference.shape or not np.isfinite(src + target).all()
            or np.any(src <= 1e-7) or np.any(target <= 0)):
        raise ValueError("Degenerate direction.")
    gain = target * np.array([onset, later]) / src
    return np.ascontiguousarray(axis * gain[:, None, None], dtype="<f4")


def candidates(lines, standard, dry):
    portraits, styles = basis_and_contrast(lines)
    delivery = (0.40 * styles["wry"] + 0.45 * styles["skeptical"]
                + 0.15 * styles["deadpan"] - 0.50 * styles["sincere"])
    return {
        "wry": scale(remove_portrait(delivery, portraits), standard, 0.68, 0.98),
        "edge": scale(remove_portrait(0.55 * dry + 0.45 * delivery, portraits), standard, 0.75, 1.04),
    }


def main():
    import argparse
    if __package__:
        from .fit_english import read_reference, write
    else:
        from fit_english import read_reference, write
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Directory of portrait groups.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    # Studio keeps the reviewed Core SDK under its own core/ directory.
    root = Path(__file__).resolve().parents[1] / "core" / "cuenima_core"
    reference = read_reference(root / "nuances_en.npz")["ironique"]
    dry = read_reference(root / "irony_en.npz")["ironique"]
    files = list(args.folder.rglob("*.npz"))
    controls = candidates(load_lines(files), reference, dry)
    write(args.output, {"ironique": controls["wry"]})


if __name__ == "__main__":
    main()
