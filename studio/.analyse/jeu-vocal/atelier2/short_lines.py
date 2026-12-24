# SPDX-License-Identifier: Apache-2.0
"""Short Core replies. Keep the authored reading and offer three other performances.

The source scene, samples, words, speed and pitch are never edited here.
Only the decoder sees the alternate punctuation and the short acting arc.
"""
from __future__ import annotations

from dataclasses import replace
import re


WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
LABELS = {"reply-alt": "Autre rythme", "reply-arc": "Nuance", "reply-beat": "Intonation"}
# Distinct approaches to a short response, expressed with existing Core directions.
_ARC = {
    "ironique": ("sourire", "froid"), "complice": ("sourire", "complice"),
    "surprise": ("doute", "surprise"), "enthousiasme": ("sourire", "enthousiasme"),
    "excuse": ("fragile", "excuse"), "fragile": ("fragile", "tendre"),
    "contenu": ("froid", "contenu"), "soulagement": ("fatigue", "sourire"),
    "decu": ("doute", "decu"), "tendre": ("confidence", "tendre"),
    "confidence": ("confidence", "complice"), "secret": ("complice", "secret"),
    "fatigue": ("decu", "fatigue"), "doute": ("doute", "excuse"),
    "sourire": ("complice", "sourire"), "agacement": ("contenu", "agacement"),
    "impatient": ("contenu", "impatient"), "bouscule": ("impatient", "bouscule"),
    "appel": ("surprise", "appel"), "peur": ("doute", "peur"),
    "panique": ("surprise", "panique"), "glace": ("froid", "glace"),
    "froid": ("contenu", "froid"),
}


def eligible(plan):
    """One short intent. Respect accents, authored transitions and compound lines."""
    return (plan.start in _ARC and plan.start == plan.end and plan.intensity >= 25
            and not plan.accent and not plan.pivot and plan.reaction_intensity is None
            and len(plan.text) <= 44 and 1 <= len(WORD.findall(plan.text)) <= 5
            and not re.search(r"[.?!…;:][\s\S]*\w", plan.text))


def enabled(row, plan):
    return (eligible(plan) and not row.get("accent") and not row.get("core_takes") and "core_retake" not in row
            and row.get("core_short", True))


def _punctuate(plan):
    body = plan.text.rstrip("?.!…").rstrip()
    if not body or not body[-1].isalnum():
        return plan.text
    if plan.start in {"ironique", "froid", "glace", "contenu", "fragile", "excuse",
                      "tendre", "secret", "decu", "fatigue", "confidence"}:
        return body + "…"
    if plan.start in {"surprise", "doute", "peur"}:
        return body + "?!"
    return body + "!"


def variants(plan, seed):
    """First take is bit-for-bit the original request to the decoder."""
    if not eligible(plan):
        raise ValueError("Une intention sur une réplique courte est attendue.")
    first, last = _ARC[plan.start]
    yield "direct", plan, seed
    yield "reply-alt", plan, (seed + 73) % 2**31
    yield "reply-arc", replace(plan, start=first, end=last, center=73,
                               intensity=min(100., plan.intensity*1.20)), (seed + 277) % 2**31
    yield "reply-beat", replace(plan, text=_punctuate(plan),
                                intensity=min(100., plan.intensity*1.05)), (seed + 1211) % 2**31


class InvalidRecording(ValueError):
    """The decoder returned samples that Studio cannot save and audition."""


def speaker_match(api, prompt, take):
    """Reuse the 1.7B speaker encoder loaded by the worker, no additional model."""
    from cuenima_core._listening import _unit
    import numpy as np

    data = np.asarray(take.samples)
    if (take.sample_rate != 24000 or data.ndim != 1 or data.dtype.kind != "f"
            or not 2400 <= len(data) <= 12 * take.sample_rate
            or not np.isfinite(data).all() or np.max(np.abs(data)) < .001):
        raise InvalidRecording("Prise courte inutilisable. Essayer une autre graine.")
    if len(data) < 4800:
        return None
    encoder = api.model.extract_speaker_embedding
    encoded = encoder(audio=data.copy(), sr=take.sample_rate)
    try:
        return round(float(_unit(encoded) @ _unit(prompt.ref_spk_embedding)), 6)
    except ValueError:
        # A failed timbre check should prevent automatic selection, not playback.
        return None
