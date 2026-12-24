# SPDX-License-Identifier: Apache-2.0
"""Conservative US English readings for alignment, never for rewriting a script.

Keep ambiguous notation visible to the caller's fallback. Spellings are split
by spaces so the same words can be used by the English CTC and mouth solver.
"""
from __future__ import annotations

import re

_SMALL = ("zero one two three four five six seven eight nine ten eleven twelve "
          "thirteen fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()


def _cardinal(n):
    if n < 20:
        return _SMALL[n]
    if n < 100:
        tens, rest = divmod(n, 10)
        return _TENS[tens - 2] + (" " + _SMALL[rest] if rest else "")
    for scale, unit in ((1_000_000, "million"), (1000, "thousand"), (100, "hundred")):
        if n >= scale:
            value, rest = divmod(n, scale)
            return _cardinal(value) + " " + unit + (" " + _cardinal(rest) if rest else "")


# Match a whole numeric expression before validating comma groups. Partial
# replacements in a malformed number or version string would change its meaning.
_CANDIDATE = re.compile(r"(\$)?([0-9]+(?:[.,]+[0-9]+)*)([ \t]?%)?")
_NUMBER = re.compile(r"(0|[1-9][0-9]{0,8}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,2})(?:\.([0-9]{1,9}))?")
_MONTH = (r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
          r"aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?")
_CURRENCY = r"usd|eur|gbp|cad|aud|jpy|chf|cny|inr"
_BEFORE = re.compile(
    rf"\b(?:{_MONTH}|{_CURRENCY}|room|suite|apt|no|flat|unit|route|flight(?:\s+[a-z]{{1,3}})?|gate|version|"
    r"model|iphone|id|pin|zip|code|address|phone|call|dial|year)\.?$", re.I)
_AFTER = re.compile(
    rf"^(?:{_MONTH}|{_CURRENCY}|am|pm|[ap]\.m|ad|bc|bce|ce)\b|"
    r"^(?:[\w'.-]+\s+){0,4}(?:st|street|ave|avenue|rd|road|blvd|boulevard|"
    r"lane|ln|drive|dr|way|court|ct|place|pl)\b", re.I)
_SYMBOLS = tuple("+−-–—=/\\:×*#@£€¥₹$%¢°")


def _read(match):
    original = match.group()
    cash, token, percent = match.groups()
    parsed = _NUMBER.fullmatch(token)
    if not parsed or (cash and percent):
        return original
    whole, fraction = parsed.groups()
    n = int(whole.replace(",", ""))
    left, right = match.string[:match.start()], match.string[match.end():]
    # Respect adjacent identifiers, signed amounts, ranges, dates, prices in
    # other currencies, telephone numbers and common address formats.
    before, after = left.rstrip(), right.lstrip()
    if (re.search(r"[\w.’']", left[-1:]) or re.match(r"[\w’']", right[:1]) or
            before.endswith(_SYMBOLS) or after.startswith(_SYMBOLS) or
            before[-1:].isdigit() or after[:1].isdigit() or
            (before.endswith("(") and re.match(r"\)\s*\d", after)) or
            _BEFORE.search(before) or _AFTER.match(after)):
        return original

    if cash:
        if ((fraction and len(fraction) != 2) or
                re.match(r"(?i)(?:hundred|thousand|million|billion|trillion|dollars?|cents?)\b", after)):
            return original
        cents = int(fraction or "0")
        amounts = []
        if n or not cents:
            amounts.append(_cardinal(n) + (" dollar" if n == 1 else " dollars"))
        if cents:
            amounts.append(_cardinal(cents) + (" cent" if cents == 1 else " cents"))
        return " and ".join(amounts)

    # 1984 might be "nineteen eighty-four". Explicit grouping, decimals and
    # percentages provide a clearer cue for a cardinal reading.
    if not percent and not fraction and "," not in whole and 1000 <= n <= 2099:
        if (n >= 1800 and n != 2000) or re.search(
                r"(?i)\b(in|since|from|until|circa|before|after|around)$", before):
            return original
    words = _cardinal(n)
    if fraction:
        words += " point " + " ".join(_SMALL[int(d)] for d in fraction)
    return words + (" percent" if percent else "")


def expand(text: str) -> str:
    """Replace unambiguous cardinals, decimals, percentages and US dollar amounts."""
    return _CANDIDATE.sub(_read, text)
