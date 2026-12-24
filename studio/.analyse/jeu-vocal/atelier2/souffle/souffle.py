"""Souffle pour une réplique mono. Dépendances NumPy et SciPy uniquement."""
from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.fft import irfft, next_fast_len, rfft
from scipy.ndimage import gaussian_filter1d, maximum_filter1d, minimum_filter1d, uniform_filter1d


def _courbe(x, a, b):
    t = np.clip((x - a) * (1.0 / (b - a)), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _lisse(x, sigma):
    return gaussian_filter1d(x, sigma, axis=0, mode="nearest", truncate=3.0)


def _somme(x):
    return np.sum(x, axis=1, keepdims=True)


def _ajouter(destination, spectre, fenetre, pas, debut):
    """Synthèse par recouvrement. Huit décalages de Hann² totalisent 3."""
    longueur = len(fenetre)
    trames = irfft(spectre, workers=1)[:, :longueur]
    trames *= fenetre * (1.0 / 3.0)
    for decalage in range(8):
        bloc = trames[decalage::8].reshape(-1)
        i = (debut + decalage) * pas
        destination[i:i + len(bloc)] += bloc


def mono(s, sr, intensite=0.65, seed=110):
    """Ajoute du souffle à une parole calme, hors ligne, sans modifier sa durée.

    s : tableau mono (N,), échantillons flottants de niveau audio usuel.
    sr : fréquence entière en Hz, 16 000 à 48 000. Optimisé à 24 000.
    intensite : scalaire ou tableau (N,) de 0 à 1. Une enveloppe est appliquée
        à l'échantillon près. Lisser les transitions sur 60 à 120 ms en amont.
        0 conserve l'entrée, 0.65 donne une confidence encore mélodique,
        0.84 est un murmure et 1 vise un chuchotement sans ton.
    seed : entier non négatif, pour reproduire la même turbulence.
    Retourne un tableau mono (N,) float32, sans normalisation ni limiteur.
    Un niveau d'entrée avec une petite marge sous le plein niveau est conseillé.
    """
    x = np.asarray(s, dtype=np.float32)
    if x.ndim != 1 or not np.isfinite(x).all():
        raise ValueError("s doit être un signal mono (N,) de valeurs finies")
    if not np.isscalar(sr) or int(sr) != sr or not 16000 <= sr <= 48000:
        raise ValueError("sr doit être une fréquence entière de 16000 à 48000 Hz")
    sr = int(sr)
    a = np.asarray(intensite, dtype=np.float32)
    if a.ndim != 0 and a.shape != x.shape:
        raise ValueError("intensite doit être un scalaire ou avoir la forme (N,)")
    if not np.isfinite(a).all() or np.any(a < 0.0) or np.any(a > 1.0):
        raise ValueError("intensite doit être comprise entre 0 et 1")
    n = len(x)
    if n == 0 or not np.any(a) or not np.any(x):
        return x.copy()

    # Le pas est voisin de 5 ms. L'analyse conserve une fenêtre d'environ
    # 40 ms même sur voix grave. Le contexte de chaque bloc couvre 120 ms.
    pas = round(0.005 * sr)
    taille = 8 * pas
    centre = taille // 2
    nf = 2 * next_fast_len(round(taille * 8 / 15), real=True)
    h = np.hanning(taille + 1)[:-1].astype(np.float32)
    f = np.fft.rfftfreq(nf, 1.0 / sr).astype(np.float32)
    hz = sr / nf
    i160, i390, i1800, i2350 = np.searchsorted(f, [160, 390, 1800, 2350])
    retards = np.arange(round(sr / 420), round(sr / 74))
    fen_corr = irfft(np.abs(rfft(h, n=nf, workers=1)) ** 2, workers=1)
    correction = fen_corr[0] / fen_corr[retards]

    # Préaccentuation avant lissage. Le léger décalage des résonances vers
    # le haut évite d'entendre une simple copie soufflée de la fondamentale.
    pre = (1.0 - 0.978) ** 2 + 4 * 0.978 * np.sin(np.pi * f / sr) ** 2
    src = f - 0.85 * np.interp(
        f, [0, 300, 650, 1300, 2500, 4500, 12000], [0, 65, 105, 92, 80, 65, 0]
    )
    j = np.clip(np.searchsorted(f, src, side="right"), 1, len(f) - 1)
    frac = ((src - f[j - 1]) / hz).astype(np.float32)
    profil_initial = np.interp(
        f, [0, 150, 250, 380, 550, 900, 1300, 2100, 3000, 4000, 5200, 9000, 12000, 16000],
        [-32, -24, -18, -12, -6, 0, 1, -1, -4, -3, -4, -6, -10, -21],
    ).astype(np.float32)
    inflexion = np.interp(
        f, [0, 500, 1500, 3200, 6400, 12000], [1.1, 1, 1.1, 1, 0.9, 0.9],
    ).astype(np.float32)
    profil = np.interp(
        f,
        [0, 150, 250, 380, 550, 900, 1300, 2100, 3000, 4000, 5200, 9000, 12000, 16000],
        [-32, -24, -18, -12, -5.7, 0.3, 1.2, -0.5, -2.8, -1.5, -2.5, -5.4, -9.8, -21],
    ).astype(np.float32)
    grave = np.interp(
        f, [0, 120, 250, 420, 650, 900, 1300, 2500, 3500, 12000],
        [2, 4, 6, 4.5, 2.2, 0.4, 0, -0.55, -1, -0.5],
    ).astype(np.float32)
    aigu = 0.90 * _courbe(f, 1200, 4800)
    intact = _courbe(f, 580, 2400)
    consonne = _courbe(f, 900, 3200)

    # L'excitation provient d'un seul signal aléatoire continu. Son énergie
    # est pilotée par celle des voyelles et s'annule pendant les silences.
    rng = np.random.default_rng(seed)
    bruit = np.zeros(n + taille, dtype=np.float32)
    for i in range(0, n, 65536):
        k = min(n - i, 65536)
        bruit[centre + i:centre + i + k] = rng.standard_normal(k)
    trames = sliding_window_view(np.pad(x, (centre, centre)), taille)[::pas]
    excitation = sliding_window_view(bruit, taille)[::pas]
    total = len(trames)
    sec = np.zeros((total - 1) * pas + taille, dtype=np.float32)
    air = np.zeros_like(sec)
    # Un repère par réplique, indépendant des limites entre blocs.
    niveaux = np.pad(x, (0, (-n) % pas)).reshape(-1, pas)
    e_pas = np.mean(niveaux * niveaux, axis=1)
    ref = np.max(np.convolve(e_pas, np.ones(4, dtype=np.float32) * 0.25))
    ref = max(float(ref * np.sum(h * h) * nf * 0.5), 1.0e-21)

    # L'enveloppe contrôle aussi la couleur par trame. Jusqu'au murmure,
    # le reste de ton naturel porte déjà une part du grave de la personne.
    if a.ndim == 0:
        courbe_a = np.full((total, 1), a, dtype=np.float32)
    else:
        courbe_a = _lisse(a[np.minimum(np.arange(total) * pas, n - 1), None], 1.0)
    marge = 24
    for debut in range(0, total, 192):
        fin = min(debut + 192, total)
        l, r = max(debut - marge, 0), min(fin + marge, total)
        bloc = slice(l, r)
        zone = slice(debut - l, fin - l)
        X = rfft(trames[bloc] * h, n=nf, workers=1)
        p = np.abs(X) ** 2
        energie = _somme(p) + 1.0e-20
        db = 10.0 * np.log10(energie / ref + 1.0e-25)
        bas = _somme(p[:, :i390]) / energie
        medium = _somme(p[:, :i1800]) / energie
        profond = _lisse(_courbe(_somme(p[:, :i160]) / energie, 0.10, 0.60), 6.0)
        corr = irfft(p, workers=1)
        period = np.max(
            corr[:, retards] * correction / (corr[:, :1] + 1.0e-20),
            axis=1, keepdims=True,
        )
        # La mesure de périodicité guide la quantité transformée. En début
        # de syllabe, conserver les attaques non périodiques dans l'aigu.
        v = np.maximum(
            _courbe(bas, 0.02, 0.20),
            _courbe(period, 0.30, 0.68) * _courbe(medium, 0.07, 0.44),
        )
        v = _lisse(maximum_filter1d(v, 5, axis=0), 1.5) * _courbe(db, -65, -42)
        bas_lisse = _lisse(maximum_filter1d(bas, 5, axis=0), 1.1)
        v = np.maximum(v, _courbe(bas_lisse, 0.003, 0.05) * _courbe(db, -70, -48))
        confiance = _lisse(_courbe(period, 0.48, 0.94), 1.1)
        siffle = _courbe(1.0 - medium, 0.12, 0.78)
        dosage = np.maximum(courbe_a[bloc], 0.001)
        chuchote = _courbe(dosage, 0.62, 0.98)
        original = np.maximum(aigu * (1.0 - (0.08 + 0.47 * chuchote) * confiance),
                              siffle * intact)
        fond = 0.46 + 0.54 * _lisse(_courbe(db, -49, -26), 1.6)
        reduction = (1.0 - (1.0 - dosage) ** inflexion) / dosage
        reste = (1.0 - v * (1.0 - original) * reduction) * fond
        reste *= 1.0 - (0.02 + 0.055 * chuchote) * siffle
        _ajouter(sec, X[zone] * (reste[zone] - 1.0), h, pas, debut)

        env = gaussian_filter1d((p * pre) ** 0.67, 104 / hz, axis=1, mode="nearest")
        env **= 1.0 / 0.67
        courbe = _lisse(env[:, j - 1] * (1.0 - frac) + env[:, j] * frac, 1.15)
        courbe = np.maximum(courbe, 1.0e-25) ** 0.93
        couleur = profil_initial + chuchote * (0.72 * (profil - profil_initial)
                                               + 0.94 * profond * grave)
        courbe *= 10.0 ** (couleur * 0.1)
        S = rfft(excitation[bloc] * h, n=nf, workers=1)
        S *= np.sqrt(courbe)
        cible = _lisse(_somme(p[:, :i2350]), 1.15)
        mesure = _lisse(_somme(np.abs(S) ** 2), 1.15) + 1.0e-24
        S *= np.sqrt(cible / mesure) * (10.0 ** -0.4)
        S *= (1.0 - 0.8 * siffle * consonne) * v * fond ** 0.75
        _ajouter(air, S[zone], h, pas, debut)

    # Les deux dosages se font au dernier moment. Une zone à 0 reste
    # identique à l'entrée, même si le mot voisin est entièrement chuchoté.
    extrait = slice(centre, centre + n)
    delta = sec[extrait] * a + air[extrait] * np.sin(np.float32(np.pi / 2) * a)
    # Protéger les silences numériques, y compris les blancs de montage.
    if np.any(e_pas == 0):
        silence = minimum_filter1d((x == 0.0).astype(np.uint8), 2 * pas + 1)
        bord = round(0.001 * sr)
        blanc = maximum_filter1d(silence, 2 * (pas + bord) + 1)
        delta *= 1.0 - uniform_filter1d(blanc.astype(np.float32), 2 * bord + 1)
    return x + delta
