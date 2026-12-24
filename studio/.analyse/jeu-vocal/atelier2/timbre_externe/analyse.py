"""Analyse locale de prises de synthèse du studio.

Aucun microphone, profil nominatif, fichier arbitraire ni persistance de vecteur.
La durée d'activité est une estimation par l'énergie, pas une segmentation phonétique.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
import math
from pathlib import Path

import numpy as np
from scipy.fft import rfft, irfft
from scipy.signal import resample_poly
import soundfile as sf

from .ressources import X


SR = 16000
RACINE = (X/'takes').resolve()


def _piste(prise):
    """Les analyses restent dans le stock de prises synthétiques du studio."""
    p = Path(prise)
    if not p.is_absolute():
        p = RACINE / p
    if p.suffix == "":
        p = p.with_suffix(".wav")
    p = p.resolve(strict=True)
    if p.parent.parent != RACINE or p.suffix.lower() != '.wav':
        raise ValueError("Prise attendue dans un lot du studio.")
    fiche = p.with_suffix('.json')
    if fiche.is_symlink() or fiche.stat().st_size > 1024*1024:
        raise ValueError("Fiche de prise inattendue.")
    doc = json.loads(fiche.read_text(encoding="utf-8-sig"))
    if doc.get("model") not in ("design", "vox", "qwen") or doc.get('id') != p.stem:
        raise ValueError("Ce contrôle est réservé aux prises des personnages de synthèse.")
    return p


def _lire(prise):
    p = _piste(prise)
    with sf.SoundFile(p) as f:
        if f.channels != 1 or f.format not in ('WAV', 'WAVEX'):
            raise ValueError("Une prise WAV mono, avant mixage, est nécessaire.")
        sr = f.samplerate
        if sr not in (16000, 22050, 24000, 32000, 44100, 48000) or not 0 < len(f) <= 30 * sr:
            raise ValueError("Fréquence ou durée hors des limites du studio.")
        a = f.read(dtype='float32')
    if not np.isfinite(a).all() or abs(a).max() > 16:
        raise ValueError("Signal audio non valide.")
    if sr != SR:
        pas = math.gcd(sr, SR)
        a = resample_poly(a, SR//pas, sr//pas)
    return a


@lru_cache(maxsize=1)
def _tables():
    # Fenêtre de Povey et 80 triangles sur l'échelle mel de Kaldi. Les bandes
    # ont des sommets régulièrement espacés de 20 Hz à la limite de Nyquist.
    h = np.hanning(400) ** .85
    mel = lambda f: 1127 * np.log1p(f/700)
    k = mel(np.arange(257) * SR / 512)
    b = np.linspace(mel(20.), mel(SR/2), 82)
    d = (k[:, None]-b[1:-1][None, :])/(b[1]-b[0])
    filtres = np.maximum(0, 1 - np.abs(d))
    filtres[-1] = 0
    return h.astype('f'), filtres.astype('f')


def _fbank(a):
    # Filtres log-mel à 16 kHz, 25 ms, pas 10 ms, sans dither. Les niveaux
    # suivent l'échelle PCM16 attendue par le modèle pré-entraîné.
    fen, filtres = _tables()
    trames = np.lib.stride_tricks.sliding_window_view(a, 400)[::160] * np.float32(32768)
    trames -= trames.mean(axis=1, keepdims=True)
    trames[:, 1:] -= np.float32(.97) * trames[:, :-1]
    trames[:, 0] *= np.float32(.03)
    trames *= fen
    puissance = np.square(np.abs(rfft(trames, n=512, axis=-1, workers=1)))
    # Éviter l'initialisation d'un pool de calcul BLAS à l'intérieur du serveur.
    bandes = np.einsum('tw,wm->tm', puissance, filtres, optimize=False)
    np.maximum(bandes, np.finfo('f').eps, out=bandes)
    np.log(bandes, out=bandes)
    bandes -= bandes.mean(axis=0, keepdims=True)
    return np.ascontiguousarray(bandes[None], dtype='f')


def _activite(a):
    n = len(a)//160
    if n < 1:
        return a[:0], 0., 0.
    b = a[:n*160].reshape(n, 160)
    rms = np.sqrt(np.mean(b*b, axis=1))
    sommet = np.percentile(rms, 95)
    actif = np.flatnonzero(rms > max(1.e-5, sommet*.024))
    if len(actif) == 0 or sommet < 1.e-4:
        return a[:0], 0., 0.
    debut, fin = max(0, (actif[0]-6)*160), min(len(a), (actif[-1]+10)*160)
    parole = a[debut:fin]
    # La présence d'une périodicité limite les faux positifs sur les
    # chuchotements. Ce n'est ni une estimation du ton ni un test de locuteur.
    ratio = 0.
    if len(parole) >= 640:
        trames = np.lib.stride_tricks.sliding_window_view(parole, 640)[::320].copy()
        trames -= trames.mean(axis=1, keepdims=True)
        ac = irfft(np.abs(rfft(trames, n=1024, workers=1))**2, n=1024, workers=1)
        signal = ac[:, 0] > 640*(sommet*.07)**2
        if signal.any():
            peak = ac[signal, 32:245].max(axis=1)/ac[signal, 0]
            ratio = float(np.mean(peak>.39))
    return parole, len(actif)*.01, ratio


def _unite(x):
    n = np.sqrt(np.sum(x*x))
    if not np.isfinite(n) or n < 1.e-8:
        raise ValueError("Résultat de l'analyse hors limites.")
    return x/n


@dataclass(frozen=True, eq=False)
class _Mesure:
    vecteur: np.ndarray | None
    secondes: float
    voix_s: float
    periodique: float


def _mesure(session, a):
    if not 0 < len(a) <= SR*30 or a.ndim != 1 or not np.all(np.isfinite(a)):
        raise ValueError("Signal audio hors des limites du studio.")
    a = np.array(a, dtype='f', copy=True)
    a -= np.median(a)
    b, duree, periodique = _activite(a)
    v = None
    if duree >= .30:
        # Noms et dimensions du graphe officiel vérifié.
        embs = session.run(["embs"], {"feats": _fbank(b)})[0]
        if embs.shape != (1, 256):
            raise ValueError("Sortie inattendue du modèle de timbre.")
        v = _unite(embs[0])
    return _Mesure(v, len(a)/SR, duree, periodique)
