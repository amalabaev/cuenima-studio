"""Traduction de graphèmes CTC français en repères du jeu de bouches de l’épisode 14."""
from __future__ import annotations

from typing import NamedTuple
from .lexique import LEXICON

# Ouvertures de référence et ordre des 15 poses dans persos/atelier/catalogue.json.
OPENING = dict(x=0, b=0, f=.21, s=.24, l=.53, a=1, e=.56, i=.32,
               u=.45, o=.82, r=.48, n=.73, d=.29, j=.36, h=.22)
ORDER = ''.join(OPENING)
VOWELS = 'aeioun'
SMILES = (-.91, -.44, .075, .62, 1.03)


def _atlas():
    """Génère les indices sans lire ni redistribuer les images du projet."""
    keys = []
    for smile in SMILES:
        for pose, nominal in OPENING.items():
            levels = ((1.,) if not nominal else (.52, .68, .83, 1.04)
                      if pose in 'laeuon' else (.67, .96, 1.18))
            keys.extend((pose, smile, nominal * level) for level in levels)
    return tuple(keys)


ATLAS = _atlas()
_NEUTRAL = {p: [(ix, h) for ix, (k, sm, h) in enumerate(ATLAS)
                if k == p and sm == .075] for p in ORDER}


def atlas_index(pose, opening, smile=.075):
    """Indice UV, origine 0. L’importateur opte pour le sourire neutre par défaut."""
    if smile == .075:
        return min(_NEUTRAL[pose], key=lambda e: abs(e[1] - opening))[0]
    return min(((sm - smile)**2 + 3 * (amp - opening)**2, ix)
               for ix, (code, sm, amp) in enumerate(ATLAS) if code == pose)[1]


class Anchor(NamedTuple):
    pose: str
    time: float
    word: str
    letter: str


_LIAISON = {
    'd': set("un on en mon son ton bien aucun bon ont est sont quand tout grand petit avait était".split()),
    's': set("mes tes les des ces ses vous nous deux trois chez sans sous dans aux très petits grands "
             "plus moins bons vos nos autres uns".split())
}
_SOUND_FINAL = set("bus sac sportif net but exact test ouest jet sept sud oups stop cap top bip gag "
                   "club chips slip internet chut dix six oust direct impact contact".split())
_ER = set('hiver hier mer premier cher fer super vers fiers amer enfer cuiller'.split())
_PAIRS = {
    'ou': 'u', 'où': 'u', 'au': 'o', 'aù': 'o', 'ôu': 'u', 'eu': 'e', 'œu': 'e',
    'oi': 'ua', 'oy': 'ua', 'ay': 'e', 'ei': 'e', 'ai': 'e', 'ey': 'e',
    'ch': 'j', 'sh': 'j', 'ph': 'f', 'gn': 'd', 'qu': 'd', 'th': 'd', 'rh': 'r', 'ck': 'd',
}
_SINGLE = {ch: code for code, letters in {
    'b': 'bmp', 'd': 'dtkqnñcg', 's': 'sçzx', 'f': 'fv', 'j': 'j',
    'i': 'iyíîï', 'u': 'uwùúûü', 'o': 'oòôóö', 'e': 'eéèêëœ', 'a': 'aàâáä',
    'l': 'l', 'r': 'r',
}.items() for ch in letters}
_VOWELS_WRITTEN = set("aeiouyéèêëœàâîïôüùû")


def _pattern(w, i):
    """Nombre de graphèmes et positions des poses dans le groupe commençant en i."""
    tail = w[i:]
    c = w[i]
    next_ = tail[1:2]
    previous = w[i-1:i] if i else ''
    if i and tail in ('ds', 'ts', 'ps', 'gs') and w not in ('oups', 'chips'):
        return len(tail), ''
    if len(w) > 1:
        if len(tail) == 1:
            if c in 'sxztdgp' and w not in _SOUND_FINAL:
                return 1, ''
            if c == 'e' and i > 1:
                return 1, ''
            if c == 'c' and previous in 'nr' and w not in {'parc', 'truc', 'turc', 'arc'}:
                return 1, ''
        if i >= 2 and tail == 'es':
            return 2, ''
        if i and tail in ('er', 'ez', 'ers') and w not in _ER:
            return len(tail), 'e'
    if tail.startswith('eau'):
        return 3, 'o'
    if tail.startswith(('ain', 'aim', 'ein', 'oin')) and (
        len(tail) == 3 or tail[3] not in _VOWELS_WRITTEN | {'m', 'n'}
    ):
        return 3, 'un' if c == 'o' else 'n'
    for group, code in (('eill', 'ei'), ('aill', 'ai'), ('ouill', 'ui'), ('euil', 'ei'), ('ueil', 'ei')):
        if tail.startswith(group):
            return len(group), code
    if tail[:2] in _PAIRS:
        return 2, _PAIRS[tail[:2]]
    if (tail.startswith(('am', 'em', 'om', 'im', 'um', 'an', 'en', 'on', 'in', 'un', 'yn', 'ym'))
            and (len(tail) == 2 or tail[2] not in _VOWELS_WRITTEN | {'m', 'n'})
            and (tail[1] == 'n' or len(tail) == 2 or tail[2] in 'pb')
            and not (tail in ('um', 'om') and w not in {'nom', 'prénom', 'surnom'})):
        if tail == 'ent' and w.endswith(('aient', 'ient')) and w not in {
            'rient', 'client', 'patient', 'revient', 'vient', 'tient'
        }:
            return 3, ''
        return 2, 'o' if c == 'o' else 'n'
    if tail.startswith('gu') and len(tail) > 2 and tail[2] in 'eiyéèê':
        return 2, 'd'
    if tail.startswith(('tio', 'tia')) and previous != 's':
        return 1, 's'
    if tail.startswith('ill') and w not in {'ville', 'villes', 'mille', 'village', 'tranquille'}:
        return 3, 'i'
    pose = _SINGLE.get(c, '')
    if c in 'cg' and next_ and next_ in 'eiyèêéëïî':
        pose = 's' if c == 'c' else 'j'
    return (2 if next_ == c and c not in 'aeiou' else 1), pose


def transcribe(word, following=''):
    """Une pose ou un « . » muet par graphème. Les liaisons restent approximatives."""
    result = LEXICON.get(word)
    if result is None:
        seq = []
        i = 0
        while i < len(word):
            n, codes = _pattern(word, i)
            seq.append(codes.ljust(n, '.'))
            i += n
        result = ''.join(seq)
    if following and following[0] in _VOWELS_WRITTEN | {'h'}:
        for final, candidates in _LIAISON.items():
            if word in candidates:
                return result[:-1] + final
    return result


def anchors(marks, pauses=()):
    """Repères en **secondes globales**. Les temps CTC restent en virgule flottante.

    Une voyelle écrite sur plusieurs lettres est avancée dans son groupe pour viser
    son noyau. Sur « p », « b » et « m », on conserve la première lettre.
    """
    groups = []
    run = []
    for ch, t in marks:
        if ch.isalpha():
            run.append((ch, t))
        elif run:
            groups.append(run)
            run = []
    if run:
        groups.append(run)
    words = [''.join(c for c, _ in g) for g in groups]
    result = []
    for i, current in enumerate(groups):
        following = ''
        if i + 1 < len(groups):
            l, r = current[-1][1], groups[i+1][0][1]
            if r-l < .190 and not any(lo < r and hi > l for lo, hi in pauses):
                following = words[i+1]
        codes = transcribe(words[i], following)
        hits = [j for j, code in enumerate(codes) if code != '.']
        for q, j in enumerate(hits):
            pose = codes[j]
            letter, t = current[j]
            end = (hits[q+1] if q+1 < len(hits) else len(current))-1
            while end > j and current[end][1]-t > .11333:
                end -= 1
            if pose != 'b':
                t += (.42 if pose in VOWELS else .25) * (current[end][1]-t)
            result.append(Anchor(pose, t, words[i], letter))
    return result
