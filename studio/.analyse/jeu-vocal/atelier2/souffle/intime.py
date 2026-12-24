"""Chuchotement pour la parole mono, hors ligne. NumPy et SciPy uniquement."""
from __future__ import annotations

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.fft import irfft, next_fast_len, rfft
from scipy.ndimage import (gaussian_filter1d, maximum_filter1d, median_filter,
                           minimum_filter1d, uniform_filter1d)
from scipy.signal import butter, sosfilt


def _s(x, a, b):
    u = np.clip((x - a) * (1. / (b - a)), 0., 1.)
    return u * u * (3. - 2. * u)


def _lisse(x, ms):
    return gaussian_filter1d(x, ms / 4., axis=0, mode="nearest", truncate=3.)


def _db(x):
    return 10. * np.log10(np.maximum(x, 1.e-25))


def _gain(db):
    return 10. ** (db * .05)


def _profil(f, hz, valeurs):
    return np.interp(f, hz, valeurs).astype(np.float32)


def _fenetres(x, h, pas):
    b = len(h) // 2
    return sliding_window_view(np.pad(x, b), len(h))[::pas]


def _analyse(fenetres, h, nf, f, sr, modele_q):
    """Mesure conjointe de la hauteur, des consonnes et de la pression vocale."""
    i450, i460, i1800, i2200 = np.searchsorted(f, [450, 460, 1800, 2200])
    retards = np.arange(round(.00225 * sr), round(.01417 * sr))
    fen = irfft(np.abs(rfft(h, n=nf, workers=1)) ** 2, workers=1)
    correction = fen[0] / fen[retards]
    trames = len(fenetres)
    stats = np.empty((8, trames), dtype=np.float32)
    niveau, bas, milieu, articulation, voyelle, periodicite, hauteur, qualite = stats
    if modele_q:
        hauteur = np.empty(trames)
        gauche_q, droite_q = np.searchsorted(retards, [round(sr * 56 / 24000),
                                                       round(sr * 325 / 24000)])
    for i in range(0, trames, 160):
        b = slice(i, i + 160)
        p = np.abs(rfft(fenetres[b] * h, n=nf, workers=1)) ** 2
        energie = p.sum(1) + (1.e-16 if modele_q else 1.e-21)
        niveau[b] = energie
        bas[b] = p[:, :i460].sum(1) / energie
        milieu[b] = p[:, :i1800].sum(1) / energie
        articulation[b] = p[:, i450:i2200].sum(1) / energie
        voyelle[b] = p[:, :i2200].sum(1)
        r = irfft(p, workers=1)
        if modele_q:
            c = r[:, retards] * fen[0] / (r[:, :1] + 1.e-14) / fen[retards]
            periodicite[b] = c[:, gauche_q:droite_q].max(1)
        else:
            c = r[:, retards] * correction / (r[:, :1] + 1.e-20)
            periodicite[b] = c.max(1)
        # Premier maximum net afin d'écarter les erreurs d'octave.
        local = c == maximum_filter1d(c, max(3, 2 * round(.000125 * sr) + 1), axis=1)
        k = np.argmax(np.where(local, c - (11.04 / sr) * retards, -2.), axis=1)
        j = np.arange(len(k))
        gauche = c[j, np.maximum(0, k - 1)]
        pic = c[j, k]
        droite = c[j, np.minimum(len(retards) - 1, k + 1)]
        delta = .5 * (droite - gauche) / np.maximum(2. * pic - gauche - droite, .001)
        hauteur[b] = sr / (retards[k] + np.clip(delta, -.5, .5))
        qualite[b] = pic

    db = _db(niveau / np.max(niveau))
    indice = np.arange(trames)
    if modele_q:
        bon = (qualite > .5) & (db > -40.)
    else:
        bon = (qualite > .53) & (db > -36.) & (milieu > .20)
    if np.any(bon):
        hauteur = np.interp(indice, indice[bon], hauteur[bon])
        if not modele_q:
            hauteur = hauteur.astype(np.float32)
        hauteur = _lisse(median_filter(hauteur, 5), 4.)
        if modele_q:
            bon = _lisse(_s(qualite, .48, .89), 3.) > .5
        registre = float(np.median(hauteur[bon])) if np.any(bon) else 160.
    else:
        hauteur.fill(170.)
        registre = 170.
    voix = np.maximum(_s(periodicite, .36, .77) * _s(milieu, .08, .5),
                      _s(bas, .03, .33))
    voix = _lisse(maximum_filter1d(voix, 3), 4.) * _s(db, -63., -41.)
    souffle = _s(1. - milieu, .14, .70)
    return db, hauteur, registre, voix, periodicite, souffle, voyelle, articulation


def _intonation(x, sr, pas, hauteur, registre, dose, grave, niveau, facteur, modele_q, seed):
    """Retard variable en cycles de la note locale, sans déplacement des consonnes."""
    if modele_q:
        # Même inflexion moyenne pour les trois personnages. Une légère
        # variation continue évite de figer la note des syllabes tenues.
        ecart = np.log2(hauteur / registre) * .24 * 12.
        r = _lisse(np.random.default_rng(seed).standard_normal(len(hauteur)), 28.)
        ecart += .04 * r / max(np.std(r), .05)
        demi_tons = (1.36 + ecart) * facteur * _s(dose, 0., .53)
        rapport = 2. ** (-demi_tons / 12.)
    else:
        # Réduire l'inflexion dans le grave et limiter la compression des montées.
        ecart = np.clip(np.log2(hauteur / registre) * 12., -4., 5.)
        demi_tons = np.clip(1.31 - .79 * grave + (.19 - .13 * grave) * ecart, .13, 2.10)
        demi_tons *= facteur * _s(dose, 0., .79) * _s(niveau, -50., -26.)
        rapport = _lisse(1. - 2. ** (-demi_tons / 12.), 7.)

    i = np.arange(len(x))
    t = np.arange(len(hauteur)) * pas
    f = np.interp(i, t, hauteur) / sr
    base = np.cumsum(f)
    glisse = np.interp(i, t, rapport)
    p = np.mod(np.cumsum((1. - glisse if modele_q else glisse) * f), 1.)
    a = np.interp(np.interp(base - p, base, i), i, x)
    b = np.interp(np.interp(base + (1. - p), base, i), i, x)
    poids = .5 - .5 * np.cos(np.pi * p)
    return ((1. - poids) * a + poids * b).astype(np.float32)


def _valider(s, sr, intensite, correction, air):
    x = np.asarray(s, dtype=np.float32)
    if x.ndim != 1 or not np.isfinite(x).all():
        raise ValueError("s doit être un tableau mono de valeurs finies.")
    if not np.isscalar(sr) or int(sr) != sr or not 16000 <= sr <= 48000:
        raise ValueError("sr doit être une fréquence entière de 16 000 à 48 000 Hz.")
    dose = np.asarray(intensite, dtype=np.float32)
    if dose.ndim != 0 and dose.shape != x.shape:
        raise ValueError("intensite doit être un scalaire ou un tableau de même forme que s.")
    if not np.isfinite(dose).all() or np.any(dose < 0.) or np.any(dose > 1.):
        raise ValueError("intensite doit être comprise entre 0 et 1.")
    if not 0. <= correction <= 1. or not -12. <= air <= 6.:
        raise ValueError("correction doit être entre 0 et 1 et air entre -12 et +6 dB.")
    return x, int(sr), dose



def mono(s, sr, intensite=.65, seed=110, *, profil='V', correction=1., air=0.):
    """Renvoie une réplique mono float32 de même longueur.

    Paramètres communs à atelier2.souffle.souffle.mono. À 0, préserve
    l'entrée. À 0,65, garde la voix. Vers 0,80, fait entendre une confidence
    proche du micro. Pour une bascule, utiliser une courbe lisse sur 100 ms.

    profil='V' adapte la baisse de hauteur au registre. Le profil 'Q'
    applique une inflexion commune aux trois personnages.
    correction=0 garde la hauteur d'origine. À 1, légère baisse des notes
    selon le registre. air ajuste le niveau du souffle seul en dB.
    Aucun changement des fichiers d'entrée, pas de limiteur en sortie.
    """
    x, sr, a = _valider(s, sr, intensite, correction, air)
    if profil not in ("V", "Q"):
        raise ValueError("Le profil doit être V ou Q.")
    modele_q = profil == "Q"
    n = len(x)
    if not n or not np.any(x) or not np.any(a):
        return x.copy()
    pas = round(.004 * sr)
    taille = 10 * pas
    nf = 2 * next_fast_len(round(taille * 8 / 15), real=True)
    h = np.hanning(taille + 1)[:-1].astype(np.float32)
    f = np.fft.rfftfreq(nf, 1. / sr).astype(np.float32)
    origine = _fenetres(x, h, pas)
    total = len(origine)
    if a.ndim:
        dose = _lisse(a[np.minimum(np.arange(total) * pas, n - 1)], 4.)
    else:
        dose = np.full(total, a, dtype=np.float32)
    db, f0, registre, voix, per, siffle, energie, articulation = _analyse(origine, h, nf, f, sr, modele_q)
    grave = float(1. - _s(registre, 113., 172.))
    if correction > 0.:
        y = _intonation(x, sr, pas, f0, registre, dose, grave, db, correction, modele_q, seed)
        notes = _fenetres(y, h, pas)
    else:
        notes = None

    # La note est portée par la partie stable de la voyelle. Les fins de
    # syllabes, les changements de pression et les consonnes forment l'air.
    pression = _lisse(_s(db, -19., -2.), 13.)
    descente = _lisse(np.maximum(0., pression - pression[np.minimum(
        np.arange(total) + 8, total - 1)]), 7.)
    qualite = _lisse(_s(per, .68, .99), 8.)
    ouverture = (.53 * (1. - pression) + .20 * (1. - qualite) + .66 * descente - .12)
    if modele_q:
        ouverture *= 1.1 * _s(dose, 0., .53)
        locale = np.clip(dose + (1. - dose) * ouverture, 0., .99)
        ton = (1. - locale) ** .64
        attaque = _lisse(_s(per, .45, .88), 6.)
        glisse = voix * _lisse(_s(per, .22, .48), 4.) * _s(dose, .1, .51)
        souplesse = .5
        balance = _gain(_profil(_lisse(db, 5.), [-64,-38,-29,-15,-6,-1,0],
                                [-3.,-1.,0.,0.,-.4,-1.8,-1.9]) * .5 * _s(dose, 0., .5))
        global_voix = np.ones_like(voix)
        quantite = _gain(air - 14.8 + 3. * ouverture) * voix * np.sin(np.pi / 2. * locale)
    else:
        ouverture *= .96 * _s(dose, 0., .61)
        locale = np.clip(dose + (1. - dose) * ouverture, 0., 1.)
        secret = _s(dose, .59, .99)
        ton = (1. - locale) ** (.56 + .16 * secret - .075 * grave)
        attaque = _lisse(_s(per, .45, .88), 6.)
        glisse = voix * _lisse(_s(per, .31, .55), 4.) * _s(dose, .1, .51)
        souplesse = .50 - .08 * grave
        tension = _lisse(_s(_db(articulation), -24., -8.), 12.)
        # Réduire l'air sur les consonnes nasales et sons presque purs.
        ajout = (air - 15.4 - 1.0 * grave + 2.8 * secret + 2.6 * ouverture
                 - (1. - tension) * (2.9 + .9 * grave) * (1. - .56 * secret))
        balance = _gain(_profil(_lisse(db, 5.), [-64,-38,-29,-15,-6,-1,0],
                                [-2.0,-.9,0.,0.,-.2,-.85,-.95]) * dose)
        global_voix = _gain((2.0 + .3 * grave) * dose * voix)
        quantite = _gain(ajout) * voix * np.sin(np.pi / 2. * locale)

    # Turbulence continue, faiblement modulée au rythme de la glotte. Pas de
    # boucle d'un son enregistré et pas d'émission ajoutée dans les pauses.
    rng = np.random.default_rng(seed)
    if modele_q:
        z = np.empty(n, dtype=np.float32)
        for i in range(0, n, 65536):
            z[i:i+65536] = rng.standard_normal(min(65536, n-i))
    else:
        z = rng.standard_normal(n, dtype=np.float32)
    phi = sosfilt(butter(2, 390, fs=sr, output="sos"), x).astype(np.float32)
    plancher = 1.e-7 if modele_q else 1.e-10
    env = np.sqrt(np.maximum(uniform_filter1d(phi*phi, round(.0177 * sr)), 0.) + plancher)
    modulation = .30 if modele_q else .35 + .12 * grave
    z *= np.maximum(.05 if modele_q else .06, 1. + modulation * phi / env)
    bruit = _fenetres(z, h, pas)

    # Les résonances suivent les voyelles. Relever légèrement les premières
    # résonances dans la turbulence tout en retenant le haut du spectre.
    hz = [0,120,200,330,500,680,860,1120,1430,1800,2200,2900,
          3650,4500,5400,6700,8000,9900,12000,16000]
    if modele_q:
        largeur, exposant, deplacement = 89., .49, .95
        courbe = _profil(f, hz, [-40,-34,-25,-17,-12,-8,-1,1,1,0,-1,0,
                                 0,0,-1,-2,-4,-7,-12,-23])
    else:
        largeur, exposant, deplacement = 90., .472, .93 - .22 * grave
        courbe = _profil(f, hz, [-37,-29,-23,-17,-12,-8,-2,1.5,2.,-.2,-1.,-.5,
                                 .3,-.3,-2.,-3.6,-5.8,-9.,-14.,-24.])
    scale = 24000. / sr
    coeff = .970 ** scale
    pre = ((1. - coeff)**2 + 4. * coeff * np.sin(np.pi * f / sr)**2)
    cible = f - deplacement * _profil(f, [0,230,400,670,920,1450,2300,4000,8200],
                                               [0,65,95,140,112,105,85,50,0])
    j = np.clip(np.searchsorted(f, cible, side="right"), 1, len(f) - 1)
    frac = (cible - f[j-1]) * (nf / sr)
    detail = _s(f, 300., 4200.)
    intact = _s(f, 300., 1950.)
    aere = _s(f, 700., 2800.)
    pente = _gain(-9. * _s(f, 450., 3600.))
    excitation = _gain(courbe)
    envelope = _lisse(energie, 4.)
    sortie = np.zeros((total - 1) * pas + taille, dtype=np.float32)
    normal = np.sum(h * h)

    # Blocs à recouvrement pour limiter la mémoire, sans couper la parole.
    for start in range(0, total, 160):
        stop = min(total, start + 160)
        left = max(0, start - 12)
        right = min(total, stop + 12)
        b = slice(left, right)
        u = slice(start - left, stop - left)
        X = rfft(origine[b] * h, n=nf, workers=1)
        p = np.abs(X)**2
        env = gaussian_filter1d((p * pre)**.70, largeur * nf / sr, axis=1,
                                mode="nearest", truncate=3.) ** (1. / .70)
        env = _lisse(env[:, j-1] * (1. - frac) + env[:, j] * frac, 3.5)
        spec = (env + (1.e-18 if modele_q else 1.e-19))**exposant * excitation
        S = rfft(bruit[b] * h, n=nf, workers=1)
        S /= ((np.abs(S)**2 + .05 * normal) / normal)**.30
        S *= spec
        mesure = _lisse((np.abs(S)**2).sum(1), 4.)
        S *= (np.sqrt(envelope[b] / (mesure + (1.e-18 if modele_q else 1.e-21))) * quantite[b])[:, None]
        S *= (1. - .95 * siffle[b, None] * aere)

        # N'affaiblir que la composante périodique, garder le même instant
        # d'apparition pour chaque attaque et les fricatives non voisées.
        filtre = (1. - souplesse * _s(f / f0[b, None].astype(np.float32), 1.05, 2.5)) * pente
        part = ton[b, None] * (1. - dose[b, None] * (1. - filtre))
        garde = np.maximum(siffle[b, None] * intact, detail * (1. - attaque[b, None])
                           * (1. + .25 * attaque[b, None]))
        if notes is None:
            pres = X
        else:
            note = rfft(notes[b] * h, n=nf, workers=1)
            pres = X + (note - X) * glisse[b, None]
        sec = pres * (1. - voix[b, None] * (1. - part))
        sec += X * (1. - part) * voix[b, None] * garde
        gain = balance[b] * global_voix[b] * (1. - .09 * dose[b] * siffle[b])
        Y = ((sec + S) * gain[:, None] - X)[u]
        bloc = irfft(Y, workers=1)[:, :taille] * (h * (8. / 30.))
        for k in range(10):
            w = bloc[k::10].reshape(-1)
            i = (start + k) * pas
            sortie[i:i + len(w)] += w

    delta = sortie[taille // 2:taille // 2 + n]
    if np.any(x == 0.):
        # Maintenir les silences numériques du montage et lisser les bords.
        bord = round(.0015 * sr)
        vide = minimum_filter1d((x == 0.).astype(np.uint8), 2 * pas + 1)
        blanc = maximum_filter1d(vide, 2 * (pas + bord) + 1)
        delta *= 1. - uniform_filter1d(blanc.astype(np.float32), 2 * bord + 1)
    delta *= _s(a, 0., .12)
    return x + delta

