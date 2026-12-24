# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Jeu du corps sur l’horloge du mix. Calcul en pixels de travail, sans bpy."""

from dataclasses import dataclass
import math

from . import appuis, presence


# Inclinaison vers le partenaire (°), haussement (px), ouverture du bras,
# flexion de l’avant-bras et du poignet (°). Le côté du regard donne le signe.
POSES = {
    "conversation": (.05, .00, .05, .10, .0),
    "sourire": (.21, .24, .75, 1.1, .8),
    "complice": (.38, .10, .48, 1.4, 1.2),
    "agacement": (.64, .12, 1.24, 2.0, 1.0),
    "impatient": (.49, .13, 1.12, 1.4, 1.2),
    "confidence": (.53, -.32, -.64, 1.6, 1.2),
    "secret": (.69, -.39, -.88, 2., 1.65),
    "fragile": (.18, -.75, -.76, .26, -.9),
    "decu": (-.08, -.64, -.72, -.46, -1.1),
    "tendre": (.32, -.24, -.36, 1.35, .8),
    "ironique": (-.28, .15, .65, .74, .45),
    "surprise": (-.61, .55, 1.7, 2.5, 1.7),
    "appel": (.68, .6, 1.77, 2.9, 2.25),
    "doute": (.18, -.15, .56, .96, 1.3),
    "peur": (-.72, .42, -.82, 2.8, 2.2),
    "soulagement": (-.22, -.56, .56, -.65, -1.4),
    "fatigue": (.13, -.73, -.55, -.68, -1.),
    "excuse": (-.17, -.49, -.82, 1.3, .3),
    "froid": (-.21, .05, -.38, -.35, -.4),
    "contenu": (.20, .04, -.56, .65, .12),
    "enthousiasme": (.71, .69, 1.64, 2.6, 2.35),
    "bouscule": (.67, .26, .84, 1.45, 1.55),
    "rire": (-.32, .26, .72, 1.8, 1.6),
    "sanglot": (.22, -.87, -.95, 1.3, -.9),
    "panique": (-.88, .82, 2.4, 4.1, 3.8),
    "glace": (-.29, .03, -.25, -.2, -.3),
    "retenue": (.07, -.23, -.42, .45, .37),
    "professionnel": (.08, .09, .4, .53, .2),
}

ANSWERS = {
    "Amusement": (-.21, .45, .85, 1.65, 1.2),
    "Complicité": (.37, .13, .51, 1.2, 1.15),
    "Sursaut": (-.71, .69, 1.54, 2.6, 2.35),
    "Inquiétude": (.48, -.49, -.57, 1., .2),
    "Réserve": (-.27, -.22, -.41, .44, -.2),
}

# Origine du costume et repère de taille, d’après les attaches des découpes.
TORSO = {"I": (11, -42), "L": (-5, -49), "M": (11, -35)}
WAIST = {"I": (0, 166), "L": (-7, 153), "M": (22, 167)}


@dataclass
class Arm:
    upper: list
    sleeve: list
    hand: list


@dataclass
class Motion:
    angle: list
    x: list
    y: list
    arms: tuple
    emphases: tuple = ()


def _ease(x):
    x = max(0., min(1., x))
    return x * x * (3 - 2 * x)


def _valid(x, low, high):
    return type(x) in (int, float) and low <= x <= high


def _map(value):
    return value if isinstance(value, dict) else {}


def _entries(value):
    return value if isinstance(value, list) else ()


class _Score:
    """Superposition d’impulsions localisées. Hors des événements, repos complet."""

    def __init__(self, data, role):
        self.fps = data.fps
        self.track = data.tracks[role]
        self.values = [[0.] * 5 for _ in range(data.frames)]
        self.protected = []
        # Fondre l’écoute avant et après les répliques, y compris si le duo
        # se coupe la parole. Le mouvement n’est jamais tronqué en une image.
        self.silence = [1.] * data.frames
        for walk in (range(data.frames), reversed(range(data.frames))):
            distance = data.fps
            for k in walk:
                distance = 0 if self.track["i"][k] else distance + 1
                self.silence[k] = min(self.silence[k], _ease(distance / (.18 * data.fps)))

    def frames(self, start, end):
        first = max(0, math.floor(start * self.fps))
        last = min(len(self.values), math.ceil(end * self.fps))
        for k in range(first, last):
            yield k, (k + .5) / self.fps

    def pulse(self, peak, attack, release, pose, force=1., silent=False):
        for k, t in self.frames(peak - attack, peak + release):
            duration = attack if t < peak else release
            gain = _ease(1 - abs(t - peak) / duration) * force
            if silent:
                gain *= self.silence[k]
            for i, target in enumerate(pose):
                self.values[k][i] += target * gain

    def gesture(self, peak, attack, release, pose, force=1.):
        # Conserver l’instant du geste pour alléger un éventuel mot d’appui.
        self.protected.append(peak)
        self.pulse(peak, attack, release, pose, force)

    def peak(self, number, a, b):
        # Appui réellement sonore, lissé sur trois images pour ignorer un pic isolé.
        rms = self.track["rms"]
        candidates = ((sum(rms[max(0, k-1):k+2]) + rms[k], t)
                      for k, t in self.frames(a, b) if a <= t < b and self.track["i"][k] == number)
        level, t = max(candidates, default=(0., a))
        return (t, min(1., level / .53)) if level > .003 else (a, 0.)

    def breath(self, start, end, details, force, air=None):
        # Les pauses sont au temps du mix. Les interventions de souffle sont
        # exprimées en secondes dans la réplique, avant ajout de son départ.
        gaps = []
        for pair in _entries(details.get("pauses")):
            if (isinstance(pair, list) and len(pair) == 2 and _valid(pair[0], start, end)
                    and _valid(pair[1], pair[0] + .22, end)):
                gaps.append((pair[0], pair[1], .65))
        for item in _entries(_map(details.get("souffle")).get("interventions")):
            a, b = _map(item).get("debut_s"), _map(item).get("fin_s")
            if _valid(a, 0., end - start) and _valid(b, a + .05, end - start):
                gaps = [gap for gap in gaps if gap[1] <= start + a or gap[0] >= start + b]
                gaps.append((start + a, start + b, 1.))
        for a, b, strength in gaps:
            if air and air["debut"] < b and air["fin"] > a:
                continue
            self.pulse(b - .04, min(.38, b - a), .39, (.06, .40, .36, .18, .08), strength * force)

    def laughter(self, number, start, end, force):
        # Deux attaques au plus, seulement quand l’enregistrement les porte.
        t, volume = self.peak(number, start, min(start + .36, end))
        if volume:
            self.gesture(t + .05, .095, .17, (-.21, .85, 1.18, .8, 1.), volume * force)
            other, volume = self.peak(number, t + .18, min(t + .52, end))
            if volume:
                self.gesture(other + .05, .10, .22, (.15, .59, .77, .48, .84), volume * force)

    def props(self, start, end, details):
        # Même horloge que les bruitages du studio. Le geste accompagne le son.
        cue = details.get("geste")
        if cue == "bol":
            contact = end + .014
            self.gesture(contact - .34, .42, .30, (.12, .27, 1.85, 5.2, 3.6))
            self.gesture(contact, .25, .36, (.47, -.73, -.63, -1.4, -2.1))
        elif cue == "cavalcade":
            # Le bruit commence .635 s avant la voix. Laisser le temps de l’entendre.
            self.gesture(start - .405, .15, .58, (-.78, .69, 2.63, 4., 3.7))
        elif cue == "papier":
            words = _entries(details.get("words"))
            word = words[0] if words and isinstance(words[0], list) else ()
            pick = word[2] - .04 if len(word) == 3 and _valid(word[2], start, end) else start + .24
            self.gesture(pick + .04, .29, .58, (.38, -.23, -.22, 2.6, 1.9))
        elif cue == "decroche":
            self.gesture(start - .07, .21, .65, (.26, .34, .66, 2.95, 1.8))
        elif cue in ("tasse", "couvert", "cles"):
            contact = start - {"tasse": .21, "couvert": .37, "cles": .42}[cue]
            self.gesture(contact, .26, .42, (.31, -.44, .57, 1.85, -1.5))

    def phrase(self, row, guide, details, gap, response):
        a, b, number = row["start"], row["end"], row["i"]
        space = _map(details.get("espace"))
        soft = space.get("whisper") is True or guide.first in ("confidence", "secret")
        intensity = guide.dose / 80 if guide.explicit else .72
        strength = intensity * (.76 if soft else 1.)
        first, last = POSES[guide.first], POSES[guide.last]
        # La tête et le regard conduisent la bascule. Le buste suit, puis les bras.
        pivot = guide.seconds if guide.active else a
        self.protected.append(a)
        if guide.active:
            self.protected.append(pivot)
        distance, final = space.get("distance"), space.get("end_distance")
        approach = 0.
        if _valid(distance, .01, 100.) and _valid(final, .01, 100.):
            approach = min(.42, max(-.42, (distance - final) * .48))
        for k, t in self.frames(a - .13, b + .44):
            gain = _ease((t - a + .13) / .31) * _ease((b + .44 - t) / .54) * intensity
            blend = _ease((t - pivot + .10) / .34) if guide.active else 0.
            for i in range(5):
                self.values[k][i] += gain * (first[i] + (last[i] - first[i]) * blend)
            progress = _ease((t - a) / max(.01, b - a))
            self.values[k][0] += gain * (approach * progress + (.18 if soft else 0.))
        # Prise d’air avant la phrase. La réponse au partenaire n’est amorcée
        # que s’il y a effectivement un blanc entre les deux tours de parole.
        air = row.get("respiration_jeu")
        if gap >= .18 and details.get("geste") != "cavalcade" and (not air or air["position"] != "avant"):
            self.pulse(a - .055, min(.35, gap - .05), .38, (.055, .38, .27, .23, .21), strength)
            if response and gap >= .29:
                self.pulse(a - .10, min(.48, gap - .09), .53, (.36, .04, .18, .69, .57), intensity)
        self.breath(a, b, details, intensity, air)
        # L'impulsion des épaules précède la tête à l'inspiration. Le rire
        # ne lance pas un mouvement de bras complet à chaque syllabe.
        for name, peak, attack, release, weight in presence.vocalises(row, self.track, self.fps):
            pose = {
                "bref": (-.065, .44, .18, .27, .12),
                "inspire": (-.14, .78, .25, .34, .21),
                "souffle": (.19, -.78, -.31, -.58, -.14),
                "retenu": (.16, .54, .42, .36, .25),
                "rire": (-.29, .91, .64, .67, .46),
            }[name]
            lead = -.042 if name in ("bref", "inspire") else .032
            self.gesture(peak+lead, attack+.016, release+.043, pose, weight)
        peak, volume = self.peak(number, a, min(b, a + .48))
        if volume:
            self.gesture(peak + .06, .16, .31, (.11, -.31, .27, .51, .47), strength * volume)
        if guide.active:
            self.pulse(pivot + .14, .19, .36, (.10, -.16, .46, .54, .44), strength)
        for label, onset, stop in ((guide.first, a, pivot if guide.active else b),
                                   (guide.last, pivot if guide.active else b, b)):
            if onset >= stop:
                continue
            if label == "rire":
                self.laughter(number, onset, stop, intensity)
            elif label in ("surprise", "peur", "panique"):
                self.gesture(onset + .13, .135, .42, (-.62, .58, 1.82, 2.1, 1.94), intensity)
            elif label in ("fragile", "decu", "sanglot", "soulagement"):
                self.pulse(onset + .28, .32, .62, (.06, -.31, -.47, -.47, -.77), intensity)
        self.props(a, b, details)


def _arm(score, sign, near):
    """Décaler légèrement le poignet et atténuer le bras de l’arrière-plan."""
    force, lag = (1., 0.) if near else (.48, .045)
    channels = []
    for index, delay, cap, side in ((2, .02, 4., sign), (3, .05, 7.5, -sign), (4, .08, 8., -sign)):
        values = []
        for k in range(len(score.values)):
            at = max(0., k - (delay + lag) * score.fps)
            j = int(at)
            a, b = score.values[j][index], score.values[min(j + 1, len(score.values)-1)][index]
            value = a + (b - a) * (at - j)
            fade = _ease(min(k, len(score.values) - k - 1) / (.18 * score.fps))
            values.append(side * math.radians(cap * math.tanh(value * force / cap)) * fade)
        channels.append(values)
    return Arm(*channels)


def perform(data, role, art, acting, factor, reactions=True, rest_angle=0.):
    """Une animation additive, sans variation d’échelle ni oscillateur de repos."""
    score = _Score(data, role)
    last_end, last_actor = 0., None
    for row in sorted(data.source.timeline["lines"], key=lambda item: item["start"]):
        if row["p"] == role:
            i = row["i"]
            score.phrase(row, data.source.directions[i], data.source.details.get(i, {}),
                         row["start"] - last_end, reactions and last_actor not in (None, role))
        if row["end"] >= last_end:
            last_end, last_actor = row["end"], row["p"]
    if reactions:
        for response in acting.reactions:
            score.pulse(response.peak + .065, .165, .50, ANSWERS[response.name], response.force, silent=True)
        for t in acting.accents:
            score.pulse(t + .16, .20, .47, (.24, .14, .34, .6, .35), silent=True)
    emphases = appuis.shaped(data.source, role, acting, score.protected)
    for cue in emphases:
        # Une seule ponctuation, sans relancer le bras ni le poignet.
        score.pulse(cue.beat, .145, .27, (.16, -.22, 0., 0., 0.), cue.weight)
    side = 1 if art == "L" else -1
    wx = (TORSO[art][0] + WAIST[art][0]) * factor
    wy = (TORSO[art][1] - WAIST[art][1]) * factor
    c, s = math.cos(rest_angle), math.sin(rest_angle)
    wx, wy = wx * c - wy * s, wx * s + wy * c
    limit = min(math.radians(1.2), 3.55 / max(1., abs(wy) + .011 * abs(wx)))
    angles, x, y = [], [], []
    for k, (lean, lift, *_) in enumerate(score.values):
        fade = _ease(min(k, data.frames - 1 - k) / (.18 * data.fps))
        value = -side * limit * math.tanh(math.radians(lean) / limit) * fade
        angles.append(value)
        # La racine est au cou. Compenser la rotation pour garder la taille
        # sur son axe et n’imprimer que le déplacement vertical du souffle.
        x.append(wx * (1 - math.cos(value)) + wy * math.sin(value))
        dy = wy * (1 - math.cos(value)) - wx * math.sin(value) + fade * lift
        y.append(1.38 * math.tanh(dy / 1.38))
    return Motion(angles, x, y, (_arm(score, side, False), _arm(score, -side, True)), emphases)


def follow(anchor, tip, angles, previous=None):
    """Delta de l’extrémité d’un segment rigide, dans les unités de ses attaches."""
    x, y = tip[0] - anchor[0], tip[1] - anchor[1]
    dx, dy = [], []
    for k, angle in enumerate(angles):
        c, s = math.cos(angle) - 1., math.sin(angle)
        dx.append(c * x - s * y + (previous[0][k] if previous else 0.))
        dy.append(s * x + c * y + (previous[1][k] if previous else 0.))
    return dx, dy
