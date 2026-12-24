# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Interpréter les directions du studio sur l’horloge du mix livré."""

from dataclasses import dataclass
import hashlib
import json
import math
import re
import unicodedata


# Les codes sont ceux du studio, les libellés servent aussi aux marqueurs Blender.
LABELS = {
    "conversation": "Naturel", "sourire": "Joie", "complice": "Complicité",
    "agacement": "Colère", "impatient": "Agacement", "confidence": "Voix basse",
    "secret": "Secret", "fragile": "Gorge nouée", "decu": "Déception",
    "tendre": "Tendresse", "ironique": "Ironie sèche", "surprise": "Surprise",
    "appel": "Appel", "doute": "Hésitation", "peur": "Peur",
    "soulagement": "Soulagement", "fatigue": "Fatigue", "excuse": "Gêne",
    "froid": "Froideur", "contenu": "Colère retenue", "enthousiasme": "Enthousiasme",
    "bouscule": "Précipitation", "rire": "Rire", "sanglot": "Sanglot",
    "panique": "Panique", "glace": "Glace",
    # Deux tons des anciennes créations de la série.
    "retenue": "Retenue", "professionnel": "Professionnel",
}


def _tokens(text):
    # Même découpe d’apostrophes et de mots composés que le studio.
    raw = unicodedata.normalize("NFD", text.casefold().replace("œ", "oe"))
    return re.findall("[a-z0-9]+", "".join(c for c in raw if not unicodedata.combining(c)))


def _matches(words, phrase):
    if not isinstance(words, list):
        return []
    motif = _tokens(phrase)
    if not motif:
        return []
    tokens, ids = [], []
    for i, word in enumerate(words):
        if not isinstance(word, (tuple, list)) or len(word) != 3 or not isinstance(word[0], str):
            return []
        for token in _tokens(word[0]):
            tokens.append(token)
            ids.append(i)
    return [ids[j] for j in range(len(tokens) - len(motif) + 1) if tokens[j:j+len(motif)] == motif]


def _number(x, minimum, maximum):
    return type(x) in (int, float) and minimum <= x <= maximum and math.isfinite(x)


def _word(row, details, phrase, fps):
    """Heure exacte du premier mot, puis repli sur la case si l’annexe manque."""
    timed = details.get("words")
    frames = row.get("words")
    precise, native = _matches(timed, phrase), _matches(frames, phrase)
    if len(native) > 1 or len(precise) > 1:
        return None
    if len(precise) == 1:
        k = precise[0]
        _, start, end = timed[k]
        if _number(start, row["start"] - .04, row["end"]) and _number(end, start, row["end"] + .04):
            # Un temps périmé ne doit pas déplacer l’expression sur un autre mot.
            if native and abs(math.floor(start * fps + 1.e-7) - frames[native[0]][1]) > 1:
                return None
            return max(start, row["start"]), "mot", native[0] if native else -1
    if len(native) == 1:
        k = native[0]
        return frames[k][1] / fps, "image", k
    return None


@dataclass(frozen=True)
class Direction:
    first: str
    last: str
    dose: float
    origin: str
    pivot: str = ""
    center: float = 50.
    seconds: float = 0.
    point: str = ""
    word_index: int = -1

    @property
    def active(self):
        return self.dose > 0 and self.first != self.last

    @property
    def precise(self):
        return self.point in {"mot", "image"}

    @property
    def explicit(self):
        return self.origin != "ton"

    def frame(self, data):
        # La première image qui contient le début du mot. Arrondir deux fois
        # ferait dériver les bouches et la bascule à une cadence différente.
        index = math.floor(self.seconds * data.fps + 1.e-7)
        return data.start + max(0, min(data.frames - 1, index))

    def summary(self):
        phrase = LABELS[self.first]
        if self.active:
            phrase += " → " + LABELS[self.last]
        if not self.dose:
            phrase = "Naturel"
        return f"{phrase} · {self.dose:g}/100"

    def mark(self):
        if self.precise:
            return f"« {self.pivot} »"
        return f"{self.center:g} %"

    def explanation(self):
        method = {"mot": "Début du mot aligné", "image": "Début du mot dans la chronologie",
                  "centre": "Position dans la réplique", "repli": "Pivot absent ou ambigu, position estimée"}
        clock = f"{self.seconds:.3f}".replace(".", ",")
        return f"{self.summary()} · {method[self.point]} à {clock} s"


def _expression(raw, origin, row, details, fps, warnings):
    if isinstance(raw, str):
        raw = {"debut": raw}
    if not isinstance(raw, dict):
        return None
    a = raw.get("debut")
    b = raw.get("fin", a)
    dose = raw.get("dose", 68)
    if not (isinstance(a, str) and a in LABELS and isinstance(b, str) and b in LABELS
            and _number(dose, 0, 100)):
        return None
    if a == b or dose == 0:
        return Direction(a, b, dose, origin)
    point = raw.get("pivot", "")
    if not isinstance(point, str) or len(point) > 40:
        return None
    point = point.strip()
    center = raw.get("centre", 50)
    if not _number(center, 5, 95):
        return None
    if point:
        match = _word(row, details, point, fps)
        if match is not None:
            seconds, kind, k = match
            return Direction(a, b, dose, origin, point, center, seconds, kind, k)
        warnings.append(f"Réplique {row['i']} · « {point} » absent ou ambigu. Bascule à {center:g} %.")
    sec = row["start"] + (row["end"] - row["start"]) * center / 100.
    return Direction(a, b, dose, origin, point, center, sec, "repli" if point else "centre")


def _scene_rows(scene, timeline, warnings):
    rows = scene.get("lines", [])
    if not isinstance(rows, list) or not any(isinstance(r, dict)
            and (r.get("expression") or r.get("direction") or r.get("ton")) for r in rows):
        return {}
    known = {r["i"]: r for r in timeline["lines"]}
    valid = str(scene.get("id")) == str(timeline["id"]) and len(rows) == len(known)
    found = {}
    for row in rows:
        if (not isinstance(row, dict) or type(row.get("i")) is not int or row["i"] not in known
                or row["i"] in found or any(row.get(k) != known[row["i"]][k] for k in ("p", "text"))):
            valid = False
            break
        found[row["i"]] = row
    if not valid:
        warnings.append("Scene.json ne correspond pas aux répliques. Ses indications de jeu ont été écartées.")
        return {}
    return found


def directions(timeline, details, scene, warnings):
    scene_rows = _scene_rows(scene, timeline, warnings)
    mapping = {}
    for row in timeline["lines"]:
        i = row["i"]
        info = details.get(i, {})
        scene_line = scene_rows.get(i, {})
        for record, origin in ((info, "Reperes.json"), (scene_line, "Scene.json"), (row, "chronologie")):
            raw = record.get("expression")
            if raw is None:
                continue
            choice = _expression(raw, origin, row, info, timeline["fps"], warnings)
            if choice is not None:
                mapping[i] = choice
                break
            warnings.append(f"Réplique {i} · expression invalide dans {origin}.")
        else:
            for record in (info, row, scene_line):
                guide = record.get("direction")
                ton = guide.get("ton") if isinstance(guide, dict) else record.get("ton")
                if isinstance(ton, str) and ton.strip().lower() in LABELS:
                    break
            else:
                ton = "conversation"
            ton = ton.strip().lower()
            mapping[i] = Direction(ton, ton, 68, "ton")
    # Les corrections de dose ou de mot doivent être signalées même si les
    # lèvres et le fichier timeline.json n’ont pas changé d’un seul octet.
    stable = [(key, vars(val)) for key, val in sorted(mapping.items())]
    signature = hashlib.sha256(json.dumps(stable, sort_keys=True).encode("utf8")).hexdigest()
    return mapping, signature

