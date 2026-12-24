# SPDX-License-Identifier: Apache-2.0
"""English pronunciations for the existing 15-pose puppet.

CMUdict supplies the phone sequence. A small dynamic program associates each
phone with its spelling to reuse *recorded* letter times, including digraphs.
No French liaison, no closure for the p in 'phone' or the b in 'debt'.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from .francais import Anchor

_POSE = {code: pose for pose, names in {
    "a": "AA AE AH AW AY", "e": "EH ER EY", "i": "IH IY Y", "o": "AO OW OY",
    "u": "UH UW W", "b": "B M P", "f": "F V", "j": "CH JH SH ZH",
    "s": "S Z", "d": "D G K N NG T", "l": "L TH DH", "h": "HH", "r": "R",
}.items() for code in names.split()}
_GLIDE = {"AY": "i", "AW": "u", "EY": "i", "OW": "u", "OY": "i"}
_FORMS = {
    "AA": "a o au ah aw", "AE": "a ai", "AH": "a u e o i y ou io ia",
    "AO": "o a ou aw au oa ough al augh", "AW": "ou ow", "AY": "i y ie ye igh uy ei eye ai",
    "EH": "e ea a ai ie ei", "ER": "er ir ur ear or ar re", "EY": "a ay ai ei ey ea eigh",
    "IH": "i y e a o ui u ea ee", "IY": "e ee ea y i ie ey ei eo",
    "OW": "o ow oa ou oh oe ough", "OY": "oy oi", "UH": "oo u o ou", "UW": "oo ew u ue o ou ui",
    "B": "b bb", "CH": "ch tch t tu", "D": "d dd ed", "DH": "th", "F": "f ff ph gh",
    "G": "g gg gu gh", "HH": "h wh", "JH": "j g dg dge ge", "K": "k c ck cc q ch qu x",
    "L": "l ll", "M": "m mm", "N": "n nn kn gn", "NG": "ng n", "P": "p pp",
    "R": "r rr wr rh", "S": "s ss c x sc ce se", "SH": "sh ti ci ch s ss",
    "T": "t tt ed th", "TH": "th", "V": "v f ve", "W": "w wh u o",
    "Y": "y i u e", "Z": "z zz s se x", "ZH": "s si g",
}
_SPELLINGS = {p: frozenset(s.split()) for p, s in _FORMS.items()}
_VOWELS = frozenset("aeiouy")
_SIMPLE = dict(zip("abcdefghijklmnopqrstuvwxyz",
                   "AE B K D EH F G HH IH JH K L M N AA P K R S T AH V W K Y Z".split()))
_CLUSTERS = {
    "tion": "SH AH0 N", "tch": "CH", "igh": "AY", "ph": "F", "ch": "CH",
    "sh": "SH", "th": "TH", "ng": "NG", "ea": "IY", "ee": "IY", "oo": "UW",
    "ow": "OW", "oa": "OW", "ou": "AW", "ai": "EY", "ay": "EY", "ck": "K",
    "qu": "K W", "oy": "OY", "oi": "OY", "wh": "W",
}


@lru_cache(maxsize=1)
def lexicon():
    table = {}
    with Path(__file__).with_name("cmudict").joinpath("cmudict.dict").open(encoding="utf-8") as data:
        for line in data:
            word, _, reading = line.partition("#")[0].strip().partition(" ")
            if reading and not word.endswith(")"):
                table[word] = reading
    return table


def _unknown(word):
    """Conservative English fallback for names, new words and inflections."""
    i = 0
    while i < len(word):
        tail = word[i:]
        if i == 0 and tail.startswith(("kn", "wr", "ps", "pn", "gn")):
            i += 1
            continue
        if i and ((tail == "e" and len(word) > 2) or
                  (tail == "b" and word[i-1] == "m") or tail.startswith("bt")):
            i += 1
            continue
        for cluster, phones in _CLUSTERS.items():
            if tail.startswith(cluster):
                yield from phones.split()
                i += len(cluster)
                break
        else:
            ch = word[i]
            if ch == "x":
                yield from ("K", "S")
            elif ch == "c" and tail[1:2] in {"e", "i", "y"}:
                yield "S"
            elif ch in _SIMPLE:
                yield _SIMPLE[ch]
            i += 2 if tail[1:2] == ch else 1


def pronunciation(word):
    word = word.lower().replace("’", "'")
    # The word clock splits Wi-Fi into "wi", "fi". Prefer the modern
    # spoken letter names of AI to a single vowel in English dialogue.
    if word == "wi":
        return ("W", "AY1")
    if word == "ai":
        return ("EY1", "AY1")
    known = lexicon().get(word)
    if known:
        return tuple(known.split())
    if word.endswith("'s") and word[:-2] in lexicon():
        return (*lexicon()[word[:-2]].split(), "Z")
    return tuple(_unknown(word))


def _key(phone):
    return phone.rstrip("012")


@lru_cache(maxsize=4096)
def spelling(word):
    """Minimum-cost monotone match. Silent letters can remain unassigned."""
    phones = pronunciation(word)
    count, size = len(phones), len(word)
    if not count:
        return ()
    if size > 48:  # Bound time and memory for deliberately long unknown tokens.
        return tuple((p, i*size//count, max(i*size//count+1, (i+1)*size//count))
                     for i, p in enumerate(phones))
    costs = [[float("inf")] * (size+1) for _ in range(count+1)]
    moves = {}
    costs[0][0] = 0.
    for i in range(count+1):
        for j in range(size+1):
            start = costs[i][j]
            if j < size:
                skip = .05 if word[j] == "'" else .38 if word[j] in "ehw" else .82
                if start + skip < costs[i][j+1]:
                    costs[i][j+1] = start + skip
                    moves[i, j+1] = i, j
            if i == count:
                continue
            code = _key(phones[i])
            for stop in range(j, min(size, j+4)+1):
                group = word[j:stop]
                if not group:
                    penalty = 1.45  # x = K S, u = Y UW
                elif group in _SPELLINGS[code]:
                    penalty = .03 * (len(group)-1)
                elif len(group) == 1:
                    penalty = .94 if code[0] in "AEIOU" and group in _VOWELS else 1.37
                else:
                    continue
                total = start + penalty + .055 * abs((i+.5)/count - (j+stop)/(2*size))
                if total < costs[i+1][stop]:
                    costs[i+1][stop] = total
                    moves[i+1, stop] = i, j
    out = []
    i, j = count, size
    while i or j:
        a, b = moves[i, j]
        if a < i:
            left = b if b < j else max(0, j-1)
            out.append((phones[a], left, max(left+1, j)))
        i, j = a, b
    return tuple(reversed(out))


class _EnglishAnchor(Anchor):
    """The timestamp stays an observed peak. Only the pose target shifts."""
    __slots__ = ()

    @property
    def lead(self):
        return .027 if self.letter != "m" else .025


class _Inside(_EnglishAnchor):
    __slots__ = ()

    @property
    def lead(self):
        return .004 if self.letter != "m" else .008


class _Coda(_EnglishAnchor):
    __slots__ = ()

    @property
    def lead(self):
        return -.026 if self.letter != "m" else -.030


def _readings(marks):
    buf = []
    for symbol, t in marks:
        if symbol.isalpha() or symbol == "'":
            buf.append((symbol, t))
        elif buf:
            yield buf
            buf = []
    if buf:
        yield buf


def anchors(marks, pauses=(), *, measured=True):
    out = []
    for group in _readings(marks):
        word = "".join(c for c, _ in group)
        sounds = spelling(word)
        if word == "your" and group[-1][1] - group[0][1] < .195:
            # CMUdict's second pronunciation, Y UH1 R, fits the usual quick
            # possessive better than the wide-open stressed AO vowel.
            sounds = (("Y", 0, 1), ("UH1", 1, 3), ("R", 3, 4))
        for i, (phone, left, right) in enumerate(sounds):
            key = _key(phone)
            pose = "e" if phone == "AH0" else _POSE[key]
            if left >= len(group):
                continue
            letter, first = group[left]
            last = group[right-1][1]
            if pose == "b":
                # The P/B burst comes after lip contact. The peak on the
                # last letter often precedes the end of the spoken word.
                anchor = Anchor
                if measured:
                    if i == 0:
                        anchor = _EnglishAnchor
                    elif i+1 == len(sounds) or (key == "M" and _key(sounds[i+1][0]) in {"P", "B"}):
                        anchor = _Coda
                    else:
                        anchor = _Inside
                # A single consonant written twice has one contact between
                # the two CTC peaks. Silent letters do not count as a pair.
                if (measured and right-left == 2 and word[left:right] == key.lower()*2
                        and last-first <= .160 and not any(a < last and b > first for a, b in pauses)):
                    first = .5*(first+last)
                out.append(anchor("b", first, word, key.lower()))
                continue
            center = first + min(.074, .43 * (last-first))
            if pose == "f" and i == 0:
                center = first
            elif pose == "f" and measured and i+1 == len(sounds):
                center = first + .026
            if i+1 < len(sounds):
                next_time = group[sounds[i+1][1]][1]
                center = min(center, next_time)
            else:
                next_time = last
            out.append(Anchor(pose, center, word, letter))
            if key in _GLIDE:
                # A glide on a compressed syllable would flash for a single
                # frame and displace the next consonant. Keep only long nuclei.
                length = min(.21, next_time - center)
                if length >= .116 and not any(a < next_time and b > center for a, b in pauses):
                    out.append(Anchor(_GLIDE[key], center + .66 * length, word, letter))
    return out
