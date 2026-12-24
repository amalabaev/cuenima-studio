"""Descripteurs courts de voix. Aucun accès disque ni apprentissage ici."""
from __future__ import annotations

from functools import lru_cache
import math
import numpy as np

TAUX = 24000
PAS = 240
NFFT = 1024
TAILLE = 600
NB = 40


@lru_cache(maxsize=1)
def _filtres():
    def mel(f):
        return 1127*np.log1p(f/700)
    f = mel(np.arange(NFFT//2+1)*TAUX/NFFT)
    points = np.linspace(mel(45),mel(7400),NB+2)
    rampe = (f[:,None]-points[1:-1])/(points[1]-points[0])
    filtres = np.maximum(1.-np.abs(rampe),0.)
    filtres /= filtres.sum(axis=0)
    return np.hanning(TAILLE).astype("f"), filtres.astype("f")


def mesurer(y, sr):
    """Une trame centrée tous les 10 ms. Échelle et pente partiellement normalisées."""
    x = np.asarray(y, dtype="f")
    if (x.ndim!=1 or not isinstance(sr, (float, int, np.integer)) or int(sr)!=sr
        or not 8000<=sr<=96000 or not .075<=len(x)/sr<=26 or not np.isfinite(x).all()):
        raise ValueError("Prise mono attendue entre 75 ms et 26 s.")
    if sr!=TAUX:
        from scipy.signal import resample_poly
        g=math.gcd(TAUX,int(sr))
        x = resample_poly(x,TAUX//g,int(sr)//g).astype("f", copy=False)
    maxi = float(np.max(np.abs(x)))
    if not (1.e-6 < maxi < 1.e4):
        raise ValueError("Prise silencieuse ou saturée.")
    x = x / maxi
    # Mettre en avant les consonnes sans toucher au signal de montage.
    x = x - np.float32(.9375)*np.r_[x[0],x[:-1]]
    win, filtres = _filtres()
    debut = TAILLE//2
    padded = np.pad(x,(debut,debut))
    trames = np.lib.stride_tricks.sliding_window_view(padded,TAILLE)[::PAS]
    signal = np.empty((trames.shape[0],NB),dtype="f")
    # Rester léger pour les répliques longues, même avec les anciennes FFT.
    for j in range(0,len(trames),192):
        spectre = np.fft.rfft(trames[j:j+192]*win,n=NFFT)
        puissance = (spectre.real**2+spectre.imag**2).astype("f")
        signal[j:j+192] = puissance@filtres
    niveau = signal.mean(axis=1)
    ref = float(np.percentile(niveau,84))
    ref = max(ref, float(np.max(niveau))*.001, 1.e-10)
    forts = niveau > ref*.012
    # Un plancher de bruit doux régularise les fins de mots.
    spectre = np.log(np.maximum(signal/ref, np.float32(2.e-6)))
    spectre -= .62*spectre[forts].mean(axis=0,keepdims=True)
    intensite = np.log(np.maximum(niveau/ref, np.float32(2.e-6)))
    modele = np.column_stack([(spectre+1.4)/3.6, (intensite+3.)/4.])
    return modele.astype("f",copy=False)

