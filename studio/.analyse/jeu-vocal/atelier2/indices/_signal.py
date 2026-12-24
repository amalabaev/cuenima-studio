"""Mesures sur une prise sèche. Le chemin sert exclusivement à ouvrir le son."""
from __future__ import annotations

from dataclasses import dataclass
import math
from os import PathLike
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.fft import rfft, irfft
from scipy.ndimage import gaussian_filter1d, median_filter
import soundfile as sf

FS = 16000
HOP = 160
MAX_SECONDES = 24
CLEFS = (
    "duree_totale_s", "debut_s", "duree_s", "actif_s", "pauses_s",
    "energie_db", "contraste_db", "variation_energie_db", "dynamique_db",
    "noyaux", "noyaux_s", "noyaux_actifs_s", "variabilite_rythme_pct", "variation_debit_pct",
    "part_voisee", "voise_s", "periodicite", "f0_hz", "f0_q25_hz", "f0_q90_hz",
    "ambitus_dt", "mouvement_dt", "fin_dt", "aigus_graves_db", "projection_db",
    "grave_db", "largeur_spectrale", "saturation",
)
_HP = signal.butter(2, 64, fs=FS, btype="highpass", output="sos")
_VOIX = signal.butter(3, 2000, fs=FS, btype="lowpass", output="sos")
_BANDE = signal.butter(2, (145, 2900), fs=FS, btype="bandpass", output="sos")
_AC_WIN = np.power(np.hanning(400), .55).astype("f4")
_FREQ = np.fft.rfftfreq(512, d=1 / FS)


def _format(n, canaux, sr):
    if not isinstance(sr, (int, np.integer)) or not 8000 <= sr <= 192000:
        raise ValueError("Fréquence entière entre 8 et 192 kHz attendue.")
    if canaux < 1 or canaux > 8:
        raise ValueError("Une à huit voies, en colonnes, attendues.")
    if n > MAX_SECONDES * int(sr) or n * canaux > 12_000_000:
        raise ValueError("Une prise de 24 s et 12 millions de valeurs au plus est attendue.")


def lire(audio):
    """Lire en mono. Aucune normalisation de niveau à ce stade."""
    if isinstance(audio, (str, PathLike)):
        nom = str(audio)
        if nom.replace("\\", "/").startswith("//") or "://" in nom:
            raise ValueError("Un fichier audio local est attendu.")
        with sf.SoundFile(Path(audio)) as f:
            _format(f.frames, f.channels, f.samplerate)
            sr = f.samplerate
            x = f.read(dtype="float32")
    elif isinstance(audio, (tuple, list)) and len(audio) == 2:
        y, sr = audio
        y = np.asarray(y)
        if y.ndim not in (1, 2) or y.dtype.kind not in "iuf":
            raise ValueError("Tableau réel mono ou [échantillons, canaux] attendu.")
        _format(y.shape[0], 1 if y.ndim == 1 else y.shape[1], sr)
        x = np.array(y, dtype="float32", copy=True)
        if y.dtype.kind in "iu":
            x /= 2. ** (8 * y.itemsize - 1)
            if y.dtype.kind == "u":
                x -= 1.
    else:
        raise TypeError("Fournir un fichier local ou une paire (échantillons, fréquence).")
    if not np.isfinite(x).all():
        raise ValueError("Signal non fini.")
    if x.ndim == 2:
        x = x.mean(axis=1)
    if x.size and np.max(np.abs(x)) > 32.:
        raise ValueError("Convertir les nombres flottants à l’échelle usuelle [-1, 1].")
    return x, int(sr)


def _vers_16k(x, sr):
    if sr == FS:
        return x
    g = math.gcd(sr, FS)
    if max(sr, FS) // g > 1024:
        # Empêcher la construction de filtres géants aux fréquences atypiques.
        return signal.resample(x, round(len(x) * FS / sr))
    return signal.resample_poly(x, FS // g, sr // g)


def _zones(masque):
    t = np.flatnonzero(np.diff(np.r_[False, masque, False]))
    return t.reshape(-1, 2)


def _enveloppe(x):
    t = x[:len(x) // HOP * HOP].reshape(-1, HOP)
    p = gaussian_filter1d(np.mean(t * t, axis=1), .8)
    return 10. * np.log10(p + 1.e-15)


def _relatif(db):
    # Un long blanc ne doit pas écraser la référence des sons courts.
    haut = np.max(db)
    seuil = max(haut - 12., float(np.percentile(db[db >= haut - 35.], 90)))
    return db - seuil


def _hauteur(onde, actifs):
    """Autocorrélation normalisée à 8 kHz, suivi de candidats voisins (62–650 Hz)."""
    y = signal.sosfilt(_VOIX, onde)[::2]
    pas = HOP // 2
    cadres = np.lib.stride_tricks.sliding_window_view(
        np.pad(y, (200, 200)), 400)[pas // 2::pas][:len(actifs)]
    f = np.asarray(cadres * _AC_WIN, dtype="float32")
    # 576 ≥ 400 + 132, aucun repliement sur les retards étudiés.
    fft = rfft(f, n=576, axis=1, workers=1)
    ac = irfft(fft.real ** 2 + fft.imag ** 2, n=576, axis=1, workers=1)[:, :133]
    s = np.cumsum(np.pad(f * f, ((0, 0), (1, 0))), axis=1)
    den = .5 * (s[:, 268:401][:, ::-1] + s[:, -1:] - s[:, :133])
    ac /= np.maximum(den, 1.e-8)
    retards = np.arange(12, 132)
    pic = ac[:, 12:132]
    haut = (pic > ac[:, 11:131]) & (pic >= ac[:, 13:133]) & (pic > .38)
    notes = np.where(haut, pic - .036 * np.log2(retards / 45), -8.)
    brut = np.argmax(notes, axis=1) + 12
    voisin = median_filter(brut, size=7, mode="nearest")
    penalite = np.minimum(1., np.abs(np.log2(retards / voisin[:, None])))
    choix = np.argmax(notes - np.where(voisin[:, None] > 12, .13 * penalite, 0.), axis=1) + 12
    i = np.arange(len(choix))
    a, b, c = ac[i, choix - 1], ac[i, choix], ac[i, choix + 1]
    add = .5 * (c - a) / np.maximum(1.e-6, 2 * b - a - c)
    freq = 8000. / (choix + np.clip(add, -.49, .49))
    periode = np.where(haut.any(axis=1), b, 0.)
    eligibles = (periode > .60) & actifs & (freq >= 62.) & (freq <= 650.)
    if eligibles.any():
        # Écarter les sauts d'une octave, y compris un court pic non fiable.
        centre = np.median(np.log2(freq[eligibles]))
        eligibles &= np.abs(np.log2(freq) - centre) < .91
    voix = np.zeros_like(actifs)
    for deb, fin in _zones(eligibles):
        if fin - deb >= 4:
            voix[deb:fin] = True
    return voix, freq, periode


def _spectre(x, actifs, voix):
    t = np.lib.stride_tricks.sliding_window_view(
        np.pad(x, (200, 200)), 400)[HOP // 2::HOP][:len(actifs)]
    fft = rfft((t * np.hanning(400)).astype("f4"), n=512, axis=1, workers=1)
    p = fft.real ** 2 + fft.imag ** 2

    def bande(a, b):
        return p[:, (_FREQ >= a) & (_FREQ < b)].sum(axis=1) + 1.e-8

    inclinaison = 10. * np.log10(bande(2200, 6400) / bande(95, 1100))
    bas = 10. * np.log10(bande(80, 350) / bande(350, 4600))
    # Nombre effectif de bandes de Fourier ramené à [0, 1].
    spec = p[actifs, 3:205]
    prob = spec / np.maximum(spec.sum(axis=1, keepdims=True), 1.e-9)
    largeur = -np.sum(prob * np.log(prob + 1.e-10), axis=1) / np.log(spec.shape[1])
    return dict(aigus_graves_db=np.median(inclinaison[actifs]),
                projection_db=np.median(inclinaison[voix]) if np.sum(voix) >= 14 else None,
                grave_db=np.median(bas[actifs]), largeur_spectrale=np.median(largeur))


def _melodie(voix, hz, periode, actifs):
    nb = int(np.sum(voix))
    fraction = nb / max(1, int(actifs.sum()))
    valeurs = dict(part_voisee=fraction, voise_s=nb * .01, periodicite=np.median(periode[actifs]))
    if nb < 12 or fraction < .22:
        return valeurs
    f = hz[voix]
    valeurs.update(f0_hz=np.median(f), f0_q25_hz=np.percentile(f, 25),
                   f0_q90_hz=np.percentile(f, 90))
    demi = 12. * np.log2(f)
    if nb >= 20:
        valeurs["ambitus_dt"] = np.subtract(*np.percentile(demi, [90, 10]))
    delta = []
    for deb, fin in _zones(voix):
        if fin - deb >= 10:
            l = median_filter(12. * np.log2(hz[deb:fin]), size=3, mode="nearest")
            delta.extend(np.abs(l[7:] - l[:-7]))
    if len(delta) >= 12:
        valeurs["mouvement_dt"] = np.percentile(delta, 85)
    if nb >= 25:
        cut = max(9, min(22, nb // 3))
        # Eviter de décrire la fin si le dernier noyau voisé est trop ancien.
        if np.flatnonzero(actifs)[-1] - np.flatnonzero(voix)[-1] <= 23:
            valeurs["fin_dt"] = np.median(demi[-cut:]) - np.median(demi[:-cut])
    return valeurs


def _rythme(corps, large):
    # Estimation des noyaux sonores, même sans hauteur exploitable.
    env = np.maximum(corps, large - 6.)
    env = gaussian_filter1d(np.clip(env, -29, 8), .9)
    peaks, props = signal.find_peaks(np.r_[-34., env, -34.], distance=7,
                                    prominence=6.5, height=-15.)
    peaks -= 1
    amplitudes = env[peaks]
    ecarts = np.diff(peaks) * .01
    limite = 2.5 * np.median(ecarts) if len(ecarts) else 0.
    locaux = ecarts[ecarts <= limite]
    m = dict(noyaux=len(peaks))
    if len(ecarts) >= 3:
        # Cadence globale, pauses incluses. Le débit local exclut uniquement
        # les intervalles très longs par rapport au rythme de la prise.
        m["noyaux_s"] = len(ecarts) / np.sum(ecarts)
    if len(locaux) >= 3:
        m["noyaux_actifs_s"] = len(locaux) / np.sum(locaux)
    if len(peaks) >= 4:
        m["contraste_db"] = np.subtract(*np.percentile(amplitudes, [85, 15]))
        milieu = len(peaks) // 2
        m["variation_energie_db"] = (np.median(amplitudes[-milieu:])
                                         - np.median(amplitudes[:milieu]))
    if len(locaux) >= 4:
        m["variabilite_rythme_pct"] = 100 * np.std(locaux) / np.mean(locaux)
    if len(locaux) >= 6:
        k = len(locaux) // 2
        m["variation_debit_pct"] = 100. * (np.mean(locaux[:k]) / np.mean(locaux[-k:]) - 1.)
    pauses = sum(b - a for a, b in _zones(np.maximum(corps, large - 2) < -20.)
                 if b - a >= 10 and a > 1 and b < len(corps) - 1)
    m["pauses_s"] = .01 * pauses
    return m, peaks, props["prominences"]


def _arrondi(valeurs):
    res = {}
    for cle in CLEFS:
        nombre = valeurs.get(cle)
        if nombre is None:
            res[cle] = None
        elif cle == "noyaux":
            res[cle] = int(nombre)
        else:
            res[cle] = round(float(nombre), 5)
    return res


@dataclass(slots=True)
class Prise:
    mesures: dict
    alertes: list[str]
    onde: np.ndarray | None = None
    actifs: np.ndarray | None = None
    pics: np.ndarray | None = None
    saillances: np.ndarray | None = None
    sr_origine: int = FS


def extraire(audio):
    x, sr = lire(audio)
    total = len(x) / sr
    m = dict(duree_totale_s=total)
    if total < .12:
        return Prise(_arrondi(m), ["Prise de moins de 120 ms."])
    if np.ptp(x) < .0001:
        return Prise(_arrondi(m), ["Signal silencieux ou constant."])
    ecrete = int(np.count_nonzero(np.abs(x) >= .9999))
    x = _vers_16k(x, sr)
    x = x - np.mean(x)
    f = signal.sosfilt(_HP, x)
    niveau = _enveloppe(f)
    if np.max(niveau) < -72.:
        return Prise(_arrondi(m), ["Niveau insuffisant."])
    large = _relatif(niveau)
    corps = _relatif(_enveloppe(signal.sosfilt(_BANDE, f)))
    # La bande utile ne peut réactiver du silence après un bruit isolé.
    centre = np.maximum(large - 1., np.minimum(corps, large + 5.))
    reperes = [(a, b) for a, b in _zones(centre > -24.) if b - a >= 3]
    if not reperes:
        return Prise(_arrondi(m), ["Aucune plage active assez longue."])
    a, b = reperes[0][0], reperes[-1][1]
    actifs = centre[a:b] > -20.
    nb = int(np.count_nonzero(actifs))
    m.update(debut_s=a * .01, duree_s=(b - a) * .01, actif_s=nb * .01)
    if nb < 10:
        return Prise(_arrondi(m), ["Moins de 100 ms de signal actif."])
    onde = np.asarray(f[a * HOP:b * HOP], dtype="float32")
    onde /= np.max(np.abs(onde))
    db = niveau[a:b][actifs]
    m.update(energie_db=10. * np.log10(np.mean(10. ** (db / 10.))),
             dynamique_db=np.subtract(*np.percentile(db, [90, 10])),
             saturation=min(1., ecrete / (sr * nb * .01)))
    voix, hz, periode = _hauteur(onde, actifs)
    m.update(_melodie(voix, hz, periode, actifs))
    m.update(_spectre(onde, actifs, voix))
    rythme, peaks, saillances = _rythme(corps[a:b], large[a:b])
    m.update(rythme)
    alertes = []
    if m["saturation"] > .005:
        alertes.append("Écrêtage possible.")
    if sr < 14000:
        alertes.append("Bande passante réduite.")
    if nb < 30:
        alertes.append("Signal actif très court.")
    if m["dynamique_db"] < 1.6 or m["largeur_spectrale"] < .19:
        alertes.append("Son quasi stationnaire ou tonal.")
    return Prise(_arrondi(m), alertes, onde, actifs, peaks, saillances, sr)
