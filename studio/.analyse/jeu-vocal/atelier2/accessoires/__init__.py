"""Accessoires de scène. Bruitages originaux, mono sec, sans échantillon externe.

La même graine restitue le même geste. Le moteur de salle se charge des
déplacements et des réflexions. Les intervalles de temps sont en secondes.
"""
from __future__ import annotations

import math
import operator
from functools import lru_cache

import numpy as np
from scipy import signal

__all__ = ["bruitage", "DUREES", "LIBELLES"]

_FS = 48000
_TAU = 2. * np.pi

# Durée, maximum visé du niveau RMS sur 80 ms en dBFS, plafond de crête.
_REGLAGES = {
    "bol": (.380, -32.0, .122),
    "cavalcade": (.600, -36.9, .091),
    "papier": (.590, -36.5, .086),
    "cles": (.590, -37.5, .081),
    "couvert": (.620, -37.0, .078),
    "chaise": (.735, -34.0, .124),
}
LIBELLES = {
    "bol": "Poser un bol à l’envers",
    "cavalcade": "Petites pattes sous le bol",
    "papier": "Échanger une feuille",
    "cles": "Poser un trousseau",
    "couvert": "Cuillère sur une assiette",
    "chaise": "Tirer une chaise",
}
DUREES = {k: v[0] for k, v in _REGLAGES.items()}


@lru_cache(maxsize=32)
def _filtre(bas, haut):
    return signal.butter(2, (bas, haut), fs=_FS, btype="bandpass", output="sos")


class _Son:
    def __init__(self, duree, seed):
        self.n = round(_FS*duree)
        self.y = np.zeros(self.n, dtype=np.float64)
        self.alea = np.random.Generator(np.random.PCG64(seed))
        self.u = self.alea.uniform

    def fenetre(self, t, d):
        debut = max(0, round(t*_FS))
        fin = max(debut, min(debut+round(d*_FS), self.n))
        return self.y[debut:fin], np.arange(fin-debut, dtype=np.float64)/_FS

    def bruit(self, n, bas, haut):
        # Amorcer le filtre avant de conserver le bruit.
        marge = 130
        x = self.alea.standard_normal(n+marge)
        w = signal.sosfilt(_filtre(bas, haut), x)[marge:]
        w /= max(1e-9, math.sqrt(float(np.sum(w*w))/max(1, n)))
        return w

    def vibrer(self, t, hz, niveau, chute, attaque=.0003, pente=0., phase=0.):
        y, s = self.fenetre(t, chute*7.)
        env = -np.expm1(-s/attaque)*np.exp(-s/chute)
        y += niveau*env*np.sin(_TAU*s*(hz+.5*pente*s)+phase)

    def choc(self, t, bas, haut, niveau, chute, attaque=.0002):
        y, s = self.fenetre(t, chute*7.)
        y += niveau*(-np.expm1(-s/attaque))*np.exp(-s/chute)*self.bruit(len(y), bas, haut)

    def glisser(self, t, duree, bas, haut, niveau, agitation, vitesse, courbe=1.):
        y, s = self.fenetre(t, duree)
        if not len(y):
            return
        z = np.arange(math.ceil(duree*vitesse)+1)
        grain = np.interp(s*vitesse, z, self.u(-1., 1., len(z)))
        forme = np.sin(np.pi*s/duree)**courbe
        y += niveau*forme*(1.+agitation*grain)*self.bruit(len(y), bas, haut)

    def finir(self, sr, rms_db, limite):
        y = signal.sosfilt(_filtre(59, 15100), self.y)
        y[:24] *= np.linspace(0., 1., 24)
        y[-720:] *= np.linspace(1., 0., 720)
        if sr != _FS:
            g = math.gcd(sr, _FS)
            n = round(len(self.y)*sr/_FS)
            # Éviter un filtre polyphasé géant pour un taux inhabituel.
            if max(sr, _FS)//g > 1000:
                y = signal.resample(y, n)
            else:
                y = signal.resample_poly(y, sr//g, _FS//g)[:n]
        y[0] = y[-1] = 0.
        k = round(.080*sr)
        cumul = np.cumsum(np.r_[0., y*y])
        rms = math.sqrt(max(1e-14, (cumul[k:]-cumul[:-k]).max()/k))
        gain = min(limite/max(1e-12, np.max(np.abs(y))), (10.**(rms_db/20.))/rms)
        return np.asarray(y*gain, dtype=np.float32)


def _bois(g, t, niveau, taille):
    # Table creuse. Le premier mode est à peine audible sur un petit téléphone.
    for f, poids, chute in ((117., .58, .034), (176., .80, .023), (288., .42, .018),
                            (474., .25, .014), (610., .20, .011), (1010., .14, .007)):
        g.vibrer(t, f*taille, niveau*poids*g.u(.68, 1.28), chute, .00047,
                 phase=g.u(-.45, .45))
    g.choc(t, 120, 1960, niveau*.47, .006, .00015)


def _porcelaine(g, t, niveau, taille, duree):
    # Doublets irréguliers du bord, contacts de plus en plus amortis.
    for hz, poids, chute in ((579., .29, .021), (1098., .39, .038), (1842., .26, .047),
                             (2871., .23, .024), (4236., .14, .021), (7281., .09, .014)):
        h = hz*taille
        a = niveau*poids*g.u(.72, 1.23)
        g.vibrer(t, h, a, chute*duree, .00011, phase=g.u(-.9, .9))
        if 980. < hz < 3800.:
            g.vibrer(t, h*1.014, a*g.u(.36, .76), chute*duree*.78,
                     .0001, phase=g.u(-1.8, 1.6))
    g.choc(t, 1420, 9800, .52*niveau, .0027, .00009)


def _bol(g):
    bois, bol = g.u(.93, 1.08), g.u(.965, 1.035)
    # L'anneau touche d'abord d'un seul côté puis pivote et se pose à plat.
    temps = g.u(.91, 1.09)
    for i, (retard, impact) in enumerate(((0., .90), (.046, .83), (.068, .38), (.082, .22))):
        t = .009 + retard*temps
        _bois(g, t, impact, bois)
        _porcelaine(g, t+.00012, impact*(.52 if i == 0 else .81), bol, .96-.12*i)
    # Air captif et contact légèrement frotté lorsque les doigts lâchent prise.
    g.vibrer(.052, 357.*bol, .68, .023, .0011, -848.)
    g.glisser(.066, .076, 396, 2640, .088, .78, 128.)
    g.glisser(.069, .089, 1850, 7580, .044, .81, 206., 1.5)
    g.choc(.117, 230, 1650, .17, .010, .0018)


def _cavalcade(g):
    bois, bol = g.u(.92, 1.10), g.u(.965, 1.035)
    # Deux petits appuis hésitants, puis la course.
    pas = ((.014, .67), (.083, .47), (.196, .91), (.243, .67),
           (.334, .96), (.376, .58), (.427, .65), (.459, .41))
    for i, (date, a) in enumerate(pas):
        t = date + g.u(-.004, .004)
        poids = a*g.u(.89, 1.08)
        h = (1. if i%2 else 1.31)*(525.+730.*t)*g.u(.90, 1.08)
        g.choc(t, 1950, 9940, .123*poids, .0026, .00011)
        g.vibrer(t, h, .45*poids, .0078, .00016, -3100.)
        g.vibrer(t, h*2.65, .093*poids, .0049, .0001)
        _bois(g, t+.001, poids*.24, bois)
        g.choc(t+g.u(.009, .014), 1740, 7800, .043*poids, .0028)
        if i in (0, 2, 4):
            _porcelaine(g, t+.003, poids*.27, bol, .42)
    # Le rebord frotte le plateau par à-coups.
    for t, d, a in ((.02, .076, .58), (.161, .141, 1.15), (.274, .126, .94), (.383, .147, .72)):
        g.glisser(t, d, 348, 2980, .017*a, .96, 153.)
        g.glisser(t, d, 2100, 8110, .012*a, .87, 285., .8)
        g.glisser(t, d, 106, 736, .023*a, .78, 120., .8)

    # L'appui d'un côté du rebord glisse et fait chanter brièvement la table.
    for t, d, h in ((.070, .012, 698.), (.282, .010, 1291.), (.448, .012, 672.)):
        g.vibrer(t, h, .176, d, .0011, 5539.)
        g.vibrer(t, h*2.09, .092, d*.7, .0012, 9388.)
        g.glisser(t, 2.5*d, 1930, 7150, .048, .85, 410., .49)
    _bois(g, .503, .36, bois)
    _porcelaine(g, .505, .38, bol, .53)
    g.choc(.537, 350, 2210, .09, .010)


def _papier(g):
    # Le pouce plie un coin, frottement entre les feuilles puis léger
    # déploiement. Chaque train d'impulsions est associé à un mouvement.
    echelle = g.u(.95, 1.05)
    tempo = .94+1.8*(echelle-1.)
    ensembles = ((.016, .064, .60), (.053, .195, 1.),
                 (.174, .138, .73), (.350, .111, .81), (.423, .109, .28))
    for j, (t, duree, a) in enumerate(ensembles):
        t = t*tempo + g.u(-.011, .011)
        a *= g.u(.83, 1.16)
        d = duree*g.u(.88, 1.10)
        g.glisser(t, d, 525, 2800, a*.122, .76, 130.)
        g.glisser(t+.006, d*.92, 1900, 7200, a*.094, .87, 337., 1.65)
        g.glisser(t+.009, d*.8, 6600, 13800, a*.052, .88, 791., .8)
        g.glisser(t, d, 139, 1040, a*.169, .69, 92., 1.24)
        for _ in range(int(147*d)):
            date = t+d*g.alea.beta(1.55, 1.8)
            niveau = a*g.u(.07, .46)**1.45
            tau = g.u(.00055, .0036)
            g.choc(date, 1550, 9800, niveau, tau, .00007)
            g.vibrer(date, g.u(940., 4380.), niveau*1.1, tau*1.24,
                     .0001, g.u(-42000., 39500.))
        # Ondes de flexion du papier à la séparation et à la reprise.
        if j in (1, 3):
            t0 = t+d*g.u(.39, .68)
            for hz, gain in ((214., .41), (376., .47), (675., .32), (1048., .27), (1709., .14)):
                h = hz*g.u(.87, 1.16)*echelle
                g.vibrer(t0+g.u(0., .004), h, a*gain, .012, .00092, h*g.u(-4., 7.))
            g.choc(t0+.004, 380, 2180, a*.55, .014, .0008)
            g.choc(t0, 1840, 10900, a*.18, .006, .00018)
    g.glisser(.049, .287*tempo, 2147., 10747., .052, .71, 253., .65)
    g.glisser(.058, .350*tempo, 392., 5732., .077, .54, 256., 1.1)
    g.choc(.238*tempo, 870, 10200, .52, .004, .0001)
    g.choc(.243*tempo, 165, 1150, .56, .012, .0003)
    g.choc(.182*tempo, 244, 3000, .39, .014, .0032)
    g.choc(.049, 117, 1420, .36, .015, .001)
    g.choc(.452*tempo, 211, 3850, .31, .014, .0008)


def _cles(g):
    # Trois lames en laiton, l'anneau plus clair et le boîtier du bip.
    hauteurs = g.u(.94, 1.06, 3) * np.array((1632., 2217., 2633.))
    fenetres = ((.014, .077, .37, 4), (.093, .101, .62, 6),
                (.216, .047, 1., 9), (.282, .107, .64, 6), (.382, .092, .25, 4))
    vitesse = g.u(.96, 1.04)
    for i, (at, d, energie, n) in enumerate(fenetres):
        at *= vitesse
        g.glisser(at, d, 3450, 11710, .061*energie, .88, 490.)
        for j, t in enumerate(np.sort(g.u(at, at+d, n))):
            a = energie*g.u(.43, 1.14)
            h = hauteurs[(j+i)%3]*g.u(.97, 1.03)
            # Les lames résonnent peu lorsqu'elles sont à plat sur le bois.
            tenue = g.u(.72, 1.2)*(.63 if i >= 2 else 1.05)
            for f, gain, chute in ((h, .23, .014), (2.271*h, .48, .021),
                                    (3.116*h, .37, .012), (4.177*h, .27, .008)):
                g.vibrer(t, f, a*gain, chute*tenue, .00011, phase=g.u(.1, 3.0))
            g.choc(t, 845, 6630, .31*a, .0029, .00007)
            g.choc(t, 4330, 13670, .58*a, .0016, .00004)
        g.vibrer(at+.019, 3171., .18*energie, .016, .00014)
        g.choc(at+.008, 310, 2170, .31*energie, .006, .00028)
    bois = g.u(.95, 1.09)
    for t, a in ((.227, 1.15), (.277, .91), (.308, .58), (.361, .27)):
        _bois(g, t*vitesse, a, bois)
        g.vibrer(t*vitesse, 715., .31*a, .009, .00034)
    g.glisser(.273*vitesse, .143, 425, 5340, .082, .9, 320.)


def _couvert(g):
    # La cuillère glisse jusqu'au bord d'une assiette puis l'autre
    # extrémité retombe en vibrant. La main en amortit le manche.
    plat, acier = g.u(.82, .89), g.u(.91, 1.02)
    at = g.u(.092, .128)
    g.glisser(.01, at, 630, 3420, .024, .87, 209.)
    g.glisser(.018, at*.79, 2800, 10980, .019, .86, 390.)
    for _ in range(14):
        t = g.u(.012, at)
        g.vibrer(t, g.u(2700., 2800.)*plat, g.u(.019, .088), .0064, .0014)
        g.choc(t, 445, 6170, .044, .0026)
    for j, (ecart, gain) in enumerate(((.0, 1.), (.035, .47), (.121, .54), (.162, .31))):
        t = at + ecart*g.u(.968, 1.036)
        _porcelaine(g, t, .96*gain, plat, 1.26-j*.18)
        tenue = .84 if j < 2 else .52
        g.choc(t+.002, 442, 3310, gain*.47, .0078, .0008)
        g.vibrer(t+.0005, 4135.*plat, gain*.29, .041*tenue, .00012)
        g.vibrer(t+.0006, 3260.*plat, gain*.22, .033*tenue, .00013)
        g.vibrer(t+.0006, 724.*plat, gain*.34, .035*tenue, .00032)
        for h, v, k in ((439., .19, .023), (1178., .22, .039), (2761., .25, .047),
                        (4647., .20, .054), (6941., .19, .035)):
            g.vibrer(t+.00016, h*acier, gain*v*g.u(.75, 1.19), k*tenue,
                     .00016, phase=g.u(-1., 1.))
        g.choc(t, 1980, 12070, gain*.42, .0034)
        g.vibrer(t, 291.*plat, gain*.44, .021, .0003)
    g.glisser(at+.143, .143, 277, 4340, .045, .91, 181., 1.18)
    g.glisser(at+.198, .106, 1927, 6030, .020, .93, 203., .64)
    for _ in range(4):
        t = g.u(at+.199, at+.286)
        g.choc(t, 441, 5010, .051, .0048, .00034)
        g.vibrer(t, 3382.*acier, .049, .0089, .00082)
    g.vibrer(at+.247, 478.*plat, .145, .018, .0016)
    g.choc(at+.247, 125, 2050, .15, .012, .001)


def _chaise(g):
    # Les deux patins avant ne commencent pas à glisser ensemble.
    taille, allure = g.u(.93, 1.08), g.u(.92, 1.08)
    _bois(g, .031, .266, taille)
    g.choc(.041, 540, 3480, .18, .007, .00083)
    for j in range(2):
        debut = .042+j*.072
        d = (.373-j*.016)*allure
        y, t = g.fenetre(debut, d)
        u = t/d
        v = np.interp(u*26., np.arange(27), g.u(-1., 1., 27))
        x = np.interp(u*7., np.arange(8), (0., .63, .44, .78, .53, .71, .89, 0.))
        e = x*(1.+.32*v)
        freq = (550.+75.*x+11.*v+j*347.)*taille
        phase = np.cumsum(freq)/_FS
        impulsions = np.maximum(0., np.cos(_TAU*phase))**8
        z = .055*g.bruit(len(t), 177, 1163)+.022*g.bruit(len(t), 1140, 5680)
        trem = (1.+.59*np.cos(phase*1.54))
        y += e*trem*z
        # Le bois vibre aux points de contact.
        r = np.interp(u*6., np.arange(7), (.1, .39, .06, .2, .68, .51, .08))
        y += e*(.32+.09*v)*r*impulsions
        y += e*.078*g.bruit(len(t), 142, 369)
        y += e*.036*g.bruit(len(t), 616, 795)
        for _ in range(12):
            b = g.u(.08, .98)
            depart = debut+b*d
            vol = g.u(.012, .115)*np.sin(np.pi*b)
            g.choc(depart, 440, 2450, vol, .004, .00027)
            g.vibrer(depart, 125*taille, 1.24*vol, .012, .0002)
            g.vibrer(depart, 336*taille, .85*vol, .007, .00033)
    for t, a in ((.380, .30), (.445, .31), (.480, .55)):
        _bois(g, t*allure, a, taille)
        g.choc(t*allure, 118, 1430, a*.31, .023, .0018)
        g.vibrer(t*allure+.002, 93.*taille, .48*a, .046, .0008)


_FABRIQUES = {
    "bol": _bol, "cavalcade": _cavalcade, "papier": _papier,
    "cles": _cles, "couvert": _couvert, "chaise": _chaise,
}


def bruitage(cue, sr=48000, seed=73):
    """Renvoie un tableau NumPy mono float32. Fréquence entière de 16 à 96 kHz."""
    if not isinstance(cue, str) or cue not in _FABRIQUES:
        raise ValueError("Accessoire inconnu.")
    if isinstance(sr, (bool, np.bool_)) or isinstance(seed, (bool, np.bool_)):
        raise ValueError("La fréquence et la graine doivent être entières.")
    try:
        sr = operator.index(sr)
        seed = operator.index(seed)
    except TypeError as ex:
        raise ValueError("La fréquence et la graine doivent être entières.") from ex
    if not 16000 <= sr <= 96000 or not 0 <= seed < 2**64:
        raise ValueError("Fréquence ou graine hors limites.")
    duree, rms, limite = _REGLAGES[cue]
    g = _Son(duree, seed)
    _FABRIQUES[cue](g)
    return g.finir(sr, rms, limite)
