# SPDX-License-Identifier: Apache-2.0
"""Approximate English timing for short replies, before any audio exists.

The weights are heuristics. Neither the pronunciation of a number nor a
pause at a punctuation mark is guaranteed by a synthesizer.
"""
from __future__ import annotations

import re

# Seconds. Speech rate and pause length can be calibrated independently.
# Development calibration on ten neutral Qwen Base lines across two fictional
# English voices, including leading silence. See VALIDATION.md for limitations.
_LEAD = 0.54
_TAIL = 0.16
_SPEECH_SCALE = 0.85
_PAUSE_SCALE = 1.7

# Keep original offsets even with curly quotes and ellipses. Hyphenated
# compounds can contain a cue on the second word.
_TOKEN = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?|[^\W\d_]+(?:['’][^\W\d_]+)*")
_WEAK = frozenset("""
a an and are as at be been but by can could do for from had has have he her him
his i in is it me my of on or our she should so than that the their them they
this to us was we were will with would you your
""".split())
_ONE = frozenset("are does don't aren't won't can't weren't you're we're they're".split())
_TWO = frozenset("being doing going really quiet fire every people business minute".split())


def _syllables(word: str) -> int:
    if word in _ONE:
        return 1
    if word in _TWO:
        return 2
    if word.endswith("n't"):
        return _syllables(word[:-3]) + 1
    stem, _, ending = word.partition("'")
    count = len(re.findall(r"[aeiouy]+", stem))
    # A final silent e often survives in the spelling of inflected forms.
    if re.search(r"[^aeiouy]e$", stem) and not re.search(r"[^aeiouy]le$", stem):
        count -= 1
    elif re.search(r"[^aeiouytd]ed$", stem):
        count -= 1
    elif re.search(r"[^aeiouysxz]es$", stem) and not stem.endswith(("ches", "shes", "ges", "les")):
        count -= 1
    extra = ending == "s" and stem.endswith(("s", "x", "z", "ch", "sh"))
    return max(1, count) + extra


_SMALL = (2, 1, 1, 1, 1, 1, 1, 2, 1, 1, 1, 3, 1, 2, 2, 2, 2, 3, 2, 2)


def _cardinal(n: int) -> int:
    if n < 20:
        return _SMALL[n]
    if n < 100:
        tens, ones = divmod(n, 10)
        return (3 if tens == 7 else 2) + (_SMALL[ones] if ones else 0)
    divisor = 1000 if n >= 1000 else 100
    part, rest = divmod(n, divisor)
    return _cardinal(part) + 2 + (_cardinal(rest) if rest else 0)


def _number_beats(token: str) -> int:
    integer, _, fraction = token.replace(",", "").partition(".")
    if len(integer) > 6 or integer.startswith("0"):
        count = sum(_SMALL[int(c)] for c in integer)
    else:
        count = _cardinal(int(integer))
    if fraction:
        count += 1 + sum(_SMALL[int(c)] for c in fraction)  # point, then digits
    return count


def _speech(token: str) -> float:
    word = token.lower().replace("’", "'")
    if word[0].isdecimal():
        return 0.10 + 0.155 * _number_beats(word)
    syllables = _syllables(word)
    seconds = 0.10 + 0.155 * syllables
    if word in _WEAK:
        seconds *= 0.62
    elif "'" in word and syllables == 1 and not word.endswith("n't"):
        seconds *= 0.82
    return seconds


def _pause(gap: str) -> float:
    # Count the strongest boundary once, including combined marks like "?!".
    if "…" in gap or "..." in gap:
        return 0.34
    if re.search(r"[.!?]", gap):
        return 0.23
    if re.search(r"[:;—–]|--", gap):
        return 0.16
    return 0.10 if "," in gap else 0.0


def estimate(text: str, pivot_offset: int | None = None) -> tuple[float, float | None]:
    """Return duration and optional word onset in seconds, without clamping.

    The offset indexes the original string. Opening quotation marks and
    whitespace select the next word. Punctuation after the last word adds
    no extra silence.
    """
    elapsed = _LEAD
    onset = None
    previous_end = 0
    for match in _TOKEN.finditer(text):
        if previous_end:
            elapsed += _PAUSE_SCALE * _pause(text[previous_end:match.start()])
        if pivot_offset is not None and onset is None and pivot_offset < match.end():
            onset = elapsed
        elapsed += _SPEECH_SCALE * _speech(match.group())
        previous_end = match.end()
    if pivot_offset is not None and onset is None:
        raise ValueError("No English word at or after this pivot.")
    return elapsed + _TAIL, onset
