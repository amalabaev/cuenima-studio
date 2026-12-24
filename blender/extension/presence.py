# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Renforcer le jeu de regard et laisser survivre une intention pendant le silence.

Le visage reste un assemblage de pièces rigides. Les yeux sont des paires
dessinées. La fonction ne touche ni la bouche, ni les canaux de l'artiste.
"""
from dataclasses import replace
import math


def bound(x, a, b):
    return max(a, min(x, b))


def smooth(x):
    x = bound(x, 0., 1.)
    return x * x * (3. - 2. * x)


def pulse(t, peak, attack, release):
    return smooth(1. - abs(t - peak) / (attack if t < peak else release))


def held(t, a, z, attack=.14, release=.37):
    return smooth((t - a + attack) / attack) * smooth((z + release - t) / release)


# Une direction du regard et une posture à lire avant le retour au repos.
# Angle de la tête, hauteur menton, montée et pente des sourcils, dissymétrie,
# déplacement horizontal de la pupille, regard haut/bas, paupières.
ACCENTS = {
    "fragile": (-1.5, -.82, 1.25, 3.8, .63, -.13, .20, .20),
    "sanglot": (1.1, -1., 1.5, 3.4, .68, -.13, .28, .28),
    "sourire": (1.15, .77, .58, 1.9, .15, .08, 0., .14),
    "rire": (-1.7, 1.14, .95, 1.4, .15, -.10, -.24, .34),
    "enthousiasme": (1.2, 1.12, 1.01, 1.8, .26, .06, -.20, .06),
    "complice": (1.5, -.31, .65, 1.75, 1.16, .10, -.08, .11),
    "tendre": (1.55, -.38, .72, 1.4, .26, .09, .12, .16),
    "surprise": (-1.64, 1.18, 1.65, 1.8, .35, .14, -.19, 0.),
    "peur": (-2., 1.05, 1.92, 3.8, .41, .16, -.18, 0.),
    "panique": (-1.75, 1.65, 1.59, 3.28, .3, .13, -.16, 0.),
    "appel": (1.9, 1.64, 1.58, -3.6, .27, .12, -.11, 0.),
    "secret": (1.58, -1.37, .6, .58, .86, .07, .02, .15),
    "confidence": (1.06, -.73, .56, 1.7, .69, .14, .08, .15),
    "doute": (-1.41, -.49, 1.11, 3., 1.22, -.14, .16, .12),
    "decu": (-1.95, -1.55, .12, 2.4, .61, -.09, .26, .13),
    "excuse": (1.59, -.88, .36, 3., .83, -.18, .23, .17),
    "fatigue": (-1.52, -1.62, -.32, .81, .52, -.13, .24, .20),
    "ironique": (-1.48, .6, .53, -2.4, 1.48, .08, .05, .13),
    "impatient": (-.94, -.62, .16, -3.7, .89, .09, .09, .17),
    "agacement": (1.5, -1.31, -.47, -5.25, .63, .11, .08, .14),
    "contenu": (.65, -.52, -.29, -3.68, .47, .10, .13, .15),
    "glace": (.42, -.64, -.37, -4.27, .06, .12, .13, .12),
    "froid": (-.55, -.19, -.21, -2.64, .16, .12, .13, .19),
    "soulagement": (1.65, -1.69, .21, 1.23, .27, -.14, .18, .27),
}
DEFAULT = (0.,) * 8
SUSPEND = {"peur", "fragile", "sanglot", "panique", "surprise", "decu", "contenu", "doute"}


# Rotation de la tête, haussement, sourcils, regard vers le bas et paupières.
# Le corps dispose de sa propre amplitude. La bouche est déjà définie par
# l'atelier, sur la même horloge que le son de la respiration.
AIR = {
    "souffle": (1.25, -1.44, -.47, .104, .29),
    "bref": (-.62, .84, .38, -.025, .03),
    "inspire": (-1.19, 1.49, .75, -.050, .01),
    "retenu": (-.87, .93, .38, .023, .29),
    "rire": (-1.53, 1.53, .62, -.044, .38),
}


def vocalises(row, track, fps):
    """Une impulsion par souffle, jusqu’à deux pour un vrai rebond du rire."""
    air = row.get("respiration_jeu")
    if not air:
        return ()
    a, b = air["debut"], air["fin"]
    name = air["nature"]
    opening = track["open"]
    def amplitude(j):
        if j < 0 or j >= len(opening) or track["i"][j] != row["i"]:
            return 0.
        return opening[j]
    signal = [(amplitude(j-1)+2*amplitude(j)+amplitude(j+1), (j+.5)/fps)
              for j in range(math.floor(a*fps), math.ceil(b*fps))
              if a <= (j+.5)/fps < b and amplitude(j) > 0.]
    if not signal:
        return ()
    level, peak = max(signal)
    if name in ("retenu", "rire"):
        # Ne chercher une seconde impulsion que de l'autre côté d'un creux.
        others = [(y, t) for y, t in signal if .145 <= abs(t-peak) <= .50]
        second, other = max(others, default=(0., peak))
        cut = min((v for v,t in signal if min(peak,other) < t < max(peak,other)), default=level)
        mute = any(amplitude(j)==0. for j in range(round(min(peak,other)*fps)+1,
                                                      math.floor(max(peak,other)*fps)))
        if second > .42*level and (cut < .84*second or mute):
            return ((name, peak+.018, .121, .225, .98),
                    (name, other+.020, .109, .192, min(.76, second/level)))
        return ((name,peak+.021,.145,.31,1.),)
    if name == "souffle":
        return ((name,.36*peak+.64*b, min(.51, .73*(b-a)), .41, 1.),)
    return ((name,.58*peak+.42*b,min(.30, .60*(b-a)), .26, 1.),)


def _arcs(data, role):
    rows = sorted((l for l in data.source.timeline["lines"] if l["p"] == role), key=lambda l: l["start"])
    for j, line in enumerate(rows):
        start, end = line["start"], line["end"]
        guide = data.source.directions[line["i"]]
        force = min(1.08, guide.dose / 70.)
        if force <= 0:
            continue
        first, last = ACCENTS.get(guide.first, DEFAULT), ACCENTS.get(guide.last, DEFAULT)
        if first == last == DEFAULT:
            continue
        pivot = guide.seconds if guide.active else start
        next_start = rows[j + 1]["start"] if j + 1 < len(rows) else data.source.duration + .3
        # Un regard peut rester suspendu après le mot. Ne pas superposer deux états.
        stop = min(next_start - .05, end + (.95 if guide.last in SUSPEND else .5))
        delay = max(0., min(.36, stop - end))
        plateau = max(end - .05, stop - delay)
        debut = start - min(.06, (end-start) * .11)
        yield (debut, end, pivot, plateau, max(.14, delay), force, first, last, guide)


def jouer(data, role, art, act):
    """Superposer aux courbes initiales des déplacements bornés, communs aux deux yeux."""
    sign = 1 if art == "L" else -1
    arcs = list(_arcs(data, role))
    head, bob = act.head.copy(), act.bounce.copy()
    left, right, up_l, up_r = (x.copy() for x in (act.left, act.right, act.lift_left, act.lift_right))
    eyes = act.eyes.copy()
    fps = data.fps
    vocal = [p for line in data.source.timeline["lines"] if line["p"] == role
             for p in vocalises(line, data.tracks[role], fps)]
    for k in range(data.frames):
        t = (k + .5) / fps
        power, pose = 0., DEFAULT
        offset, away, drop = 0., 0., 0.
        for a, end, pivot, z, release, force, p, q, guide in arcs:
            if t < a - .2 or t > z + release:
                continue
            strength = held(t, a, z, .18, release) * force
            if strength < power:
                continue
            power = strength
            dur = min(.14, max(.065, (end-a)*.16))
            u = smooth(.5 + (t - pivot) / (2. * dur)) if guide.active else 1.
            pose = tuple(v + (w-v)*u for v,w in zip(p,q))
            accent = pivot if guide.active else a+.14
            # Le regard est le premier à changer, la tête freine à la fin du geste.
            offset = (pulse(t, accent + .08, .16, .30) - .44 * pulse(t, accent - .13, .12, .18)) * power
            if guide.last in SUSPEND:
                away = power * pulse(t, end + .16, .19, .38)
                drop = power * held(t, end + .05, z, .14, release)
            else:
                away, drop = 0., 0.
        # Marquer une réaction de celui qui écoute sans déplacer sa bouche.
        answer = max((pulse(t, r.peak+.075, .215, .50) * r.force for r in act.reactions), default=0.)
        answer *= 1. - min(1., power)
        degree, chin, eyebrow, angle, asym, dx, dy, lid = pose
        tilt, lift, raise_brow, down, lid_extra = (0.,) * 5
        if vocal:
            impacts = [(pulse(t, p, a, z)*f, n) for n,p,a,z,f in vocal if p-a <= t < p+z]
            if impacts:
                w,n = max(impacts)
                tilt,lift,raise_brow,down,lid_extra = (w*v for v in AIR[n])
        turn = sign * (tilt + degree * (power + .65 * offset) - .9 * answer - .94 * away)
        head[k] = math.radians(bound(math.degrees(head[k]) + turn, -4.35, 4.35))
        dip = (lift + chin * (power + .8 * offset) + 1.23 * answer - .63 * drop) * .01
        bob[k] = bound(bob[k] + dip, -.04, .04)
        brow = angle * power + 1.82 * answer
        diff = sign * asym * power
        for direction, rot, up in ((1, left, up_l), (-1, right, up_r)):
            rot[k] = math.radians(bound(math.degrees(rot[k])+direction*brow+diff, -14., 14.))
            h = raise_brow + eyebrow * power + 1.2 * answer + .54 * offset + .41 * away - direction * diff
            up[k] = bound(up[k] + .01*h, -.026, .051)
        x,y,v = eyes[k]
        # Conserver les fermetures existantes. Changer la cible en quelques images,
        # avec un bref détour du regard quand un personnage cherche ses mots.
        if v < .6:
            looking = bound(power + .2 * offset, 0., 1.)
            x += sign * (dx * looking - .25 * away + .075 * answer)
            y += down + dy * looking + .14 * away
            if v < .4:
                v = min(.47, v + lid_extra + lid * power)
        eyes[k] = (bound(x, .17, .83), bound(y, .33, .70), v)
    return replace(act, head=head, bounce=bob, left=left, right=right,
                   lift_left=up_l, lift_right=up_r, eyes=eyes)
