# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Jeu des marionnettes. Translations, rotations et dessins de la planche d’origine."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Intention:
    height: float = 0
    asymmetry: float = 0
    brow: float = 0
    tilt: float = 0
    lids: float = 0
    lip_set: int = 2
    focus: float = 0
    down: float = 0
    chin: float = 0


# Hauteur et dissymétrie dans le repère dessiné 288 × 512, angles en degrés.
# Les yeux se déplacent ensemble par choix de cases, jamais par étirement.
TONES = {
    "conversation": Intention(),
    "confidence": Intention(.3, .55, 1., .85, .12, 2, .05, 0, -.6),
    "tendre": Intention(.8, .2, 3.1, .95, .12, 3, .04, 0, -.32),
    "ironique": Intention(.8, 2.45, -2.2, -1.55, .25, 3, .115),
    "sourire": Intention(1., .25, 2.7, .72, .12, 3, .06, 0, .5),
    "doute": Intention(.85, 1.65, 2., -1.5, .02, 1),
    "agacement": Intention(-.85, .25, -10.8, 1.05, .20, 1, .155, 0, -.64),
    "appel": Intention(1.75, .15, 3.4, 1.2, 0, 2, .07, -.08, 1.3),
    "fragile": Intention(.8, .7, 4.7, -.7, .12, 1, -.09, .12, -.72),
    "retenue": Intention(.05, .32, -.9, -.45, .12),
    "professionnel": Intention(.4, 0., 0., .1),
    "surprise": Intention(2.35, .5, 3.8, -1.55, 0, 2, .07, 0, .87),
    "complice": Intention(.72, 1.68, 1.85, 1.75, .19, 3, .125, 0, -.08),
    "impatient": Intention(-.31, 1.55, -3.82, -.76, .15, 1, .12, .04, .44),
    "secret": Intention(.08, .9, -.4, 1.75, .23, 2, .115, .04, -1.12),
    "decu": Intention(.22, .43, 3.65, -1.7, .22, 1, -.11, .21, -1.65),
    "peur": Intention(1.9, .45, 5.8, -1.98, 0, 1, .08, -.05, .6),
    "soulagement": Intention(.22, .12, 2.55, 1.2, .24, 3, -.025, .04, -1.1),
    "fatigue": Intention(-.45, .75, 1.42, -2., .34, 1, -.08, .16, -1.65),
    "excuse": Intention(.7, 1., 4.25, 1.85, .1, 1, -.095, .15, -.97),
    "froid": Intention(-.43, .13, -2.73, -.1, .26, 2, .015, 0, .4),
    "contenu": Intention(-.8, .52, -5.45, .12, .24, 1, .095, 0, -.32),
    "enthousiasme": Intention(2.1, .51, 3.52, 1.37, .09, 4, .105, 0, 1.23),
    "bouscule": Intention(1.23, .79, -2., 1.62, .01, 2, .08, 0, -.68),
    "rire": Intention(1.8, .48, 2.1, -1.8, .31, 4, .032, -.135, 1.48),
    "sanglot": Intention(1.18, .54, 7.3, 1.32, .285, 0, -.09, .22, -1.86),
    "panique": Intention(3.25, .48, 8.5, -2.45, 0, 1, .13, -.075, 1.53),
    "glace": Intention(-.96, .12, -5.6, -.18, .28, 1, .13, 0, .22),
}


def tone(source, line):
    guide = source.directions.get(line)
    return guide.first if guide and guide.dose else "conversation"


def _lip(label, dose):
    row = TONES[label].lip_set
    if dose < 22:
        return None
    if dose < 60:
        return min(3, max(1, row))
    return row


def with_lips(data, code):
    """Modifier seulement la rangée d’expression. La pose et l’ouverture demeurent identiques."""
    track = data.tracks[code]
    result = []
    phases = {i: (guide.frame(data), _lip(guide.first, guide.dose), _lip(guide.last, guide.dose))
              for i, guide in data.source.directions.items()}
    for frame, (tile, i) in enumerate(zip(track["atlas"], track["i"]), data.start):
        if not i:
            result.append(tile)
            continue
        pivot, first, last = phases[i]
        block = last if frame >= pivot else first
        result.append(tile if block is None else tile % 47 + block * 47)
    return result


def _smooth(x):
    x = min(1., max(0., x))
    return x * x * (3 - 2 * x)


def _pulse(time, center, width):
    return _smooth(1. - abs(time - center) / width)


def _blend(a, b, t):
    if t <= 0:
        return a
    if t >= 1:
        return b

    def between(x, y):
        return x + t * (y - x)

    return Intention(between(a.height, b.height), between(a.asymmetry, b.asymmetry),
                     between(a.brow, b.brow), between(a.tilt, b.tilt), between(a.lids, b.lids),
                     b.lip_set if t >= .5 else a.lip_set, between(a.focus, b.focus),
                     between(a.down, b.down), between(a.chin, b.chin))


def _blink_times(rows, length, art, protected):
    """Épargner les mots décisifs et laisser le temps de lire la réaction du partenaire."""
    first, interval = {"I": (2.85, 5.6), "L": (4.2, 6.1), "M": (3.55, 6.55)}[art]
    times = []
    ends = [line["end"] + .08 for line in rows]
    goal = first
    while goal < length - .32:
        nearby = [end for end in ends if goal - .47 < end < min(goal + .6, length - .27)]
        t = min(nearby, key=lambda x: abs(goal - x)) if nearby else goal
        choices = (t, t + .4, t - .4)
        safe = next((p for p in choices if .28 < p < length - .25
                     and (not times or p - times[-1] >= 4.8)
                     and all(abs(p - mark) > .32 for mark in protected)), None)
        if safe is not None:
            times.append(safe)
        goal = (safe if safe is not None else goal) + interval
    return times


@dataclass(frozen=True)
class Reaction:
    peak: float
    speaker: str
    number: int
    name: str
    pose: Intention
    force: float
    trigger: str


def _answer(label, previous):
    if label in ("panique", "surprise") and previous in ("complice", "ironique", "rire"):
        return "Amusement", Intention(1., 1.55, 1.7, 1.22, .22, 2, .135, 0, .55)
    if label in ("rire", "sourire", "complice", "tendre", "soulagement", "enthousiasme"):
        return "Complicité", Intention(.65, 1.25, 1.5, 1.38, .19, 2, .13, 0, .21)
    if label in ("agacement", "appel", "impatient", "contenu", "panique", "peur", "surprise"):
        return "Sursaut", Intention(2.9, .3, 3.2, -1.65, 0, 2, .13, 0, .97)
    if label in ("fragile", "sanglot", "decu", "excuse", "fatigue"):
        return "Inquiétude", Intention(.75, .47, 4.75, 1.58, .08, 2, .09, 0, -.74)
    return "Réserve", Intention(.14, 1.57, -1.6, -.9, .18, 2, .12, 0, -.67)


def _partner(data, rows, role, glances):
    """Une seule réponse silencieuse par bascule, sans occuper une réplique du partenaire."""
    result = []
    src = data.source
    for ix, row in enumerate(rows):
        number = row["i"]
        guide = src.directions[number]
        if (guide.dose < 30 or row["p"] == role
                or any(s["type"] == "regard" and s["i"] == number for s in src.suggestions)):
            continue
        if guide.active:
            peak = guide.seconds + .275
            trigger = "la bascule"
        else:
            # Une réaction au premier appui de la voix suffit pour un rire ou un sanglot.
            # Ne pas confondre une audition de plusieurs rôles avec une conversation.
            if (not guide.explicit or guide.dose < 75 or len(src.roles) != 2
                    or guide.first not in ("rire", "sanglot", "panique", "glace", "peur", "agacement")
                    or row["end"] - row["start"] < .65):
                continue
            start = math.floor(row["start"] * data.fps)
            stop = min(data.frames, math.ceil((row["start"] + .38) * data.fps))
            track = data.tracks[row["p"]]
            accent = max((k for k in range(start, stop) if track["i"][k] == number),
                         key=lambda k: track["rms"][k], default=None)
            if accent is None or track["rms"][accent] <= 0:
                continue
            peak = (accent + .5) / data.fps + .275
            trigger = "l’appui vocal"
        if len(src.roles) == 2:
            other = next(p for p in src.roles if p != row["p"])
        else:
            # À trois, ne pas faire réagir tous les personnages à l’unisson.
            if ix + 1 == len(rows) or rows[ix+1]["start"] - row["end"] > 1.4:
                continue
            other = rows[ix+1]["p"]
        if other != role:
            continue
        if (peak > src.duration - .12 or any(abs(peak - t) < .67 for t in glances)
                or result and peak - result[-1].peak < 1.):
            continue
        if any(r["p"] == role and r["start"] - .26 < peak < r["end"] + .26 for r in rows):
            continue
        prior = next((src.directions[r["i"]].last for r in reversed(rows[:ix])
                      if r["p"] == role and 0 < peak - r["end"] <= 2.5
                      and src.directions[r["i"]].dose >= 30), "")
        name, pose = _answer(guide.last, prior)
        result.append(Reaction(peak, row["p"], number, name, pose, .46 + .0054 * guide.dose, trigger))
    return result


@dataclass
class Acting:
    head: list
    bounce: list
    left: list
    right: list
    lift_left: list
    lift_right: list
    eyes: list
    blinks: list
    accents: list
    reactions: list


def perform(data, role, art, focus_y, reactions=True):
    source = data.source
    side = 1 if art == "L" else -1
    rows = sorted(source.timeline["lines"], key=lambda r: r["start"])
    track = data.tracks[role]
    spoken, listens, protected = [], [], []
    reacts = [s["t"] for s in source.suggestions if s["personnage"] == role and s["type"] == "regard"] if reactions else []
    protected.extend(reacts)
    answers = _partner(data, rows, role, reacts) if reactions else []
    protected.extend(answer.peak for answer in answers)
    for idx, row in enumerate(rows):
        if row["p"] != role:
            continue
        start, end = row["start"], row["end"]
        details = source.details.get(row["i"], {})
        if reactions and details.get("ecoute"):
            listens.append(start)
        elif reactions and idx and rows[idx - 1]["p"] != role:
            last = rows[idx - 1]
            glance = None
            if start - last["end"] >= .48:
                glance = min(start - .23, last["end"] + .25)
            elif last["text"].rstrip().endswith("?") and start - last["end"] >= .12:
                glance = last["end"] - .085
            if (glance is not None and not any(r.number == last["i"] or abs(r.peak - glance) < .72 for r in answers)
                    and not any(abs(g - glance) < .72 for g in reacts)):
                reacts.append(glance)
        guide = source.directions[row["i"]]
        pivot = guide.frame(data) - data.start
        if guide.active:
            protected.append(guide.seconds)
        direction = details.get("direction")
        lively = isinstance(direction, dict) and direction.get("rythme") == "vif"
        k0 = max(0, math.floor(start * data.fps))
        k1 = min(data.frames, math.ceil(min(end, start + .32) * data.fps))
        first = max(range(k0, k1), key=lambda k: track["rms"][k], default=k0)
        accent = (first + .5) / data.fps
        span = max(1., min(.145, .23 * (end - start)) * data.fps)
        spoken.append((start, end, guide, pivot, span, accent, lively))
    blinks = _blink_times(rows, source.duration, art, protected)
    heading, bob, left, right, rise_l, rise_r, eyes = [], [], [], [], [], [], []
    for frame in range(data.frames):
        t = (frame + .5) / data.fps
        amount = beat = aversion = force = 0.
        pose = TONES["conversation"]
        for start, end, guide, pivot, span, accent, lively in spoken:
            if t < start - .16 or t > end + .26:
                continue
            weight = _smooth((t - start + .16) / .24) * _smooth((end + .26 - t) / .35)
            if weight < amount:
                continue
            amount = weight
            force = weight * (guide.dose / 80. if guide.explicit else 1.)
            if guide.active:
                # Le milieu de la rotation tombe sur la même image que la nouvelle rangée de lèvres.
                blend = _smooth(.5 + (frame - pivot) / (2 * span))
                pose = _blend(TONES[guide.first], TONES[guide.last], blend)
            else:
                pose = TONES[guide.first]
            beat = _pulse(t, accent + .025, .22 if lively else .305) * (1. if lively else .6)
            aversion = (_pulse(t, end - .18, .29) if guide.first in ("fragile", "retenue")
                        and not guide.explicit and end - start > .52 else 0.)
        glance = max((_pulse(t, x + .09, .39) for x in reacts), default=0.)
        nod = max((_pulse(t, x + .13, .26) for x in listens), default=0.)
        blink = max((min(1., max(0., (1 - abs(t - x) / .13) * 1.42)) for x in blinks), default=0.)
        # L’œil précède légèrement les sourcils. Le partenaire ne change jamais de bouche.
        response, orient = 0., 0.
        ans = TONES["conversation"]
        for answer in answers:
            dt = t - answer.peak
            if -.19 < dt < .49:
                available = 0 if track["i"][frame] else 1. - amount
                orient = available * answer.force * _smooth((dt + .19) / .14) * _smooth((.49 - dt) / .32)
                response = available * answer.force * _smooth((dt + .13) / .13) * _smooth((.42 - dt) / .37)
                ans = answer.pose
        tilt = force * pose.tilt + 1.32 * glance - .53 * beat + .55 * nod + ans.tilt * response
        heading.append(math.radians(side * min(3.2, max(-3.2, tilt))))
        y_shift = -.87 * beat + .68 * glance - 2.05 * nod + pose.chin * force + ans.chin * response
        bob.append(.01 * min(3., max(-3., y_shift)))
        x = .5 + side * (.17 - .045 * amount + .105 * glance + force * pose.focus + orient * ans.focus)
        y = focus_y + (.70 - focus_y) * aversion + force * pose.down
        lids = max(min(.4, force * pose.lids + response * ans.lids), blink)
        eyes.append((min(.83, max(.17, x)), min(.70, max(.33, y)), lids))
        angle = pose.brow * force + 2.1 * glance - 1.35 * beat + ans.brow * response
        asym = side * (pose.asymmetry * force + ans.asymmetry * response)
        left.append(math.radians(angle + asym * 1.25))
        right.append(math.radians(-angle + asym * 1.25))
        rise = pose.height * force + .54 * beat + 1.25 * glance - .75 * blink + ans.height * response
        rise_l.append(.01 * (rise - asym))
        rise_r.append(.01 * (rise + asym))
    return Acting(heading, bob, left, right, rise_l, rise_r, eyes, blinks, reacts, answers)


