"""Traitement de la prise mono. Les repères sont mesurés sur le son effectivement livré."""
from __future__ import annotations

import io
import math
import wave

import numpy as np
from scipy import signal

from .catalogue import SR

PAS = SR // 200  # 5 ms
AVANT = round(SR * .032)
APRES = round(SR * .052)
# La couleur infléchit légèrement la hauteur. La cadence modifie la durée sans
# cumuler un second changement de hauteur. Pas de consigne écrite dans le son.
HAUTEUR = {"conversation": 1., "sourire": 1.028, "appel": 1.024, "surprise": 1.036,
           "agacement": 1.014, "ironique": .992, "tendre": .988, "retenue": .984,
           "confidence": .976, "doute": 1.012, "fragile": .988, "professionnel": 1.}
VITESSE = {"coulé": 1., "vif": 1.078, "posé": .935, "hésitant": .965}
COUPE = {"coulé": .365, "vif": .235, "posé": .445, "hésitant": .550}
SUSPENSION = {"coulé": .230, "vif": .155, "posé": .305, "hésitant": .340}


def _plages(masque):
    bords = np.flatnonzero(np.diff(np.r_[False, masque, False]))
    return [(int(a), int(b)) for a, b in bords.reshape(-1, 2)]


def niveaux(y):
    z = np.pad(y, (0, (-len(y)) % PAS))
    return np.sqrt(np.mean(z.reshape(-1, PAS)**2, axis=1))


def bornes(y):
    """Énergie à deux seuils. Conserver aussi les consonnes moins sonores."""
    if len(y) < 12 * PAS or not np.isfinite(y).all():
        raise ValueError("Son incomplet.")
    rms = niveaux(y)
    pic = float(np.quantile(rms, .96))
    if pic < .002:
        raise ValueError("Prise presque muette.")
    seuil = max(.00018, .010 * pic, min(float(np.quantile(rms, .075)) * 3, .035 * pic))
    ilots = [(a, b) for a, b in _plages(rms >= seuil) if b-a >= 2]
    forts = [(a, b) for a, b in ilots if b-a >= 5 and max(rms[a:b]) >= pic * .12]
    if not forts:
        raise ValueError("La réplique est trop faible pour être découpée.")
    a, b = forts[0][0], forts[-1][1]
    for g, d in reversed(ilots):
        if d <= a and a - d <= 32:
            a = g
    for g, d in ilots:
        if g >= b and g - b <= 32:
            b = d
    vides = [(int(i * PAS), int(j * PAS)) for i, j in _plages(rms < seuil)
             if i > a and j < b and j - i >= 23]
    return a * PAS, min(len(y), b * PAS), vides


def _bords(y, ms=6):
    n = min(len(y) // 2, round(SR * ms / 1000))
    if n:
        pente = np.sin(np.linspace(0, np.pi / 2, n, dtype="float32"))**2
        y[:n] *= pente
        y[-n:] *= pente[::-1]
    return y


def _acquiescement(y):
    """Rendre la bouche fermée à un Hum isolé, sans conserver sa voyelle ouverte."""
    a, b, _ = bornes(y)
    y = y[max(0, a - 240):b + 240].astype("float64")
    y = signal.sosfilt(signal.butter(2, 72, fs=SR, btype="highpass", output="sos"), y)
    # Conserver les harmoniques nasales et atténuer les résonances orales.
    f = np.fft.rfftfreq(len(y), 1 / SR)
    filtre = .014 + np.exp(-.5*((f-230)/100)**2)
    filtre += .055*np.exp(-.5*((f-1170)/117)**2) + .03*np.exp(-.5*((f-2325)/315)**2)
    z = np.fft.irfft(np.fft.rfft(y) * filtre, n=len(y))
    t = np.arange(len(y)) / len(y)
    z *= np.sin(np.pi/2*np.minimum(1, t/.39))**2
    z *= np.sin(np.pi/2*np.minimum(1, t[::-1]/.26))**2
    return (z * (.33 / max(.00005, float(np.abs(z).max())))).astype("float32")


def _cadence(y, vitesse):
    """Chevauchements synchronisés sur la forme d’onde, sans doubler les attaques."""
    if vitesse == 1. or len(y) < SR * .32:
        return y
    pas = round(.022 * SR)
    rayon = round(.011 * SR)
    taille = round(len(y) / vitesse)
    # La marge additionnelle évite de perdre la dernière consonne lorsque
    # l’ultime fenêtre sort de la prise d'origine.
    y = np.pad(y, (0, 3 * pas))
    z = np.zeros(taille + 2 * pas, dtype="float32")
    z[:2*pas] = y[:2*pas]
    pente = np.sin(np.linspace(0, np.pi/2, pas, dtype="float32"))**2
    dernier = 0
    for pos in range(pas, taille, pas):
        cible = round(pos * vitesse)
        lo = max(dernier + pas // 3, cible - rayon)
        hi = min(len(y) - 2 * pas, cible + rayon)
        if hi <= lo:
            break
        morceau = y[lo:hi + pas]
        ref = z[pos:pos+pas]
        energie = float(ref @ ref)
        if energie > 1e-5:
            cumul = np.r_[0., np.cumsum(morceau**2, dtype="float64")]
            denom = np.sqrt(np.maximum(cumul[pas:] - cumul[:-pas], 1e-10) * energie)
            ressemblance = np.correlate(morceau, ref, "valid") / denom
            distance = (np.arange(len(denom)) + lo - cible) / rayon
            depart = lo + int(np.argmax(ressemblance - .14 * distance**2))
        else:
            depart = max(lo, min(hi, cible))
        ref *= 1 - pente
        ref += pente * y[depart:depart + pas]
        z[pos+pas:pos+2*pas] = y[depart+pas:depart+2*pas]
        dernier = depart
    return z[:taille]


def nettoyer(y, replique):
    y = np.asarray(y, dtype="float32").reshape(-1)
    if replique.hum:
        y = _acquiescement(y)
    a, b, pauses = bornes(y)
    # Enlever seulement le milieu des longs creux internes. Une marge de chaque
    # côté évite de toucher aux consonnes et aux souffles.
    if not replique.garder_pauses:
        cible = round(COUPE[replique.rythme] * SR)
        for g, d in reversed(pauses):
            if d - g > cible + .06 * SR:
                i, j = g + cible // 2, d - cible // 2
                n = SR // 200
                pente = np.linspace(0., 1., n, dtype="float32")
                y[i-n:i] *= 1 - pente
                y[j:j+n] *= pente
                y = np.concatenate((y[:i], y[j:]))
                b -= j - i
    # Toujours laisser une marge, y compris après la fermeture d’un m ou d’un p.
    debut, fin = max(0, a - AVANT), min(len(y), b + APRES)
    x = y[debut:fin].copy()
    _bords(x)
    x = np.pad(x, (AVANT - (a-debut), APRES - (fin-b)))
    if not replique.hum:
        hauteur = HAUTEUR[replique.ton]
        if hauteur != 1:
            x = signal.resample_poly(x, 500, round(500 * hauteur)).astype("float32")
        x = _cadence(x, VITESSE[replique.rythme])
    return _bords(x)


def assembler(parties, replique):
    morceaux = []
    blanc = round(SUSPENSION[replique.rythme] * SR)
    for y in parties:
        if morceaux:
            morceaux.append(np.zeros(max(0, blanc - AVANT - APRES), dtype="float32"))
        morceaux.append(y)
    y = np.concatenate(morceaux)
    rms = niveaux(y)
    utile = rms[rms > max(.001, float(rms.max()) * .09)]
    if not len(utile):
        raise ValueError("Prise presque muette.")
    # Un gain constant par prise, sans compresseur. Le mix conserve son propre réglage.
    niveau = math.sqrt(float((utile**2).mean()))
    cible = .063 if replique.hum else .082
    y *= min(cible / niveau, .84 / max(float(np.max(np.abs(y))), 1e-6))
    pcm = np.rint(y * 32767).astype("<i2")
    z = pcm.astype("float32") / 32768
    a, b, pauses = bornes(z)
    duree = (b-a) / SR
    meta = dict(sr=SR, duration=round(len(z)/SR, 6), debut=round(a/SR, 6), fin=round(b/SR, 6),
                pauses=[[round(i/SR, 6), round(j/SR, 6)] for i, j in pauses],
                mots=replique.mots, debit=round(replique.mots / duree, 3),
                pic_db=round(20*math.log10(float(np.max(np.abs(z)))), 2))
    wav = io.BytesIO()
    with wave.open(wav, "wb") as f:
        f.setparams((1, 2, SR, len(pcm), "NONE", "not compressed"))
        f.writeframes(pcm.tobytes())
    return wav.getvalue(), meta
