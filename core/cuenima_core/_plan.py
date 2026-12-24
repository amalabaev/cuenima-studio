# SPDX-License-Identifier: Apache-2.0
"""French and English cue timing and interpolation adapted from atelier2.expression."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import KW_ONLY, dataclass, field
from functools import lru_cache
from hashlib import sha256
import math
from pathlib import Path
import re
from types import MappingProxyType
import unicodedata

from ._debit_fr import estimer

FRAME_RATE = 12.5
FRAMES = 184
_TIMING_SHA256 = "d51f0130a548253fc372b78bc083d1380e66469e82604978a95dabc984d869ae"

# Public keys and default amplitudes from the studio palette. The neutral
# direction contributes zero at every step, even when the intensity is high.
_DIRECTIONS = {
    "conversation": ("Naturel", 0.0), "sourire": ("Joie", 1.48),
    "complice": ("Complicité", 1.84), "agacement": ("Colère", 1.65),
    "impatient": ("Agacement", 1.78), "confidence": ("Voix basse", 1.68),
    "secret": ("Secret", 2.05), "fragile": ("Gorge nouée", 1.47),
    "decu": ("Déception", 1.65), "tendre": ("Tendresse", 1.76),
    "ironique": ("Ironie sèche", 2.02), "surprise": ("Surprise", 1.74),
    "appel": ("Appel", 1.90), "doute": ("Hésitation", 1.8),
    "peur": ("Peur", 1.46), "soulagement": ("Soulagement", 1.76),
    "fatigue": ("Fatigue", 1.63), "excuse": ("Gêne", 1.82),
    "froid": ("Froideur", 2.02), "contenu": ("Colère retenue", 1.68),
    "enthousiasme": ("Enthousiasme", 1.61), "bouscule": ("Précipitation", 2.0),
    "rire": ("Éclat de rire", 1.0), "sanglot": ("Sanglot", 1.0),
    "panique": ("Panique", 1.0), "glace": ("Froid glacial", 1.0),
}
PALETTE = MappingProxyType({key: spec[0] for key, spec in _DIRECTIONS.items()})


# Public aliases resolve to the stable keys used by the vector bank.
ENGLISH_DIRECTIONS = MappingProxyType({
    "neutral": "conversation", "smile": "sourire", "knowing": "complice",
    "anger": "agacement", "impatience": "impatient", "hushed": "confidence",
    "secret": "secret", "choked_up": "fragile", "disappointment": "decu",
    "tenderness": "tendre", "dry_irony": "ironique", "surprise": "surprise",
    "calling": "appel", "hesitation": "doute", "fear": "peur",
    "relief": "soulagement", "fatigue": "fatigue", "embarrassment": "excuse",
    "cold": "froid", "restrained_anger": "contenu", "enthusiasm": "enthousiasme",
    "rushed": "bouscule", "laugh": "rire", "sob": "sanglot", "panic": "panique",
    "icy": "glace",
})
_LANGUAGES = {"fr": "fr", "french": "fr", "en": "en", "english": "en"}


def _direction(key):
    if isinstance(key, str):
        canonical = ENGLISH_DIRECTIONS.get(key, key)
        if canonical in PALETTE:
            return canonical
    raise ValueError("Unknown direction. Choose a key from PALETTE or ENGLISH_DIRECTIONS.")


@lru_cache(maxsize=1)
def _check_timing():
    data = Path(__file__).with_name("poids_debit.json")
    if not data.is_file() or data.stat().st_size != 6694 or sha256(data.read_bytes()).hexdigest() != _TIMING_SHA256:
        raise ValueError("French timing data is missing or has changed.")


def _plain(text):
    """Match the studio's case, apostrophe and accent folding."""
    text = unicodedata.normalize("NFD", text.lower().replace("’", "'"))
    return "".join(c for c in text if not unicodedata.combining(c))


def _number(name, value, low, high):
    if type(value) not in (int, float) or not low <= value <= high or not math.isfinite(value):
        raise ValueError(f"{name} must be a number between {low} and {high}.")
    return round(value, 2)


def _pivot_offset(text, pivot, language):
    # English contractions are one word. "can" should not match "can't".
    pattern = r"(?<!\w)" + re.escape(_plain(pivot)) + r"(?!\w)"
    if language == "en":
        pattern = r"(?<!\w')" + pattern + r"(?!'\w)"
    matches = list(re.finditer(pattern, _plain(text)))
    if len(matches) != 1:
        raise ValueError("The pivot must match exactly one whole word or phrase.")
    return matches[0].start()


def _timing(text, pivot, center, language):
    offset = _pivot_offset(text, pivot, language) if pivot is not None else None
    if language == "en":
        from ._timing_en import estimate
        duration, switch = estimate(text, offset)
        duration = max(0.45, min(12.0, duration))
    else:
        _check_timing()
        median = estimer(text)["mediane_s"] or 1.2
        duration = median * 1.15 + 0.08 + 0.18 * text.count("…") + 0.09 * text.count(",")
        duration = max(0.45, min(12.0, duration))
        if offset is not None:
            flat = _plain(text)
            position = len(re.sub(r"\W", "", flat[:offset])) / max(1, len(re.sub(r"\W", "", flat)))
            switch = position * duration
    if offset is None:
        switch = duration * (center if center is not None else 50) * 0.01
    return round(duration, 3), round(min(0.94 * duration, max(0.06, switch)), 3)


def _accent_curve(text, word, switch):
    """A soft start, a local pulse near the stressed word, then a lower tail."""
    from ._timing_en import _TOKEN, _speech, estimate

    if not isinstance(word, str) or not 1 <= len(word) <= 40 or not _TOKEN.fullmatch(word):
        raise ValueError("Choose one whole word for the irony accent.")
    try:
        offset = _pivot_offset(text, word, "en")
    except ValueError as exc:
        raise ValueError("The accent must match exactly one word.") from exc
    words = list(_TOKEN.finditer(text))
    index = next((i for i, match in enumerate(words) if match.start() == offset), None)
    if index is None:
        raise ValueError("Cannot locate the accent.")
    # A reduced introductory word takes less time than a standalone word.
    if index == 0:
        onset = 0.48
    elif (index == 1 and words[0].group().lower() in ("oh", "well", "how", "so")
          and not text[words[0].end():offset].strip()):
        onset = 0.48 + 0.14
    else:
        _, onset = estimate(text, offset)
    duration = min(0.65, _speech(words[index].group()) * 0.85)
    peak = onset + duration * 0.48
    if peak >= FRAMES / FRAME_RATE or (switch is not None and peak >= switch):
        raise ValueError("Choose an accent within the initial irony segment.")
    width = 0.14 + 0.35 * duration
    for step in range(FRAMES):
        seconds = step / FRAME_RATE
        rise = min(1.0, seconds / 0.36)
        rise = rise * rise * (3.0 - 2.0 * rise)
        pulse = math.exp(-0.5 * ((seconds - peak) / width) ** 2)
        yield 0.18 + rise * (0.36 + 0.78 * pulse)


def _reaction(intensity, target, fraction):
    """Leave anticipation alone. Reach the requested dose after the handover."""
    if target is None or target == intensity or fraction <= .5:
        return intensity
    u = min(1., 2 * fraction - 1)
    return intensity + (target - intensity) * u * u * (3 - 2 * u)


def _curve(start, end, intensity, duration, switch, reaction=None):
    # Same two envelopes and smoothstep as expression/activer.py. The slight
    # anticipation is deliberate. Late frames fade back towards the base voice.
    half = max(0.16, min(0.48, 0.19 * duration))
    strength = intensity / 100
    for step in range(FRAMES):
        seconds = step / FRAME_RATE
        mix = 0.0
        if start != end:
            u = min(1.0, max(0.0, (seconds - switch + half + 0.10) / (2 * half)))
            mix = u * u * (3 - 2 * u)
        decay = 0.982 ** max(0, step - 1)
        later = 0.983 ** max(0, step - 1 - switch * FRAME_RATE)
        release = math.exp(-max(0.0, seconds - max(0.85, 1.27 * duration + 0.24)) * 1.85)
        response = _reaction(intensity, reaction, mix) / 100
        yield (strength * _DIRECTIONS[start][1] * (1 - mix) * decay * release,
               response * _DIRECTIONS[end][1] * mix * later * release)


@dataclass(frozen=True, slots=True)
class Plan:
    """One utterance. Use one direction or crossfade to a second direction.

    The pivot is a unique word or phrase. Alternatively, center gives a
    percentage of estimated duration. Both refer to the original text. Set language="en" for English.
    The optional accent shapes initial English irony around one word using
    a time estimate. It is independent of the tracked direction change.
    For English irony turning into embarrassment, reaction_intensity sets
    the final dose after the transition has passed its halfway point.
    """

    text: str
    start: str = "conversation"
    end: str | None = None
    _: KW_ONLY
    language: str = "fr"
    bank: str = "auto"
    intensity: float = 68
    pivot: str | None = None
    center: float | None = None
    accent: str | None = None
    reaction_intensity: float | None = None
    _accent: tuple[float, ...] = field(init=False, repr=False, compare=False)
    duration_s: float = field(init=False)
    switch_s: float | None = field(init=False)
    gains: tuple[tuple[float, float], ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        text = unicodedata.normalize("NFC", " ".join(self.text.split())) if isinstance(self.text, str) else ""
        if not 1 <= len(text) <= 165 or not any(c.isalpha() for c in text):
            raise ValueError("Use a spoken line of 1 to 165 characters with at least one letter.")
        if any(c in text for c in ("<|", "|>", "\x00", "\u202e")) or any(ord(c) < 32 for c in text):
            raise ValueError("Unexpected control character or model delimiter.")
        if not isinstance(self.language, str) or self.language.lower() not in _LANGUAGES:
            raise ValueError("Supported languages are fr (French) and en (English).")
        language = _LANGUAGES[self.language.lower()]
        if not isinstance(self.bank, str) or self.bank not in ("auto", "fr", "en", "en-dry", "en-wry"):
            raise ValueError("Expected bank='auto', 'fr', 'en', 'en-dry' or 'en-wry'.")
        if self.bank in ("en", "en-dry", "en-wry") and language != "en":
            raise ValueError("Use English text with the English direction bank.")
        start = _direction(self.start)
        end = start if self.end is None else _direction(self.end)
        intensity = _number("intensity", self.intensity, 0, 100)
        center, pivot = self.center, self.pivot
        if start == end and (pivot is not None or center is not None):
            raise ValueError("A transition requires two different directions.")
        if pivot is not None:
            if center is not None:
                raise ValueError("Specify only one of pivot and center.")
            if not isinstance(pivot, str) or not 1 <= len(pivot.strip()) <= 40 or not any(c.isalnum() for c in pivot):
                raise ValueError("Use a word or phrase of at most 40 characters as pivot.")
            pivot = pivot.strip()
        elif start != end:
            center = _number("center", 50 if center is None else center, 5, 95)
        reaction = self.reaction_intensity
        if reaction is not None:
            if (language != "en" or start != "ironique" or end != "excuse"
                    or self.bank not in ("auto", "en", "en-wry") or not pivot or not intensity):
                raise ValueError("A reaction requires English dry_irony turning to embarrassment on a word.")
            reaction = _number("reaction_intensity", reaction, 0, 100)
            object.__setattr__(self, "reaction_intensity", reaction)
        duration, switch = _timing(text, pivot, center, language)
        object.__setattr__(self, "language", language)
        object.__setattr__(self, "start", start)
        object.__setattr__(self, "text", text)
        object.__setattr__(self, "end", end)
        object.__setattr__(self, "pivot", pivot)
        object.__setattr__(self, "center", center)
        object.__setattr__(self, "intensity", intensity)
        object.__setattr__(self, "duration_s", duration)
        object.__setattr__(self, "switch_s", switch if self.start != end else None)
        curve = tuple(_curve(self.start, end, intensity, duration, switch, reaction))
        envelope = ()
        if self.accent is not None:
            if language != "en" or start != "ironique":
                raise ValueError("An accent requires English delivery starting with dry_irony.")
            envelope = tuple(_accent_curve(text, self.accent, self.switch_s))
            curve = tuple((a * factor, b) for (a, b), factor in zip(curve, envelope, strict=True))
        object.__setattr__(self, "_accent", envelope)
        object.__setattr__(self, "gains", curve)

    @property
    def direction_bank(self) -> str:
        """Source of the acting vectors. The spoken language and clock do not change."""
        return self.language if self.bank == "auto" else self.bank

    @property
    def qwen_language(self) -> str:
        """Language value to pass to Qwen for the spoken text."""
        return {"fr": "French", "en": "English"}[self.language]

    @property
    def spoken_text(self) -> str:
        """Use this exact studio-normalized string for generation and token offsets."""
        text = self.text.replace("’", "'").replace("…", "...").replace("«", "").replace("»", "")
        return re.sub(r"\s+([?!.,])", r"\1", text)

    @classmethod
    def from_studio(cls, row: Mapping) -> Plan:
        """Read a public Scene.json line. Language defaults to French for older scenes."""
        if not isinstance(row, Mapping) or "text" not in row:
            raise ValueError("Expected a studio line with text.")
        settings = dict(language=row.get("language", "fr"), bank=row.get("direction_bank", "auto"))
        spec = row.get("expression")
        if spec is None:
            return cls(row["text"], intensity=0, **settings)
        if isinstance(spec, str):
            return cls(row["text"], spec, **settings)
        if (not isinstance(spec, Mapping) or "debut" not in spec
                or set(spec) - {"debut", "fin", "dose", "pivot", "centre", "accent", "dose_fin"}
                or any(spec[key] is None for key in spec)):
            raise ValueError("Invalid studio expression.")
        return cls(row["text"], spec["debut"], spec.get("fin"), intensity=spec.get("dose", 68),
                   pivot=spec.get("pivot"), center=spec.get("centre"), accent=spec.get("accent"),
                   reaction_intensity=spec.get("dose_fin"), **settings)

    def to_studio(self) -> dict:
        """Return a new JSON-safe fragment for merging into a studio line."""
        spec = {"debut": self.start, "fin": self.end, "dose": self.intensity}
        if self.pivot is not None:
            spec["pivot"] = self.pivot
        elif self.center is not None:
            spec["centre"] = self.center
        if self.accent is not None:
            spec["accent"] = self.accent
        if self.reaction_intensity is not None:
            spec["dose_fin"] = self.reaction_intensity
        row = {"text": self.text, "expression": spec}
        if self.language != "fr":
            row["language"] = self.language
        if self.bank != "auto":
            row["direction_bank"] = self.bank
        return row

    def vector(self, layer: int, step: int):
        """Return an independent array of 2,048 float32 offsets for one decoder step."""
        from ._vectors import mix
        return mix(self, layer, step)
