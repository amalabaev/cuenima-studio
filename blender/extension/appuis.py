# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Appuis de voix demandés au studio. Les temps sont ceux du mix livré."""

from dataclasses import dataclass, replace
import math

from .nuances import _tokens


@dataclass(frozen=True)
class Accent:
    role: str
    number: int
    phrase: str
    start: float
    end: float
    origin: str
    weight: float = 1.

    def frame(self, fps):
        return math.floor(self.start * fps + 1.e-7)

    @property
    def beat(self):
        # Viser l’attaque, même si l’appui couvre plusieurs mots.
        return self.start + min(.075, (self.end - self.start) * .42)


def _span(words, wanted):
    """Associer le groupe entier, une seule fois, y compris avec des apostrophes."""
    if not isinstance(words, list):
        return None
    tokens, indices = [], []
    for k, word in enumerate(words):
        if not isinstance(word, (list, tuple)) or len(word) != 3 or not isinstance(word[0], str):
            return None
        for part in _tokens(word[0]):
            tokens.append(part)
            indices.append(k)
    n = len(wanted)
    found = None
    for k in range(len(tokens) - n + 1):
        if tokens[k:k+n] != wanted:
            continue
        if found is not None:
            return None
        found = indices[k], indices[k+n-1]
    return found


def _inside(row, start, end):
    return (type(start) in (float, int) and type(end) in (float, int)
            and row["start"] - .00005 <= start < end <= row["end"] + .00005
            and max(start, row["start"]) < min(end, row["end"]))


def read(row, details, fps):
    """Refuser les appuis ambigus, périmés ou étrangers à cette réplique."""
    mark = details.get("repere_appui")
    direct = mark is not None and mark != {}
    if not direct:
        mark = details.get("accent")
    if not isinstance(mark, dict) or (direct and mark.get("source") != "mot"):
        return None
    phrase = mark.get("mot")
    if not isinstance(phrase, str):
        return None
    wanted = _tokens(phrase)
    if not wanted:
        return None
    words = details.get("words")
    if words is not None and not isinstance(words, list):
        return None
    if words or not direct:
        match = _span(words, wanted)
        if match is None:
            return None
        first, last = match
        if any(not _inside(row, a, b) for _, a, b in words[first:last+1]):
            return None
        start, end = words[first][1], words[last][2]
        if not _inside(row, start, end):
            return None
    if direct:
        t, z = mark.get("t"), mark.get("fin")
        if not _inside(row, t, z):
            return None
        if words and (abs(t - start) > .002 or abs(z - end) > .002):
            return None
        start, end = t, z
    # Pour l’ancien champ accent, seules les secondes de words sont admises.
    # Les cases de la chronologie servent à écarter une annexe mal recalée.
    frames = row.get("words")
    if frames:
        match = _span(frames, wanted)
        if match is None:
            return None
        first, last = match
        if (abs(math.floor(start * fps + 1.e-7) - frames[first][1]) > 1
                or abs(math.ceil(end * fps - 1.e-7) - frames[last][2]) > 1):
            return None
    elif _span([[row["text"], 0, 1]], wanted) is None:
        return None
    return Accent(row["p"], row["i"], phrase.strip(), max(start, row["start"]), min(end, row["end"]),
                  "repere_appui" if direct else "accent.mot")


def selected(source, role=None):
    for row in source.timeline["lines"]:
        if role is None or row["p"] == role:
            cue = read(row, source.details.get(row["i"], {}), source.fps)
            if cue is not None:
                yield cue


def records(source):
    """Images du plateau autonome, où le mix commence à l’image 1."""
    return [dict(role=c.role, replique=c.number, mot=c.phrase, t=c.start, fin=c.end,
                 image=c.frame(source.fps) + 1, source=c.origin) for c in selected(source)]


def _ease(t):
    t = max(0., min(1., t))
    return t * t * (3. - 2. * t)


def shaped(source, role, acting, protected):
    """Laisser la priorité aux gestes, à l’émotion, aux attaques et aux clignements."""
    cues = sorted(selected(source, role), key=lambda cue: cue.start)
    if not cues:
        return ()
    busy = [*protected, *acting.blinks, *acting.accents, *(r.peak for r in acting.reactions)]
    result = []
    for cue in cues:
        guide = source.directions[cue.number]
        nearest = min((abs(cue.start - t) for t in busy), default=1.)
        force = .18 + .82 * _ease((nearest - .05) / .34)
        tone = guide.last if guide.active and cue.start >= guide.seconds else guide.first
        if tone in ("fragile", "tendre", "secret", "confidence", "sanglot", "fatigue"):
            force *= .74
        result.append(replace(cue, weight=force))
        busy.append(cue.start)
    return tuple(result)


def face(data, acting, cues):
    """Le regard précède le buste. Ne pas changer le dessin ni l’angle des sourcils."""
    if not cues:
        return acting
    left, right, bob = acting.lift_left.copy(), acting.lift_right.copy(), acting.bounce.copy()
    for cue in cues:
        first = max(0, math.floor((cue.start - .14) * data.fps))
        last = min(data.frames, math.ceil((cue.beat + .275) * data.fps))
        for k in range(first, last):
            t = (k + .5) / data.fps
            strength = cue.weight * _ease(min(k, data.frames - 1 - k) / (.10 * data.fps))
            dt = t - cue.start
            lift = .0076 * strength * _ease(1 - abs(dt) / (.11 if dt < 0 else .235))
            left[k] += lift
            right[k] += lift
            dt = t - cue.beat
            dip = .0038 * strength * _ease(1 - abs(dt) / (.14 if dt < 0 else .27))
            bob[k] = max(-.03, bob[k] - dip)
    return replace(acting, lift_left=left, lift_right=right, bounce=bob)
