# SPDX-License-Identifier: Apache-2.0
"""Experimental audition of one English line. NumPy is loaded only for audio use."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import median

try:
    import numpy as np
except ImportError as exc:
    raise ImportError("Audition needs NumPy in the host's Qwen environment.") from exc

from ._audition import Audition, Review, Take

_AXIS = "4f2c5852fdcf3a6c929213ed1685b886b24b4796e3d44766928c930aa421f0e3"
_SR = 24_000
_STEP = 240       # 10 ms analysis hop
_WIDTH = 110      # 1.1 s local checks
_DIM = 2048


@lru_cache(maxsize=1)
def _axis():
    path = Path(__file__).with_name("audition_en.npy")
    if not path.is_file() or path.stat().st_size != 8320:
        raise ValueError("Missing or invalid English audition coefficients.")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != _AXIS:
        raise ValueError("English audition coefficients have changed.")
    weights = np.load(BytesIO(raw), allow_pickle=False)
    if weights.shape != (_DIM,) or weights.dtype != "<f4" or not np.isfinite(weights).all():
        raise ValueError("Invalid English audition coefficients.")
    weights.flags.writeable = False
    return weights


def _unit(value):
    if hasattr(value, "detach"):
        value = value.detach().float().cpu().numpy()
    a = np.asarray(value)
    if a.shape != (_DIM,) or a.dtype.kind != "f" or not np.isfinite(a).all():
        raise ValueError("Expected one finite Qwen 1.7B speaker descriptor of width 2048.")
    a = a.astype(np.float64)
    norm = float(np.linalg.norm(a))
    if norm < 1e-8 or not np.isfinite(norm):
        raise ValueError("Invalid speaker descriptor norm.")
    return a / norm


def preflight(api, prompt):
    encoder = getattr(getattr(api, "model", None), "extract_speaker_embedding", None)
    portrait = getattr(prompt, "ref_spk_embedding", None)
    if not callable(encoder) or portrait is None:
        raise TypeError("Use Qwen3-TTS Base and a single clone prompt with a speaker embedding.")
    _axis()
    return encoder, _unit(portrait)


class _Unusable(ValueError):
    """Audio defect confined to one recording. Model and adapter errors propagate."""


@dataclass(slots=True)
class _Evidence:
    take: Take
    whole: np.ndarray
    first: np.ndarray
    last: np.ndarray
    active: float
    first_start: float
    end_start: float
    gap: float
    interior: float
    interior_at: float | None
    background: bool
    register: float | None


def _activity(x):
    count = len(x) // _STEP
    rms = np.sqrt(np.mean(x[:count * _STEP].reshape(count, _STEP) ** 2, axis=1))
    threshold = max(.001, float(np.quantile(rms, .95)) * .08)
    # A 30 ms minimum run suppresses isolated clicks.
    starts = np.flatnonzero(np.convolve((rms > threshold).astype(int), [1, 1, 1], mode="valid") >= 3)
    mask = np.zeros(count, dtype=bool)
    for offset in range(3):
        mask[starts + offset] = True
    frames = np.flatnonzero(mask)
    if len(frames) < 20:
        raise _Unusable("too-little-speech")
    a = max(0, int(frames[0]) - 4)
    b = min(count, int(frames[-1]) + 5)
    gap = float(np.max(np.diff(frames)) - 1) / 100
    # Sustained room sound in long lead-ins deserves a listen. A single
    # breath does not usually raise the quieter third of the entire prefix.
    background = (a >= 16 and np.quantile(rms[:a - 4], .35) >
                  np.quantile(rms, .88) * .0014)
    return mask, a, b, gap, bool(background)


def _register(x, mask, start):
    """Coarse opening register in semitones. Do not synthesize or shift pitch."""
    # Use up to 700 ms of the opening, downsample frame locations to 20 ms.
    centers = np.flatnonzero(mask[start:start + 70])[::2] + start
    mids = centers * _STEP + _STEP // 2
    half = 600
    mids = mids[(mids >= half) & (mids + half <= len(x))]
    if len(mids) < 5:
        return None
    frames = np.lib.stride_tricks.sliding_window_view(x, half * 2)[mids - half].astype(np.float64)
    frames -= frames.mean(axis=1, keepdims=True)
    spectrum = np.fft.rfft(frames, n=2048, axis=1)
    ac = np.fft.irfft(np.abs(spectrum) ** 2, n=2048, axis=1)
    energy = np.column_stack((np.zeros(len(mids)), (frames * frames).cumsum(axis=1)))
    lags = np.arange(47, 375)
    local = energy[:, -1:] - energy[:, lags] + energy[:, 2 * half - lags]
    corr = 2 * ac[:, lags] / np.maximum(1e-20, local)
    strip = corr[:, 1:-1]
    peaks = np.where((strip > .70) & (strip >= corr[:, :-2]) & (strip > corr[:, 2:]), strip, -1.)
    best = peaks.max(axis=1)
    offsets = np.argmax(peaks >= best[:, None] - .06, axis=1)
    periods = lags[1:-1][offsets[best > 0]]
    if len(periods) < 5:
        return None
    return float(12 * np.log2(_SR / np.median(periods) / 100))


def _inside(mask, a, b):
    # Overlap adjacent checks. Avoid windows containing mostly pauses.
    if b - a > _WIDTH + 60:
        count = 2 + (b - a - _WIDTH - 1) // 60
        for i in np.linspace(a, b - _WIDTH, num=count)[1:-1]:
            start = int(round(i))
            if mask[start:start + _WIDTH].sum() >= 38:
                yield start


def _measure(take, encoder, portrait):
    x = np.asarray(take.samples)
    if x.ndim != 1 or x.dtype.kind != "f":
        raise ValueError("Use mono float samples in [-1, 1].")
    if not .35 * _SR <= len(x) <= 16 * _SR:
        raise _Unusable("unsupported-duration")
    if not np.isfinite(x).all():
        raise _Unusable("non-finite")
    if np.max(np.abs(x)) > 1 or np.count_nonzero(np.abs(x) >= .99996) > 3:
        raise _Unusable("overload")
    # Isolate the caller's samples even if a third-party encoder writes to its input.
    x = np.array(x, dtype=np.float32, copy=True)
    mask, a, b, gap, background = _activity(x)

    def extract(part):
        return _unit(encoder(audio=part.copy(), sr=_SR))

    whole = extract(x)
    start, end = a * _STEP, b * _STEP
    first = extract(x[start:min(end, start + _WIDTH * _STEP)])
    last = first if b - a <= _WIDTH else extract(x[end - _WIDTH * _STEP:end])
    interior, interior_at = 0., None
    for offset in _inside(mask, a, b):
        part = extract(x[offset * _STEP:(offset + _WIDTH) * _STEP])
        # Compare agreement with the two ends to their agreement with
        # each other. Also check for drift from the original portrait.
        edges = (first + last) * .5
        distance = (edges - part) @ edges + .5 * ((whole - part) @ portrait)
        if distance > interior:
            interior, interior_at = float(distance), offset / 100
    return _Evidence(take, whole, first, last, float(mask.sum()) / 100,
                     a / 100, max(a, b - _WIDTH) / 100, gap, interior, interior_at, background,
                     _register(x, mask, a))


def _clamp(x):
    return min(1., max(0., x))


def _review(e, control, ref, anchor, short, trust, performance):
    issues, warnings = [], []
    check = None
    whole = float(e.whole @ ref)
    start, end = float(e.first @ ref), float(e.last @ ref)
    weakest = min(start, end)
    drift = anchor - whole
    neutral = float(e.whole @ control.whole) if control else None
    agreement = neutral if neutral is not None else 1.
    edge_agreement = min(float(e.first @ control.first), float(e.last @ control.last)) if control else 1.
    ratio = e.active / control.active if control and trust > .5 else 1.

    if whole < .965 - .018 * short or drift > .017 + .008 * short:
        issues.append("portrait-drift")
    if trust > .5 and agreement < .976 - .014 * short:
        issues.append("control-drift")
    if weakest < .94 or (trust > .5 and edge_agreement < .945 - .009 * short):
        issues.append("edge-drift")
        check = e.first_start if start <= end else e.end_start
    if e.interior >= .042:
        (issues if e.interior >= .060 else warnings).append("interior-drift")
        if check is None:
            check = e.interior_at
    if e.gap > 1.25:
        issues.append("excessive-gap")
    elif e.gap >= .8:
        warnings.append("long-gap")
    if not .56 <= ratio <= 1.88:
        issues.append("speech-duration")
    shift = 0.
    if (trust > .5 and control and control.register is not None and e.register is not None):
        shift = abs(e.register - control.register)
        if shift > 7:
            warnings.append("opening-register")
            if check is None:
                check = e.first_start
    if e.background:
        warnings.append("check-lead-in")
    if e.take.reading.plan.pivot and (not e.take.trace or e.take.trace.passage_s is None):
        warnings.append("unconfirmed-pivot")

    # Heuristics for this encoder, not a speaker verification threshold.
    # Keep some freedom for acting within the cluster of plausible voices.
    identity = .60 * (whole - 1) + .16 * (weakest - 1)
    identity += trust * (.55 * (agreement - 1) + .20 * (edge_agreement - 1))
    penalty = 46 * max(0., drift - .004) + 23 * max(0., .954 - weakest)
    penalty += trust * (50 * max(0., .990 - .006 * short - agreement)
                        + 14 * max(0., .974 - edge_agreement))
    penalty += 1.5 * max(0., e.gap - .72) + 1.6 * max(0., ratio - 1.16) + 1.4 * max(0., .82 - ratio)
    penalty += 25 * max(0., e.interior - .039) + (.24 if e.background else 0.)
    # Short pitch tracks can contain octave errors. This is a capped
    # preference, never a veto or a request to alter the recorded pitch.
    penalty += min(.55, .10 * max(0., shift - 7))
    score = performance + 100 * identity - penalty
    return Review(e.take, score, performance, whole, neutral, start, end,
                  e.gap, check, tuple(issues), tuple(warnings))


def _rank(control, rows, ref):
    """Use relative evidence. Relax global checks for very short responses."""
    short = _clamp((1.60 - median(e.active for e in rows)) / .95)
    best = max(float(e.whole @ ref) for e in rows)
    similarity = float(control.whole @ ref) if control else -1.
    trust = min(_clamp((similarity - .966 + .017 * short) / .008),
                _clamp((similarity - best + .018) / .010))
    anchor = max(best, similarity)
    # The projection is a preference signal for a fixed speaker and line.
    # Subtract the batch mean to avoid implying any absolute irony scale.
    weights = _axis()
    cues = [float((.8 * e.whole + .2 * e.first) @ weights) for e in rows]
    center = sum(cues) / len(cues)
    reviews = [_review(e, control, ref, anchor, short, trust, cue - center)
               for e, cue in zip(rows, cues, strict=True)]
    return reviews, trust


def listen(api, prompt, control, directed):
    encoder, ref = preflight(api, prompt)
    warnings, reviews, rows = [], [], []
    try:
        base = _measure(control, encoder, ref)
    except _Unusable as exc:
        base = None
        warnings.append("control-" + str(exc))
    for take in directed:
        try:
            rows.append(_measure(take, encoder, ref))
        except _Unusable as exc:
            reviews.append(Review(take, None, None, None, None, None, None, None, None, (str(exc),)))
    if rows:
        compared, trust = _rank(base, rows, ref)
        reviews.extend(compared)
        if trust <= .5:
            warnings.append("weak-control")
    reviews.sort(key=lambda r: (not r.eligible, -(r.score if r.score is not None else -float("inf"))))
    if not reviews[0].eligible:
        warnings.append("no-safe-selection")
    elif sum(r.eligible for r in reviews) == 1:
        warnings.append("only-one-eligible")
    elif reviews[0].score - reviews[1].score < .12:
        warnings.append("close-call")
    return Audition(control, tuple(reviews), tuple(warnings))
