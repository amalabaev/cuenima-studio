"""Lecture du projet de mixage. Les temps CTC sont absolus, y compris dry_start."""
from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
import json
import math
from pathlib import Path
import re
import unicodedata

from .francais import Anchor, anchors


@dataclass(frozen=True)
class Line:
    i: int
    p: str
    text: str
    start: float
    end: float
    marks: list[tuple[str, float]]
    words: list[tuple[str, float, float]]
    pauses: list[tuple[float, float]]
    tags: list[Anchor]
    dry: Path | None
    dry_start: float
    method: str
    respiration: dict | None = None
    language: str = "fr"


@dataclass(frozen=True)
class Project:
    id: str
    duration: float
    sr: int
    lines: list[Line]
    source: Path | None
    warnings: list[str]


def number(x, key='temps') -> float:
    try:
        f = float(x)
    except (ValueError, TypeError) as e:
        raise ValueError(f"{key} invalide") from e
    if not math.isfinite(f):
        raise ValueError(f"{key} non fini")
    return f


def _clean(text):
    text = unicodedata.normalize('NFC', text.lower().replace('’', "'").replace('‑', '-'))
    return ''.join(s if s.isalpha() or s in "-'" else '|' for s in text)


def _tokens(text):
    return [g for g in re.split(r'\|+', _clean(text)) if any(s.isalpha() for s in g)]


def _pauses(items, start, end):
    pauses = []
    for x, y in sorted((number(t), number(u)) for t, u in items):
        if y < x:
            raise ValueError("pause inversée")
        lo, hi = max(x, start), min(y, end)
        if hi <= lo:
            continue
        if pauses and lo <= pauses[-1][1]:
            pauses[-1] = (pauses[-1][0], max(hi, pauses[-1][1]))
        else:
            pauses.append((lo, hi))
    return pauses


def _distribution(start, end, pauses, count):
    """Échantillonnage régulier sur la seule durée parlée, hors silences."""
    if not count:
        return []
    pieces = []
    cursor = start
    for lo, hi in _pauses(pauses, start, end) + [(end, end)]:
        if lo > cursor:
            pieces.append((cursor, lo-cursor))
        cursor = hi
    total = sum(length for _, length in pieces)
    if total <= 0:
        return [start] * count
    times = []
    for k in range(count):
        remaining = (k+.5) * total / count
        for left, length in pieces:
            if remaining < length:
                times.append(left + remaining)
                break
            remaining -= length
        else:
            times.append(end)
    return times


def _from_words(words, pauses):
    samples = []
    for word, begin, end in words:
        glyphs = _clean(word)
        if not glyphs:
            continue
        times = _distribution(begin, end, pauses, len(glyphs))
        if samples:
            samples.append(('|', .5 * (samples[-1][1] + times[0])))
        samples.extend(zip(glyphs, times))
    return samples


def _read_words(items, start, end, *, retain_numbers=False):
    words = []
    for w, lo, hi in items:
        label = str(w).strip()
        word = '|'.join(_tokens(label))
        if retain_numbers and any(c.isdigit() for c in label):
            # Keep the interval of an ambiguous date, code or time. Its
            # articulation will follow the actual energy instead of a guess.
            word = label
        lo, hi = number(lo), number(hi)
        if hi < lo:
            raise ValueError("mot aux bornes inversées")
        if word and hi > start and lo < end:
            words.append((word, max(start, lo), min(end, hi)))
    return sorted(words, key=lambda w: w[1])


def _words_from_marks(marks, start, end):
    groups = []
    for ch, t in marks:
        if ch == '|':
            if groups and groups[-1]:
                groups.append([])
        else:
            if not groups:
                groups.append([])
            groups[-1].append((ch, t))
    groups = [g for g in groups if g]
    bounds = [start]
    for prev, nxt in zip(groups, groups[1:]):
        bounds.append(.5 * (prev[-1][1] + nxt[0][1]))
    bounds.append(end)
    return [(''.join(ch for ch, _ in g), bounds[i], bounds[i+1]) for i, g in enumerate(groups)]


def _complete(raw, words, text, start, end, pauses, warn):
    marks = []
    for glyph, stamp in raw:
        t = number(stamp, 'repère CTC')
        for ch in _clean(str(glyph)):
            marks.append((ch, t))
    if marks and (min(t for _, t in marks) > end+.12 or max(t for _, t in marks) < start-.12):
        raise ValueError("repères CTC hors réplique, vérifier les temps globaux en secondes")
    if any(m[1] > n[1] for m, n in zip(marks, marks[1:])):
        warn("ordre des repères CTC rétabli")
        marks.sort(key=lambda e: e[1])
    outside = sum(t < start-.06 or t > end+.06 for _, t in marks)
    if outside:
        if outside == 1:
            warn("un repère CTC à plus de 60 ms des limites a été ramené au bord")
        else:
            warn(f"{outside} repères CTC à plus de 60 ms des limites ont été ramenés au bord")
    marks = [(s, min(end, max(start, t))) for s, t in marks]

    if not any(c.isalpha() for c, _ in marks):
        if words:
            marks = _from_words(words, pauses)
            method = 'words'
            warn("sans lettres CTC, interpolation dans les mots")
        else:
            glyphs = '|'.join(_tokens(text))
            marks = list(zip(glyphs, _distribution(start, end, pauses, len(glyphs))))
            method = 'text' if marks else 'energy'
            warn("sans calage CTC, " + ("interpolation du texte" if marks else "énergie seule"))
    else:
        method = 'ctc'
        # Si quelques graphèmes CTC manquent, seules les positions manquantes
        # sont interpolées. Une vraie divergence ne remplace jamais la prise.
        if words:
            expect = _from_words(words, pauses)
            src, dst = (''.join(ch for ch, _ in seq) for seq in (marks, expect))
            if src != dst:
                matcher = SequenceMatcher(None, src, dst, autojunk=False)
                agree = matcher.get_matching_blocks()
                known = {b.b+n: marks[b.a+n][1] for b in agree for n in range(b.size)}
                if len(known) == len(marks) and dst:
                    bounds = [-1, *sorted(known), len(dst)]
                    for l, r in zip(bounds, bounds[1:]):
                        lo, hi = known.get(l, start), known.get(r, end)
                        for n in range(l+1, r):
                            known[n] = min(hi, max(lo, expect[n][1]))
                    marks = [(ch, known[n]) for n, ch in enumerate(dst)]
                    method = 'ctc+words'
                    warn("repères CTC complétés par les bornes de mots")
                else:
                    warn("mots différents des lettres alignées, priorité au CTC")
    # Des mots CTC peuvent légèrement se chevaucher. Pas de temps régressif.
    last = start
    ordered = []
    for glyph, t in marks:
        last = max(last, min(end, t))
        ordered.append((glyph, last))
    return ordered, method


def _line(row, duration, root, warnings):
    index = number(row['i'], 'i')
    i = int(index)
    if i < 1 or i != index:
        raise ValueError("numéro de réplique attendu à partir de 1")
    p = str(row['p'])
    if p not in ('I', 'L', 'M'):
        raise ValueError(f"personnage {p!r} inconnu, choisir I, L ou M")
    def warn(msg):
        warnings.append(f"Réplique {i} ({p}) • {msg}")

    start, end = number(row['start'], 'start'), number(row['end'], 'end')
    if end <= start or end <= 0 or start >= duration:
        raise ValueError("bornes de réplique invalides")
    if start < 0 or end > duration:
        warn("réplique rognée aux bords du mix")
    start, end = max(0., start), min(end, duration)
    pauses = _pauses(row.get('pauses') or [], start, end)
    items = row.get("words") or []
    text = str(row.get('text', ''))
    spoken = text
    english = row.get("language") == "en"
    if english and any(c.isdigit() for c in text):
        # Legacy estimates sometimes contain numeric tokens. Never apply the
        # French cleaner to an unexpanded, ambiguous date or code silently.
        from atelier2.english_numbers import expand
        spoken = expand(text)
        if any(c.isdigit() for c in spoken):
            warn("nombre anglais ambigu, écrire le nombre en lettres pour un calage fiable")
        elif not row.get("marks"):
            items = [(expand(str(w)), a, b) for w, a, b in items]
    words = _read_words(items, start, end, retain_numbers=english and not row.get("marks"))
    if row.get('words') and not words and not row.get('marks'):
        raise ValueError("tous les mots sont hors réplique, vérifier les temps globaux")
    marks, method = _complete(row.get('marks') or [], words, spoken, start, end, pauses, warn)
    if english and words and not any(c.isalpha() for c, _ in marks):
        marks, method = [], "energy"
    if method == 'ctc' and row.get('source_calage') == 'appuis_cpu':
        method = 'appuis_cpu'
    if not words:
        words = _words_from_marks(marks, start, end)
    dry = None
    dry_start = start
    if row.get('dry'):
        dry = root / Path(row['dry'])
        if row.get('dry_start') is not None:
            dry_start = number(row['dry_start'], 'dry_start')
        else:
            warn("début du WAV non précisé, positionné au début de la réplique")
    air = None
    if row.get('respiration_jeu'):
        from atelier2.calage._reactions import lire
        air = lire(row['respiration_jeu'], start, end, duration, pauses)
    language = row.get("language", "fr")
    if language == "en":
        from .anglais import anchors as english_anchors
        tags = english_anchors(marks, pauses, measured=method.startswith("ctc"))
    else:
        tags = anchors(marks, pauses)
    return Line(i, p, text, start, end, marks, words, pauses, tags,
                dry, dry_start, method, air, language)


def read_project(source):
    """Accepte le dictionnaire de mixage ou le chemin de son JSON UTF-8."""
    path = None
    if isinstance(source, dict):
        dataset, root = source, Path.cwd()
    else:
        path = Path(source).resolve()
        dataset = json.loads(path.read_text(encoding='utf-8-sig'))
        root = path.parent
    if not isinstance(dataset, dict) or not isinstance(dataset.get('lines'), list):
        raise ValueError("objet de mixage avec une liste lines attendu")
    duration = number(dataset['duration'], 'duration')
    sr = number(dataset.get('sr', 48000), 'sr')
    if duration <= 0 or sr <= 0 or not sr.is_integer():
        raise ValueError("duration ou sr invalide")
    warnings = []
    lines = []
    seen = set()
    for j, row in enumerate(dataset['lines'], 1):
        try:
            line = _line(row, duration, root, warnings)
        except (ValueError, KeyError, TypeError) as e:
            raise ValueError(f"lines[{j-1}] • {e}") from e
        if line.i in seen:
            raise ValueError(f"identifiant de réplique dupliqué {line.i}")
        seen.add(line.i)
        lines.append(line)
    lines.sort(key=lambda l: l.i)
    if any(l.i != j for j, l in enumerate(lines, 1)):
        warnings.append("numérotation discontinue, vérifier l’ordre des lignes dans le découpage vidéo")
    return Project(str(dataset.get('id', 'mix')), duration, int(sr), lines, path, warnings)
