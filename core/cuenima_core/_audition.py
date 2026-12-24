# SPDX-License-Identifier: Apache-2.0
"""Opt-in multiple readings on a host-owned, exclusively reserved Qwen instance."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from typing import Any, Literal

from ._plan import Plan
from ._render import generate
from ._qwen import _reserve
from ._tracking import Trace


@dataclass(frozen=True, slots=True)
class Reading:
    """A script and sampling seed, before synthesis."""
    name: str
    plan: Plan
    seed: int


@dataclass(frozen=True, slots=True, eq=False)
class Take:
    """A single, unedited, mono floating-point waveform and optional decoder trace."""
    reading: Reading
    samples: Any = field(repr=False)
    sample_rate: int = 24_000
    trace: Trace | None = None

    @property
    def name(self) -> str:
        return self.reading.name


@dataclass(frozen=True, slots=True)
class Review:
    """Relative evidence for one reading. Scores are comparable within this line only."""
    take: Take
    score: float | None
    performance: float | None
    portrait: float | None
    neutral: float | None
    onset: float | None
    ending: float | None
    longest_gap_s: float | None
    check_at_s: float | None
    issues: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    @property
    def eligible(self) -> bool:
        return not self.issues and self.score is not None


@dataclass(frozen=True, slots=True)
class Audition:
    """Eligible readings first. Retain all audio for listening, including rejected takes."""
    control: Take
    ranked: tuple[Review, ...]
    warnings: tuple[str, ...] = ()

    @property
    def selected(self) -> Review | None:
        return next((r for r in self.ranked if r.eligible), None)

    @property
    def alternate(self) -> Review | None:
        return next((r for r in self.ranked if r.eligible and r is not self.selected), None)

    def report(self) -> dict:
        """Return JSON-ready diagnostics. No waveform, prompt, text or voice vector."""
        def info(take):
            return {
                "name": take.name,
                "seed": take.reading.seed,
                "bank": take.reading.plan.direction_bank,
                "intensity": take.reading.plan.intensity,
                "reaction_intensity": take.reading.plan.reaction_intensity,
                "accented": take.reading.plan.accent is not None,
                "trace": asdict(take.trace) if take.trace is not None else None,
            }

        choices = []
        for item in self.ranked:
            choices.append(dict(
                **info(item.take), eligible=item.eligible, score=item.score,
                performance=item.performance, portrait=item.portrait,
                neutral=item.neutral, onset=item.onset, ending=item.ending,
                longest_gap_s=item.longest_gap_s, check_at_s=item.check_at_s,
                issues=list(item.issues), warnings=list(item.warnings),
            ))
        return {
            "control": info(self.control),
            "selected": self.selected.take.name if self.selected else None,
            "alternate": self.alternate.take.name if self.alternate else None,
            "warnings": list(self.warnings),
            "ranked": choices,
        }


def _check_direction(plan):
    if not isinstance(plan, Plan):
        raise TypeError("Expected a Plan.")
    if (plan.language != "en" or plan.start != "ironique" or plan.intensity <= 0
            or plan.direction_bank not in ("en", "en-wry")
            or plan.end not in ("ironique", "excuse")
            or (plan.end == "excuse" and not plan.pivot)):
        raise ValueError("Use active English dry_irony, optionally turning to embarrassment on a word.")


def readings(plan: Plan, *, seed: int = 42, takes: int | Literal["compact"] = 6) -> tuple[Reading, ...]:
    """Plan a control plus 2–6 readings. The compact set uses two seeds and four readings."""
    _check_direction(plan)
    if plan.direction_bank != "en-wry" or not plan.accent:
        raise ValueError("The audition recipe needs bank='en-wry' and an accent word.")
    if type(seed) is not int or not 0 <= seed < 2**63 - 1:
        raise ValueError("Choose an integer seed between 0 and 2**63 - 2.")
    compact = type(takes) is str and takes == "compact"
    if not compact and (type(takes) is not int or not 2 <= takes <= 6):
        raise ValueError("Choose 2 to 6 directed takes, or use compact.")
    wry = replace(plan, accent=None)
    plain = replace(wry, bank="en")
    quieter = replace(plain, intensity=max(0.01, round(plan.intensity * .86, 2)))
    sequence = (
        Reading("neutral", Plan(plan.text, language="en"), seed),
        Reading("accent", plan, seed),
        Reading("wry", wry, seed),
        Reading("standard", plain, seed),
        Reading("accent-alt", plan, seed + 1),
        Reading("lighter", quieter, seed + 1),
        Reading("wry-alt", wry, seed + 1),
    )
    if compact:
        return tuple(r for r in sequence if r.name not in ("wry", "wry-alt"))
    return sequence[:takes + 1]


def _validate(control, takes):
    if not 2 <= len(takes) <= 24:
        raise ValueError("Compare 2 to 24 directed takes and a separate control.")
    names = set()
    for t in (control, *takes):
        if (not isinstance(t, Take) or not isinstance(t.reading, Reading)
                or not isinstance(t.reading.plan, Plan)):
            raise TypeError("Use Take(Reading(name, plan, seed), samples).")
        if not isinstance(t.name, str) or not t.name.strip() or len(t.name) > 80 or t.name in names:
            raise ValueError("Take names must be distinct strings of 1 to 80 characters.")
        names.add(t.name)
        if type(t.reading.seed) is not int or not 0 <= t.reading.seed < 2**63:
            raise ValueError("Invalid seed.")
        if type(t.sample_rate) is not int or t.sample_rate != 24_000:
            raise ValueError("Expected 24 kHz mono speech.")
        if t.trace is not None and not isinstance(t.trace, Trace):
            raise TypeError("Expected a Trace.")
    baseline = control.reading.plan
    if baseline.language != "en" or any(a or b for a, b in baseline.gains):
        raise ValueError("Use an untreated English control.")
    first = takes[0].reading.plan
    for t in takes:
        plan = t.reading.plan
        _check_direction(plan)
        if (plan.spoken_text != baseline.spoken_text or (plan.end, plan.pivot) != (first.end, first.pivot)):
            raise ValueError("Compare the same words and transition in every directed take.")


def rank_takes(api, prompt, control: Take, takes) -> Audition:
    """Compare recordings without synthesizing. The caller supplies one authorized speaker.

    Use 24 kHz float mono arrays, one per Take, and a Qwen3-TTS Base 1.7B
    clone prompt. This calls the existing speaker encoder under the caller's
    inference context. It does not change the waveforms or install hooks.
    """
    directed = tuple(takes)
    _validate(control, directed)
    from ._listening import listen
    return listen(api, prompt, control, directed)


def audition(api, prompt, plan: Plan, *, reset_seed, seed: int = 42,
             takes: int | Literal["compact"] = 6, live: bool = True, on_take=None) -> Audition:
    """Render a control and several choices sequentially, then rank the original audio.

    Own the model and RNG for this whole call. Pass torch.manual_seed on an
    isolated inference worker. The optional on_take(take) runs after hook
    removal, including on the control, for progress or local checkpoints.
    Exceptions propagate. A completed audition may have no safe selection.
    """
    recipe = readings(plan, seed=seed, takes=takes)
    if not callable(reset_seed) or (on_take is not None and not callable(on_take)):
        raise TypeError("Pass a seed callback and an optional take callback.")
    if type(live) is not bool:
        raise TypeError("Expected a boolean for live.")
    from ._listening import preflight
    preflight(api, prompt)
    with _reserve(api):
        recorded = []
        for reading in recipe:
            reset_seed(reading.seed)
            (wavs, sr), trace = generate(api, prompt, reading.plan, live=live and bool(reading.plan.pivot))
            if sr != 24_000 or len(wavs) != 1:
                raise ValueError("Expected one 24 kHz waveform per call.")
            take = Take(reading, wavs[0], sr, trace)
            recorded.append(take)
            if on_take is not None:
                on_take(take)
        return rank_takes(api, prompt, recorded[0], recorded[1:])
