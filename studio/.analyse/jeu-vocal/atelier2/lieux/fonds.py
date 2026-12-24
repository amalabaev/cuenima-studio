"""Couleurs d'ambiance entièrement synthétiques pour trois décors de dialogue."""
from __future__ import annotations

import math
import numpy as np
from scipy.signal import resample_poly
from acoustique._ambiances import F, PI2, _Bed, _swell, _ticks, f32


class _Fond(_Bed):
    """Un générateur dédié par famille évite de changer le début au remontage."""

    def _rue(self, force, cote, fenetre):
        # Roulement isolé derrière une fenêtre. Le passage reste sous les voix.
        self.rng = self.generator(1610)
        t = self.rng.uniform(-1.1, .6)
        while t < self.duration:
            d = self.rng.uniform(5.2, 8.5)
            u = _ticks(d)
            x = 5.8 * (u/d - .42)
            r = np.sqrt(1 + x*x)
            p = cote + .17 * x/r
            aspiration = self.dust(d, 63, 182) * .6
            aspiration += self.dust(d, 162, 402) * .41
            aspiration += self.dust(d, 417, 850) * .24
            aspiration += self.dust(d, 699, 1680) * fenetre
            # Une pente au passage et un moteur à peine audible dans le grave.
            hz = self.rng.uniform(83, 119) * (1. - .036*x/r)
            phase = np.cumsum(hz * f32(math.tau/F), dtype=f32)
            aspiration += .106*np.sin(phase) + .039*np.sin(phase*2.03)
            env = _swell(u, .26*d, .35*d, .39*d) / r
            self.touch(t, aspiration*env, force*self.rng.uniform(.8, 1.15), p)
            t += self.rng.uniform(14, 32)

    def _insectes(self):
        # Insectes lointains perçus par l'entrebâillement d'une fenêtre.
        # Deux rythmes irréguliers, sans horloge ni sifflement continu.
        self.rng = self.generator(1647)
        t = self.rng.uniform(.48, 1.9)
        while t < self.duration:
            emplacement = self.rng.uniform(.21, .56)
            freq = self.rng.uniform(3180, 3620)
            volume = self.rng.uniform(.079, .156)
            for _ in range(int(self.rng.integers(2, 5))):
                for _ in range(int(self.rng.integers(3, 6))):
                    d = self.rng.uniform(.016, .024)
                    u = _ticks(d)
                    ph = PI2 * (freq * self.rng.uniform(.994, 1.006)*u - 3170*u*u)
                    ch = np.sin(ph) + .15*self.dust(d, 3080, 3920)
                    self.touch(t, ch*_swell(u, d*.32, 0, d*.68),
                               volume*self.rng.uniform(.75, 1.2), emplacement)
                    t += d + self.rng.uniform(.006, .014)
                t += self.rng.uniform(.18, .34)
            t += self.rng.uniform(5.1, 10.5)

    def chambre(self):
        # Sous une fenêtre côté droit, tissus amortissants, ni tic-tac ni ronflette.
        self.texture(70, 53, 129, .52, .31, 4.8, .14, .08)
        self.texture(71, 115, 286, .41, .45, 3.1, .14, .18)
        self.texture(72, 229, 683, .245, .53, 3.9, .13)
        self.texture(73, 527, 1370, .095, .62, 2.4, .16, .19)
        self.texture(74, 1180, 3290, .037, .71, 2.7, .14)
        self.texture(75, 2410, 5240, .014, .78, 2.8, .21)
        if self.detail:
            self._rue(.88, .40, .095)
            self._insectes()

    def hall(self):
        # Courant d'air dans le sas et ventilation de la cage d'ascenseur.
        self.texture(81, 50, 144, .51, .21, 2.76, .09)
        self.texture(82, 104, 302, .42, .48, 3.45, .095)
        self.texture(83, 215, 590, .33, .58, 2.2, .14)
        self.texture(84, 565, 1480, .155, .67, 1.52, .16, -.19)
        self.texture(85, 1120, 3070, .062, .74, 1.61, .14)
        self.texture(86, 2290, 5270, .022, .78, .89, .16, -.12)
        self.texture(87, 181, 199, .127, .34, 3.9, .12, .22)
        if not self.detail:
            return
        self._rue(.64, -.47, .17)
        self.rng = self.generator(1735)
        t = self.rng.uniform(.58, 1.73)
        while t < self.duration:
            # Déplacement mécanique amorti d'un vantail, puis légère reprise.
            p = self.rng.uniform(.22, .66)
            d = self.rng.uniform(1.03, 1.84)
            u = _ticks(d)
            env = _swell(u, .23*d, .42*d, .35*d)
            y = self.dust(d, 119, 385)*.56 + self.dust(d, 430, 1150)*.37
            y += self.dust(d, 1130, 3050)*.13
            y *= 1. + .09*np.sin(PI2*17.*u)
            self.touch(t, env*y, .93, p, .68)
            self.impact(t+d-.08, p, [(116,.62,.065),(228,.51,.045),(452,.31,.052),
                                      (926,.18,.042),(1472,.14,.035)],
                        1.69, .34, 90, 2480, .024, 1., 1.47, .72)
            self.impact(t+d+.023, p, [(377,.41,.056),(943,.25,.049),(1791,.18,.035)],
                        .92, .25, 174, 3450, .013, 1., 1.24, .8)
            t += self.rng.uniform(15., 29.)

    def _feuillage(self):
        self.rng = self.generator(1810)
        t = self.rng.uniform(-.77, .48)
        while t < self.duration:
            d = self.rng.uniform(1.4, 3.5)
            u = _ticks(d)
            pan = self.rng.choice([-1., 1.])*self.rng.uniform(.29, .66)
            vent = _swell(u, .34*d, .14*d, .52*d)
            souffle = self.dust(d, 411, 992)*.27 + self.dust(d, 1440, 3290)*.157
            souffle += self.dust(d, 3180, 6020)*.088
            mouvements = np.interp(u, np.arange(0, d+.09, .09),
                                   self.rng.uniform(.43, 1.4, len(np.arange(0, d+.09, .09))))
            self.touch(t, souffle*vent*mouvements.astype(f32), .78, pan+.11*np.sin(PI2*u/d))
            # Les petits frottements sont plus nombreux au cœur de la rafale.
            for _ in range(int(self.rng.integers(29, 57))):
                pos = self.rng.triangular(.10, .4, .84)
                dt = self.rng.uniform(.018, .104)
                v = _ticks(dt)
                grain = self.dust(dt, self.rng.uniform(881, 2320), self.rng.uniform(3250, 5900))
                self.touch(t+pos*d, grain*_swell(v, dt*.21, .02*dt, .77*dt),
                           self.rng.uniform(.036, .16), pan+self.rng.uniform(-.24, .24))
            t += d + self.rng.uniform(1.3, 3.81)

    def _oiseaux(self):
        # Courts appels lointains, avec inflexions irrégulières et attaque d'air.
        self.rng = self.generator(1820)
        t = self.rng.uniform(.45, 1.4)
        while t < self.duration:
            p = self.rng.choice([-1., 1.])*self.rng.uniform(.32, .73)
            base = self.rng.uniform(2080, 2830)
            niveau = self.rng.uniform(.28, .51)
            for j in range(int(self.rng.integers(2, 5))):
                d = self.rng.uniform(.084, .19)
                u = _ticks(d)
                arc = self.rng.choice([[.86, .92, 1.25, 1.00, .84],
                                       [1.04, 1.22, 1.03, .91, .72],
                                       [.77, .88, 1.01, 1.21, 1.15]])
                contour = np.interp(u/d, [0, .15, .36, .78, 1.], arc).astype(f32)
                hz = base*self.rng.uniform(.91, 1.18)*contour
                hz *= 1. + .018*np.sin(PI2*u*self.rng.uniform(37,62))
                phase = np.cumsum(hz*f32(math.tau/F), dtype=f32)
                son = np.sin(phase) + .115*np.sin(phase*2.002)
                son += .15 * self.dust(d, 1790, 5640)
                env = _swell(u, d*.23, d*.09, d*.68)
                x = son*env*(1. + .19*np.sin(PI2*u*29.4))
                self.touch(t, x, niveau*self.rng.uniform(.77,1.04), p)
                self.touch(t+.027, x, niveau*.12, -.6*p)
                t += d+self.rng.uniform(.06, .24)
            t += self.rng.uniform(4.3, 9.5)

    def jardin(self):
        # Air diffus, feuillage à deux distances, fond grave de ville éloignée.
        self.texture(91, 59, 169, .33, .30, 4.7, .21)
        self.texture(92, 141, 381, .249, .54, 2.3, .26)
        self.texture(93, 308, 823, .188, .63, 2.33, .28)
        self.texture(94, 618, 1510, .128, .69, 2.1, .31)
        self.texture(95, 1320, 3260, .084, .73, 1.9, .41)
        self.texture(96, 2810, 6280, .043, .80, 1.86, .36)
        if self.detail:
            self._feuillage()
            self._oiseaux()


def background(name, n, sr, seed, *, gain, detail):
    """Même convention de gain et de marges que acoustique._ambiances."""
    b = _Fond(math.ceil(n*F/sr)+24, seed, detail)
    getattr(b, name)()
    div = math.gcd(sr, F)
    y = resample_poly(b.bus, sr//div, F//div, axis=0)[:n].astype(f32, copy=False)
    y *= f32(gain)
    k = min(n//2, round(.054*sr))
    if k:
        bord = np.sin(np.linspace(0., np.pi/2., k, dtype=f32))**2
        y[:k] *= bord[:,None]
        y[-k:] *= bord[::-1,None]
    return y
