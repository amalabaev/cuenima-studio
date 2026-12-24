# SPDX-License-Identifier: Apache-2.0
"""Repeat a tracked line. Vary the reaction dose, seed or both after the opening."""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import isfinite, log10

from ._audition import Reading, Take, _check_direction
from ._plan import FRAME_RATE
from ._render import generate
from ._qwen import _reserve
from ._review import review_gaps
from ._tracking import Trace

_SR = 24000


class RetakeError(ValueError):
    """No shared, reliable edit point. Keep the original performance."""


@dataclass(frozen=True, slots=True)
class Retake:
    """The take keeps the opening seed. Store continuation_seed for replay."""
    take: Take
    continuation_seed: int | None
    decoder_frame: int
    preserved_samples: int
    fade_samples: int
    replay_error_db: float

    @property
    def preserved_s(self) -> float:
        return self.preserved_samples / self.take.sample_rate


def _point(source):
    if not isinstance(source, Take) or not isinstance(source.reading, Reading):
        raise TypeError("Use the original Take returned by audition.")
    _check_direction(source.reading.plan)
    if source.sample_rate != _SR or not source.reading.plan.pivot:
        raise ValueError("Expected a 24 kHz English reading with a pivot.")
    if type(source.reading.seed) is not int or not 0 <= source.reading.seed < 2**63:
        raise ValueError("Invalid original seed.")
    if not isinstance(source.trace, Trace) or source.trace.mode != "tracking":
        raise RetakeError("A tracked word transition is required.")
    hit = source.trace.passage_s
    if type(hit) not in (int, float) or not isfinite(hit) or not 0 < hit < len(source.samples) / _SR:
        raise RetakeError("Missing or invalid pivot time.")
    gaps = review_gaps(source.samples, _SR, minimum_s=.14)
    nearby = [(a, b) for a, b in gaps if abs(b - hit) <= .50 and a >= .36]
    if not nearby:
        # The tracker can cross inside a sustained silence before the next
        # token is audible. Only use the pause containing that crossing.
        nearby = [(a, b) for a, b in gaps if .36 <= a <= hit <= b and b - hit <= .80 and b - a <= 1.25]
    if not nearby:
        raise RetakeError("No clear pause near the tracked word.")
    left, right = min(nearby, key=lambda gap: abs(gap[1] - hit))
    target = min(right - .05, left + min(.15, .5 * (right - left)))
    frame = max(3, round(target * FRAME_RATE))
    if not left < frame / FRAME_RATE < right:
        raise RetakeError("Cannot fit a decoder frame within the pause.")
    return frame, round(left * _SR)


def _samples(samples):
    import numpy as np
    x = np.asarray(samples)
    if (x.ndim != 1 or x.dtype.kind != "f" or not .35 * _SR <= len(x) <= 16 * _SR
            or not np.isfinite(x).all() or np.max(np.abs(x)) > 1.):
        raise ValueError("Expected finite 24 kHz mono float audio within full scale.")
    return x


def _join(source, fresh, frame, pause):
    """Use the exact recorded prefix. Crossfade only within shared quiet frames."""
    import numpy as np
    a, b = _samples(source), _samples(fresh)
    stop = round(frame * _SR / FRAME_RATE)
    if min(len(a), len(b)) < stop + 2400:
        raise RetakeError("Replay ended before the continuation.")
    # The upstream tokenizer can trim a one-sample difference at its prompt
    # boundary. Compare the shared prefix, allowing only a tiny alignment error.
    original = a[2:pause].astype(np.float64)
    norm = float(np.linalg.norm(original))
    if norm < .01:
        raise RetakeError("The retained opening has no usable signal.")
    error = min(float(np.linalg.norm(original - b[2+i:pause+i])) for i in range(-2, 3)) / norm
    db = 20 * log10(max(1e-9, error))
    if db > -20:
        raise RetakeError("Replay differs before the requested change. Check the model, prompt and seed.")

    # Look for the quietest common 30 ms. Keep 10 ms clear of both ends.
    width = 720
    def levels(x):
        blocks = x[:len(x) // 240 * 240].reshape(-1, 240).astype(np.float64)
        rms = np.sqrt(np.mean(blocks ** 2, axis=1))
        return rms / max(.001, float(np.quantile(rms, .95)) * .08)

    left, right = levels(a), levels(b)
    options = []
    for i in range(pause // 240 + 1, stop // 240 - 3):
        options.append((max(left[i:i + 3].max(), right[i:i + 3].max()), i * 240))
    if not options or min(options)[0] > 1:
        raise RetakeError("No shared quiet frames. Keep the original.")
    _, start = min(options)
    end = start + width
    window = .5 - .5 * np.cos(np.linspace(0, np.pi, width))
    result = b.astype(np.result_type(a, b), copy=True)
    result[:start] = a[:start]
    result[start:end] = a[start:end] * (1 - window) + b[start:end] * window
    return result, start, width, db


def _check_ending(source, result, start):
    """Veto gross duration changes in active speech. Leave room for silent reactions."""
    import numpy as np
    from ._listening import _Unusable, _activity

    def active_frames(samples):
        x = np.asarray(samples[start:], dtype=np.float32)
        if len(x) < 4800:
            raise RetakeError("The reaction is too short to check.")
        try:
            return int(_activity(x)[0].sum())
        except _Unusable as exc:
            raise RetakeError("Not enough speech in the reaction.") from exc

    old, new = active_frames(source), active_frames(result)
    # Count 10 ms speech frames, excluding silences. A prominent hesitation
    # may lengthen the recording without producing extra spoken material.
    if abs(new - old) >= 40 and not .56 <= new / old <= 1.70:
        raise RetakeError("Large change in active speech after the pause. Check for missing or repeated words.")


def retake(api, prompt, source: Take, *, reset_seed, seed: int | None = None,
           reaction_intensity: float | None = None) -> Retake:
    """Vary a tracked ending on a dedicated 1.7B worker, preserving the original lead-in.

    This reruns a complete decoding pass and verifies the opening against
    the previous recording. Model, prompt, spoken text and sampling settings
    must match. Supply a continuation seed or a new reaction_intensity.
    Omit seed to keep the RNG stream uninterrupted. The new ending still
    needs a listening and timbre check. Always start from the original.
    """
    if not callable(reset_seed):
        raise TypeError("Pass the same RNG reset function as for audition.")
    if seed is not None and (type(seed) is not int or not 0 <= seed < 2**63):
        raise ValueError("Choose an integer continuation seed.")
    if not isinstance(source, Take):
        raise TypeError("Expected a Take.")
    _samples(source.samples)
    frame, pause = _point(source)
    if seed == source.reading.seed:
        raise ValueError("Use a different continuation seed.")
    plan = source.reading.plan
    if reaction_intensity is not None:
        plan = replace(plan, reaction_intensity=reaction_intensity)
    prior = source.reading.plan.reaction_intensity
    if seed is None and (reaction_intensity is None
                         or plan.reaction_intensity == (plan.intensity if prior is None else prior)):
        raise ValueError("Change the reaction dose or provide a continuation seed.")
    layers = api.model.talker.model.layers
    if len(layers) != 28:
        raise ValueError("Expected the 1.7B Base decoder.")
    count = 0

    def switch(module, args, output):
        nonlocal count
        if seed is not None and count == frame:
            reset_seed(seed)
        count += 1

    with _reserve(api):
        reset_seed(source.reading.seed)
        handle = layers[-1].register_forward_hook(switch)
        try:
            (outputs, sr), trace = generate(api, prompt, plan, live=True)
        finally:
            handle.remove()
    if (len(outputs) != 1 or sr != _SR or trace.mode != "tracking" or trace.passage_s is None
            or count <= frame or count != trace.steps):
        raise RetakeError("Could not verify the new path through the pivot.")
    samples, start, width, drift = _join(source.samples, outputs[0], frame, pause)
    _check_ending(source.samples, samples, start)
    tag = f"retake-{seed}" if seed is not None else "replay"
    if reaction_intensity is not None:
        tag += f"-reaction-{plan.reaction_intensity:g}"
    reading = Reading(tag, plan, source.reading.seed)
    return Retake(Take(reading, samples, sr, trace), seed, frame, start, width, round(drift, 3))
