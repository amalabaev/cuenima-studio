"""Réécoute de deux bruits aux bords d'une prise mono brute du studio.

Utiliser le signal à 24 kHz et son calage CTC d'origine, avant cadrage.
Un résultat vide signifie une abstention. Aucun son ni repère n'est modifié.
"""
from __future__ import annotations

import hashlib
import io
import math
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

__all__ = ("examiner", "fichier")

_SR = 24000
_N, _PAS = 480, 120  # Hann de 20 ms, centres espacés de 5 ms
_HANN = np.hanning(_N)
_HZ = np.fft.rfftfreq(_N, 1 / _SR)


def _db(p):
    return 10 * np.log10(np.maximum(p, 1e-16))


class _Trames:
    def __init__(self, y, debut, fin):
        i, j = max(0, round(debut * _SR)), round(fin * _SR)
        trames = sliding_window_view(y[i:j], _N)[::_PAS]
        self.t = (i + _N // 2 + _PAS * np.arange(len(trames))) / _SR
        p = np.abs(np.fft.rfft(trames * _HANN, axis=1)) ** 2
        p *= 2 / (_N * (_HANN @ _HANN))
        p[:, [0, -1]] *= .5
        self.p = p
        self.total = p.sum(axis=1) + 1e-16
        self.db = _db(self.total)

    def part(self, bas, haut):
        return self.p[:, (bas <= _HZ) & (_HZ < haut)].sum(axis=1) / self.total

    def platitude(self, bas, haut):
        p = self.p[:, (bas <= _HZ) & (_HZ < haut)]
        return np.exp(np.log(p + 1e-18).mean(axis=1)) / (p.mean(axis=1) + 1e-16)


def _plages(masque):
    # Six centres consécutifs pour exclure les clics isolés.
    d = np.diff(np.pad(masque.astype(np.int8), 1))
    return [(i, j) for i, j in zip(np.flatnonzero(d > 0), np.flatnonzero(d < 0))
            if j - i >= 6]


def _entree(y, debut, lettre):
    f = _Trames(y, debut - .025, lettre + .31)
    t, db = f.t, f.db
    parole = (t >= lettre - .04) & (t <= lettre + .30)
    ref = np.quantile(db[parole], .90)
    grave = f.part(0, 900)
    if not _plages(parole & (grave > .18) & (db >= ref - 18)):
        return  # aucune assise vocale établie
    # Même la dernière fenêtre doit laisser 150 ms à la consonne initiale.
    avant = t + .010 <= lettre - .150
    if _plages(avant & (grave > .18) & (db >= ref - 25)):
        return  # événement voisé, par exemple un rire
    bruit = avant & (db >= ref - 31) & (grave < .08) & (f.platitude(100, 10000) > .15)
    aigu = f.part(5000, 12001)
    centre = f.p @ _HZ / f.total
    sifflements = _plages(bruit & (aigu > .55) & (grave < .016) & (centre > 5600))
    frottements = _plages(bruit & (aigu > .06) & (centre > 2300) & (centre < 5000))
    for i, j in sifflements:
        if t[i] > debut + .055:
            continue
        for k, m in frottements:
            if k - j < 3 or t[k] - t[j - 1] > .16:
                continue
            # Un glissement continu de l'aigu au médium est fréquent à l'inspiration.
            a, b = np.median(db[i:j]), np.median(db[k:m])
            creux = min(a, b) - sliding_window_view(db[j:k], 3).max(axis=1).min()
            if abs(a - b) <= 8 and creux >= 15:
                return dict(niveau=1, position="début", type="double_frottement",
                            raison="Vérifier le double grésillement avant la réplique",
                            zone_s=[round(float(t[i] - .01), 4), round(float(t[m - 1] + .01), 4)],
                            creux_db=round(float(creux), 1))


def _sortie(y, lettre, reprise, fin):
    f = _Trames(y, lettre - .35, fin)
    t, db = f.t, f.db
    parole = (t >= lettre - .32) & (t <= lettre + .06)
    ref = np.quantile(db[parole], .90)
    if not _plages(parole & (f.part(0, 900) > .18) & (db >= ref - 18)):
        return
    pause = (t >= reprise - .135) & (t <= reprise - .035)
    choc = (t >= reprise - .020) & (t <= reprise + .095)
    pic = np.argmax(np.where(choc, db, -np.inf))
    suite = (t >= reprise + .16) & (t <= fin - .025)
    # Une attaque grave isolée doit sortir nettement du silence et de sa traîne.
    if (f.part(0, 500)[pic] < .5 or db[pic] < ref - 15
            or db[pic] < np.quantile(db[pause], .90) + 24
            or db[pic] < np.median(db[suite]) + 8):
        return
    bande = _db(f.total * f.part(1000, 8000))[suite]
    bas, haut = np.quantile(bande, [.1, .9])
    plates = np.mean(f.platitude(1000, 8000)[suite] >= .30)
    if bas >= ref - 34 and haut - bas <= 8 and plates >= .85:
        return dict(niveau=1, position="fin", type="choc_et_souffle",
                    raison="Vérifier le choc suivi d’un souffle continu après la réplique",
                    zone_s=[reprise, fin], variation_db=round(float(haut - bas), 1))


def _candidats(q):
    debut, fin, duree = map(float, (q["start"], q["end"], q["d"]))
    lettres = [float(t) for _, t in q["marks"]]
    if (not .5 <= duree <= 30 or not 0 <= debut < fin <= duree + .001
            or not 0 <= float(q["cer"]) <= .20 or not -2.9 <= float(q["logp"]) <= 0
            or len(q["words"]) < 2 or len(lettres) < 3
            or not all(0 <= a <= b <= duree for a, b in zip(lettres, lettres[1:]))):
        return
    premier, dernier = lettres[0], lettres[-1]
    if premier >= fin or dernier <= debut:
        return
    if .28 <= premier - debut <= .80 and premier + .12 <= fin:
        yield _entree, (debut, premier)
    if .72 <= fin - dernier <= 2.5 and q.get("pauses"):
        a, b = map(float, q["pauses"][-1])
        if dernier + .03 <= a and b - a >= .18 and fin - b >= .55:
            yield _sortie, (dernier, b, fin)


def examiner(onde, sr, q, *, proteges=()):
    """Retourne une liste de points à écouter, chacun de niveau 1.

    Passer le tableau mono flottant normalisé dans onde et le JSON brut dans q.
    Le paramètre proteges reçoit les plages (début, fin) à préserver en secondes.
    Un rire à la fin ne neutralise pas l'examen du début de la même prise.
    """
    try:
        candidats = list(_candidats(q))
        if sr != _SR or not candidats:
            return []
        y = np.asarray(onde)
        if (y.ndim != 1 or y.dtype.kind != "f" or abs(len(y) / _SR - float(q["d"])) > .001
                or not np.isfinite(y).all() or np.max(np.abs(y)) > 1.):
            return []
        plages = [(float(a), float(b)) for a, b in proteges]
        if not all(math.isfinite(a) and math.isfinite(b) and 0 <= a < b for a, b in plages):
            return []
        alertes = []
        for mesure, args in candidats:
            avis = mesure(y, *args)
            if avis:
                i, j = avis["zone_s"]
                if not any(a < j and b > i for a, b in plages):
                    alertes.append(avis)
        return alertes
    except (AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError):
        return []


def fichier(wav, q, *, proteges=()):
    """Vérifie le lien WAV/texte selon aligner.signature avant toute analyse."""
    try:
        if not list(_candidats(q)):
            return []
        import soundfile as sf
        with Path(wav).open("rb") as source:
            bloc = source.read(4 * 1024 * 1024 + 1)
        if len(bloc) > 4 * 1024 * 1024:
            return []
        h = hashlib.sha256(bloc)
        h.update(q["text"].encode("utf8"))
        if h.hexdigest() != q["sig"]:
            return []
        with sf.SoundFile(io.BytesIO(bloc)) as son:
            if son.channels != 1 or son.samplerate != _SR or son.frames > 30 * _SR:
                return []
            return examiner(son.read(dtype="float32"), _SR, q, proteges=proteges)
    except (OSError, RuntimeError, ImportError, AttributeError, IndexError, KeyError,
            TypeError, ValueError, OverflowError):
        return []

def _attaque(wav, replique, ligne, r):
    from .reprises import signal
    def lire(a, duree):
        import soundfile as sf
        with sf.SoundFile(wav, "r") as son:
            if son.samplerate != 24000 or son.channels != 1 or son.frames > 30*24000:
                return [], 0
            son.seek(min(son.frames, max(0, round(a*24000))))
            return son.read(min(21600, round(duree*24000)), dtype="float32"), 24000
    return signal(replique, ligne, prise=r["take"], q=r["q"], lire=lire)


def signaler(pool, classement, replique=None):
    """Inscrire un point d'écoute après le classement, sans toucher aux scores."""
    from garde import ROOT as X
    import re
    source = {r["name"]: r for r in pool}
    for ligne in classement:
        nom = ligne["name"]
        if ligne.get("modele") != "qwen" or nom not in source:
            continue
        if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-]+", nom):
            continue
        r = source[nom]
        if r["take"].get("model") != "qwen":
            continue
        lot, fichier_prise = nom.split("/")
        wav = X / "takes" / lot / (fichier_prise + ".wav")
        geste = ligne.get("geste") or {}
        proteger = [geste["zone"]] if geste.get("nature") == "rire" and geste.get("zone") else []
        alertes = fichier(wav, r["q"], proteges=proteger)
        if (replique and not (ligne.get("parasite") or {}).get("niveau")
                and not proteger and not any(a["position"]=="début" for a in alertes)):
            # Le chargeur de la sélection a déjà vérifié les signatures. La sonde
            # ne lit au plus que 880 ms et seulement sur les débuts ambigus.
            attaque = _attaque(wav, replique, ligne, r)
            if attaque.get("niveau") == 1:
                alertes.append(attaque)
        if not alertes:
            continue
        ligne["bruits"] = alertes
        for bruit in alertes:
            if bruit["raison"] not in ligne["revoir"]:
                ligne["revoir"].append(bruit["raison"])
