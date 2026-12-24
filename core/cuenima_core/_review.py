# SPDX-License-Identifier: Apache-2.0
"""Inspect pauses in a mono waveform and optionally retime a selected gap."""
from __future__ import annotations

from collections.abc import Iterable
import math


def review_gaps(samples: Iterable[float], sample_rate: int, *, minimum_s=0.8):
    """Return (gap start, sound restart) pairs in seconds for manual review.

    Measure non-overlapping 10 ms frames relative to the 95th percentile RMS.
    Ignore leading and trailing silence. Require three consecutive active
    frames after the gap. Both deliberate pauses and unwanted sounds can
    trigger this advisory. This cannot identify speech or classify a noise.
    """
    if type(sample_rate) is not int or sample_rate < 100 or sample_rate % 100:
        raise ValueError("Expected a positive sample rate divisible by 100.")
    if type(minimum_s) not in (int, float) or not 0.1 <= minimum_s <= 60:
        raise ValueError("Expected a pause threshold from 0.1 to 60 seconds.")
    frame = sample_rate // 100
    power = []
    total = 0.0
    for i, x in enumerate(samples, start=1):
        x = float(x)
        total += x * x
        if not math.isfinite(total):
            raise ValueError("Expected finite mono samples.")
        if i % frame == 0:
            power.append(total / frame)
            total = 0.0
    if not power:
        return []
    floor = sorted(power)[int(0.95 * len(power))] * 0.08 ** 2
    previous = None
    gaps = []
    active = 0
    for i, value in enumerate(power):
        active = active + 1 if value > floor else 0
        if active >= 3:
            if active == 3 and previous is not None and (i - 2 - previous) / 100 >= minimum_s:
                gaps.append((previous / 100, (i - 2) / 100))
            previous = i + 1
    return gaps


def retime_pause(samples: Iterable[float], sample_rate: int, *, at_s: float, duration_s: float):
    """Return a mono float list with one existing quiet gap set to a new length.

    Pick a point inside a gap reported by review_gaps. Only the middle of the
    gap is edited. At least 40 ms at each edge are retained. A cosine fade
    keeps the splice quiet. This is intended for dry dialogue. Quiet breaths
    and background noise may still be audible, so review before use. Realign
    any word timings after the gap by the change in total sample count.
    """
    if type(sample_rate) is not int or sample_rate % 100 or not 8000 <= sample_rate <= 192000:
        raise ValueError("Use a sample rate from 8000 to 192000 Hz in multiples of 100.")
    if type(duration_s) not in (int, float) or not 0.12 <= duration_s <= 3:
        raise ValueError("Choose a target pause of 0.12 to 3 seconds.")
    if type(at_s) not in (int, float) or not 0 <= at_s < math.inf:
        raise ValueError("Choose a finite point within the selected gap.")
    audio = [float(x) for x in samples]
    gaps = review_gaps(audio, sample_rate, minimum_s=0.12)
    for start, end in gaps:
        if start <= at_s < end:
            break
    else:
        raise ValueError("Select a point inside an existing internal pause of at least 120 ms.")
    first, last = round(start * sample_rate), round(end * sample_rate)
    target = round(duration_s * sample_rate)
    old = last - first
    if old == target:
        return audio
    # Keep the edges of the pause, and fade towards zero within the gap.
    keep = min(old, target)
    fade = sample_rate // 100
    # Search at 10 ms intervals. Minimize the energy cut out of the gap,
    # keeping a quiet margin on each side of the splice, away from breaths.
    lost = old - keep
    mid = first + keep // 2
    width = max(0, (keep // 2 - 5 * fade) // fade)
    lo, hi = mid - width * fade, mid + width * fade
    def energy(pos):
        return math.fsum(x * x for x in audio[pos:pos + fade])
    cost = math.fsum(x * x for x in audio[lo - fade:lo + lost + fade])
    best = (cost, abs(lo - mid), lo)
    for pos in range(lo + fade, hi + 1, fade):
        cost += energy(pos + lost) - energy(pos - 2 * fade)
        best = min(best, (cost, abs(pos - mid), pos))
    left = best[2]
    right = left + lost
    # A 10 or 20 ms burst may have slipped through the three-frame gate.
    # Refuse to cut any frame whose RMS is over 5% of the signal peak.
    threshold = (max(map(abs, audio)) * 0.05) ** 2
    for pos in range(left - fade, right + fade, fade):
        block = audio[pos:min(pos + fade, right + fade)]
        if sum(x * x for x in block) > threshold * len(block):
            raise ValueError("There is an audible event near the cut.")
    for n in range(fade):
        gain = 0.5 - 0.5 * math.cos(math.pi * n / (fade - 1))
        audio[left - 1 - n] *= gain
        audio[right + n] *= gain
    audio[left:right] = [0.0] * (target - keep)
    return audio
