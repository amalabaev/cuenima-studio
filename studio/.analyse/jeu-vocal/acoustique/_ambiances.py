"""Fonds stéréo synthétiques. Bruits filtrés et petits événements modaux, sans échantillons."""
from __future__ import annotations
from functools import lru_cache
import math
import numpy as np
from scipy.signal import butter, sosfilt, resample_poly

F = 16000
PI2 = np.float32(math.tau)
f32 = np.float32


@lru_cache(maxsize=256)
def _filter(lo, hi, order):
    h = butter(order, [lo, hi], btype="bandpass", fs=F, output="sos").astype(f32)
    unit = np.zeros(4096, f32)
    unit[0] = 1.
    # Étalonnage sur impulsion, pas sur le pic du clip. Une courte ambiance
    # n'augmente pas brusquement de niveau si le bruit de fond est calme.
    h[0, :3] /= np.linalg.norm(sosfilt(h, unit))
    return h


def _band(rng, length, lo, hi, order=2):
    return sosfilt(_filter(lo, hi, order), rng.standard_normal(length, dtype=f32))


def _ticks(d):
    return np.arange(round(max(0., d)*F), dtype=f32)/F


def _swell(t, rise, plateau, fall):
    up = np.clip(t / max(.0001, rise), 0., 1.)
    down = np.clip((rise+plateau+fall-t) / max(.0001, fall), 0., 1.)
    return (.5-.5*np.cos(np.pi*up))*(.5-.5*np.cos(np.pi*down))


class _Bed:
    def __init__(self, length, seed, detail):
        self.n = int(length)
        self.duration = self.n / F
        self.time = np.arange(self.n, dtype=f32)/F
        self.bus = np.zeros((self.n, 2), dtype=f32)
        self.seed = seed
        self.detail = f32(detail)
        self.rng = self.generator(1300)

    def generator(self, group):
        return np.random.default_rng((self.seed*16381+int(group)*98251) % (1<<63))

    def drift(self, index, dt=1., amount=.09):
        """Variation continue par interpolation entre points aléatoires."""
        rng = self.generator(index+700)
        z = rng.random(math.ceil(self.duration/dt)+3, dtype=f32)*2-1
        t = self.time / f32(dt)
        idx = t.astype(np.int32)
        phase = .5-.5*np.cos(np.pi*(t-idx.astype(f32)))
        return 1+f32(amount)*(z[idx]*(1-phase)+z[idx+1]*phase)

    def spread(self, x, pan=0., start=0.):
        offset = int(round(start*F))
        lo, hi = max(0, -offset), min(self.n-offset, len(x))
        if hi <= lo:
            return
        if not np.isscalar(pan):
            pan = pan[lo:hi]
        self.bus[offset+lo:offset+hi, 0] += x[lo:hi]*np.sqrt(f32(1.)-pan)
        self.bus[offset+lo:offset+hi, 1] += x[lo:hi]*np.sqrt(f32(1.)+pan)

    def texture(self, i, lo, hi, level, width=.5, period=2.4, mod=.12, pan=0.):
        env = self.drift(3*i, period, mod)*f32(level)
        main = _band(self.generator(3*i), self.n, lo, hi)
        self.spread(env*main*f32(math.sqrt(1.-width**2)), pan)
        for ch in (0, 1):
            u = _band(self.generator(3*i+1+ch), self.n, lo, hi)
            self.bus[:, ch] += env * u * f32(width)

    def tone(self, f, gain, wobble=0., rate=.21, pan=0.):
        t = self.time
        self.spread(f32(gain)*np.sin(PI2*f*t+wobble*np.sin(PI2*t*rate)), pan)

    def dust(self, duration, lo, hi):
        return _band(self.rng, round(duration*F), lo, hi)

    def touch(self, at, x, level, pan, space=0.):
        if not self.detail:
            return
        y = x*f32(self.detail*level)
        self.spread(y, pan, at)
        if space:
            # Images de niveau faible et à bande réduite. Elles donnent aux
            # petits sons une origine commune avec le mobilier.
            g = f32(space*.17)
            wet = sosfilt(_filter(130, 3850, 1), y) * g
            self.spread(wet, -pan*.8, at+.012*space)
            self.spread(wet*.68, .4, at+.021*space)
            self.spread(wet*.41, -.61, at+.037*space)
            if space > .92:
                self.spread(wet*.31, .68, at+.065*space)
                self.spread(wet*.23, -.37, at+.128*space)
                self.spread(wet*.147, .17, at+.20*space)

    def impact(self, at, pan, modes, level, dur, low=650, high=4550,
               length=.008, size=1., space=.5, grit=.65):
        t = _ticks(dur)
        x = self.dust(dur, low, high)*np.exp(-t/length)*f32(grit)
        for freq, amp, decay in modes:
            f = freq*size*self.rng.uniform(.996,1.004)
            if f < .45*F:
                x += amp*np.sin(PI2*t*f+self.rng.uniform(-math.pi, math.pi))*np.exp(-t/decay)
        x *= _swell(t, min(length/6., .0015), dur-.018, .015)
        self.touch(at, x, level, pan, space)

    def china(self, x, pan, volume, damp, size=.95):
        # Coup de cuillère sur un bord de tasse en céramique.
        self.impact(x, pan, [(598.,.13,.045), (1119.,.5,.063), (1874.,.74,.126),
                            (2361.,.29,.08), (3485.,.63,.053), (5131.,.21,.077)],
                    volume,.75, 1020,5700,.006,size, damp, .72)

    def cup(self, x, pan, volume, damp, size=.95):
        self.impact(x, pan, [(178.,.73,.025),(389.,.41,.017),(891.,.33,.013),
                             (2148.,.63,.033),(2910.,.41,.017)],
                    volume,.23,130,2950,.009,size,damp,.74)
        self.china(x+.031, pan, volume*.185, damp,size)

    def murmur(self, people, amount):
        # Incidents vocaux abstraits. Des harmoniques à hauteur variable passent
        # par deux résonances larges. Aucune syllabe, aucune voix enregistrée.
        if not self.detail:
            return
        for agent in range(people):
            rng = self.generator(8228+agent*93)
            register = rng.uniform(109.,159.) if agent%2 else rng.uniform(179.,227.)
            pan = rng.uniform(-.78,.78)
            t = -rng.uniform(0., 2.5)
            while t < self.duration:
                length = rng.uniform(.76,2.62)
                pitch = register*rng.uniform(.89,1.14)
                base = t
                emphasis = rng.uniform(.59,1.09)
                while t < base+length:
                    d = rng.uniform(.164,.495)
                    ts = _ticks(d)
                    f0 = pitch*rng.uniform(.92,1.09)
                    slope = rng.uniform(-.27,.12)
                    phase = PI2*f0*ts*(1.+slope*.5*ts/d)
                    phase += rng.uniform(.12,.58)*np.sin(PI2*rng.uniform(3.,7.)*ts)
                    f1, f2 = rng.uniform(327.,699.), rng.uniform(925.,2177.)
                    y = np.zeros_like(ts)
                    for h in range(1, min(18, int(2600./f0))):
                        centre = h*f0
                        shade = (.3+.81*math.exp(-((centre-f1)/171.)**2)
                                 +.52*math.exp(-((centre-f2)/339.)**2))
                        y += np.sin(h*phase + rng.uniform(-1.,1.))*f32(shade/h**.765)
                    y += _band(rng,len(ts),154,1730)*.24
                    y += _band(rng,len(ts),740,3820)*rng.uniform(.021,.12)
                    ratio = rng.uniform(.18,.41)
                    env = _swell(ts,d*ratio,d*(.43-.78*ratio),d*(.57-.22*ratio))
                    self.touch(t, y*env, amount*emphasis*rng.uniform(.58,1.31),pan,1.17)
                    t += d*rng.uniform(.61,1.02)
                    pitch *= rng.uniform(.97,1.018)
                t += rng.uniform(.43,1.73)

    def wagon(self):
        # Roulement du bogie, moteur étouffé, ventilation au plafond.
        self.texture(1, 44, 99, .67, .18, 1.13, .18)
        self.texture(2, 95, 268, .52, .29, .42, .147)
        self.texture(3, 203, 578, .282, .66, .55, .13)
        self.texture(4, 458, 1450, .161, .73, 2.1, .132)
        self.texture(5, 1275, 3310, .080, .79, .44, .114)
        self.texture(6, 2620, 4970, .034, .75, .86, .17)
        self.texture(7, 72, 79, .194, .25, 1.2, .128, -.24)
        self.tone(96.7, .132, 1.44, .115)
        self.tone(192.8, .074, 2.58, .102, -.14)
        self.tone(547.1, .033, 1.55, .065, .29)
        if not self.detail:
            return
        # Deux ou trois groupes de roulement. Leurs instants dépendent du
        # trajet, jamais d'un mot des protagonistes.
        t = self.rng.uniform(.17,.79)
        while t < self.duration:
            pan = self.rng.uniform(-.37,.34)
            for j in range(int(self.rng.integers(2,5))):
                level = self.rng.uniform(1.27,2.26) * (1.-.125*j)
                for dt, strength in [(0, 1), (self.rng.uniform(.055,.083),.65)]:
                    self.impact(t+dt, pan, [(69.,.76,.035),(121.,.43,.017),
                                            (239.,.37,.025), (922.,.16,.013), (1787.,.092,.009)],
                                level*strength,.38,88,455,.055,self.rng.uniform(.85,1.13),0,.97)
                t += self.rng.uniform(.19,.34)
            # Petit jeu d'une cloison à la fin de certains passages d'aiguille.
            if self.rng.random() < .6:
                self.impact(t-.16,pan*.62,[(437.,.438,.033),(664.,.27,.062),(1321.,.164,.027)],
                            .82,.25,272,2810,.024,self.rng.uniform(.87,1.09),.44,.53)
            t += self.rng.uniform(1.43,3.7)
        # Passage d’une autre rame derrière la vitre.
        self.rng = self.generator(1311)
        t = self.rng.uniform(3.3,7.3)
        while t < self.duration:
            dur = self.rng.uniform(1.54,2.62)
            T = _ticks(dur)
            wind = (self.dust(dur, 69,237)*.89+self.dust(dur,170,734)*.47
                    +self.dust(dur,525,1460)*.19+self.dust(dur,1220,3380)*.065)
            wind *= _swell(T,.25,dur-.85,.60)
            wind *= (1+.104*np.sin(T*PI2*7.263)+.067*np.sin(T*PI2*3.68))
            edge = np.sin(PI2*(404*T-31*T*T))*.061*_swell(T,.46,dur-1.34,.88)
            p = -.51-.29*np.sin(PI2*.5*T/dur)
            self.touch(t, wind+edge,1.09,p)
            t += self.rng.uniform(13.,26.)

    def cuisine(self):
        self.texture(11, 54, 152, .56, .28, 3.2, .079, .16)
        self.texture(12, 117, 493, .43, .63, 2.25, .12)
        self.texture(13, 280, 1272, .226, .72, 2.5, .097)
        self.texture(14, 944, 3142, .128, .77, 1.5, .11)
        self.texture(15, 2020, 4850, .048, .71, .8, .096)
        self.texture(16, 97,104, .322, .35, 1.8,.125)
        self.tone(99.7,.506,.56,.14,.27)
        self.tone(148.9,.21,.84,.15,.29)
        if not self.detail:
            return
        t = self.rng.uniform(.42,1.11)
        while t < self.duration:
            p = self.rng.uniform(-.76,-.36)
            cup_size = self.rng.uniform(.79,1.15)
            self.cup(t,p,6.86,.86,cup_size)
            self.china(t+self.rng.uniform(.145,.24),p,4.24,.72,cup_size*.97)
            if self.rng.random() < .7:
                self.china(t+.385,p,2.61,.72,cup_size*.955)
            t += self.rng.uniform(2.18,4.66)
            # Frottement sur le plan de travail et contact léger du couvercle.
            dur = self.rng.uniform(.19,.42)
            T = _ticks(dur)
            y = self.dust(dur, 185,1022)+self.dust(dur, 1400,3890)*.57
            self.touch(t,y*_swell(T,.027,dur-.135,.108),1.03,.47,.61)
            self.impact(t+dur,.53,[(163.,.6,.024),(533.,.4,.045),(1620.,.15,.039)],
                        4.35,.38,212,1569,.029,1.,.58)
            t += self.rng.uniform(4.37,8.24)

    def bureau(self):
        self.texture(21, 62,224,.72,.44,2.72,.094)
        self.texture(22, 159,555,.49,.60,3.05,.067)
        self.texture(23, 489,1618,.203,.55,2.02,.08)
        self.texture(24, 1140,3890,.096,.79,1.23,.11)
        self.texture(25, 162,186,.135,.23,2.44,.12,-.17)
        self.tone(101.8,.082,.55,.21)
        if not self.detail:
            return
        t = self.rng.uniform(.24,.87)
        while t < self.duration:
            p = self.rng.uniform(.28,.72)
            for j in range(int(self.rng.integers(6,18))):
                scale = self.rng.uniform(.87,1.10)
                for a,v in [(0.,1.),(.037,.53)]:
                    self.impact(t+a,p,[(292.,.56,.008),(668.,.32,.021),(1364.,.49,.011),
                                         (1911.,.41,.008),(2924.,.42,.011)],
                                self.rng.uniform(2.07,3.84)*v,.094,411,4450,.009,scale,.57,.77)
                t += self.rng.uniform(.07,.162)
                if self.rng.random()<.17:
                    t += self.rng.uniform(.14,.29)
            t += self.rng.uniform(1.38,2.77)
            d = self.rng.uniform(.32,.72)
            ts = _ticks(d)
            x = self.dust(d,273,974)+self.dust(d,1034,4260)*.71
            env = _swell(ts,.075,d-.277,.202)*(1+.5*np.sin(PI2*ts*4.3))
            self.touch(t, x*env,.822,-.53,.55)
            t += self.rng.uniform(2.4,6.1)


    def gare(self):
        # Hall vu depuis les portes menant au quai. Rumeur, souffle des freins
        # et roulettes de valise en mouvement vers le fond de la salle.
        self.texture(31, 47,174,.68,.31,2.48,.18)
        self.texture(32,112,469,.56,.52,1.91,.17)
        self.texture(33,397,1330,.248,.71,.66,.25)
        self.texture(34,1000,2900,.162,.73,1.61,.14)
        self.texture(35,2450,5480,.068,.78,1.21,.19)
        self.texture(36,167,184,.102,.44,1.55,.22,-.23)
        self.texture(37,360,450,.094,.70,1.02,.26,.15)
        if not self.detail:
            return
        self.murmur(9,.235)
        t = self.rng.uniform(.17,.684)
        while t < self.duration:
            d = self.rng.uniform(3.7,5.8)
            T = _ticks(d)
            p = -.83+1.64*T/d
            env = _swell(T,d*.38,d*.19,d*.43)
            y = (self.dust(d, 166,435)*.52+self.dust(d,429,934)*.31
                 +self.dust(d,1072,3235)*.117)
            y *= env*(1+.19*np.sin(PI2*T*18.7)+.204*np.sin(PI2*T*34.3))
            self.touch(t, y,1.71,p,1.35)
            tx = t+.06
            while tx < t+d-.06:
                ratio = (tx-t)/d
                level = math.sin(ratio*math.pi)**1.8*self.rng.uniform(1.44,2.91)
                q = -.82+1.66*ratio
                self.impact(tx,q,[(123.,.50,.033),(284.,.44,.017),(806.,.44,.036)],
                            level,.26,111,1230,.042,.96,1.51)
                self.impact(tx+.089,q,[(151.,.61,.021),(828.,.46,.028)],
                            level*.57,.25,217,940,.025,1.,1.25)
                tx += self.rng.uniform(.285,.462)
            t += self.rng.uniform(13.,26.)
        self.rng = self.generator(1353)
        t = self.rng.uniform(1.85,4.16)
        while t < self.duration:
            # Pas espacés sur la pierre, groupe lointain qui s'éloigne.
            pace = self.rng.uniform(.37,.56)
            pan = self.rng.uniform(-.74,-.31)
            for j in range(int(self.rng.integers(4,9))):
                p = pan + j*.087
                level = self.rng.uniform(1.18,2.08)*math.exp(-.104*j)
                speed = self.rng.uniform(.92,1.17)
                self.impact(t,p,[(153.,.59,.018),(449.,.53,.045),(967.,.28,.013),
                                 (1823.,.18,.027)],level,.24,135,1932,.035,speed,1.83)
                self.impact(t+.093,p,[(200.,.39,.018),(788.,.53,.022)],.63*level,.22,
                            317,2240,.02,speed,1.47)
                t += pace*self.rng.uniform(.94,1.06)
            t+=self.rng.uniform(7.36,13.71)
        self.rng = self.generator(1358)
        t = self.rng.uniform(4.5,5.91)
        while t < self.duration:
            d = self.rng.uniform(2.1,3.7)
            T = _ticks(d)
            sweep = np.sin(PI2*(733*T-23.3*T*T)+.31*np.sin(T*23.6))
            brakes = (self.dust(d, 414,1270)*.77+self.dust(d,1233,3407)*.76
                      +self.dust(d,2880,6480)*.43+sweep*.265)
            self.touch(t, brakes*_swell(T,.12,d*.22,d*.78-.12),.48,-.56,1.47)
            t += self.rng.uniform(12.7,25.)

    def cafe(self):
        self.texture(41,50,162,.328,.42,2.3,.135)
        self.texture(42,129,445,.357,.65,2.07,.18)
        self.texture(43,318,862,.23,.57,.53,.17)
        self.texture(44,670,1996,.205,.7,.89,.104)
        self.texture(45,1321,3894,.116,.74,1.61,.19)
        self.texture(46,2432,6188,.041,.66,.74,.226)
        # Bouillonnement de fond obtenu par filtres mobiles à faible bande.
        # Aucun fragment d’entretien, nom ou parole intelligible.
        for j,lo in enumerate((127,188,246,340,475,656)):
            self.texture(47+j,lo,lo*1.19,.151-.009*j,.6,.277+.029*j,.67,
                         .38 if j%2 else -.45)
        if not self.detail:
            return
        self.murmur(18,.648)
        t = self.rng.uniform(.325,1.04)
        while t < self.duration:
            p = self.rng.uniform(.33,.76)
            cups = self.rng.uniform(.83,1.18)
            for j in range(1+int(self.rng.integers(0,3))):
                self.china(t+.134*j,p,self.rng.uniform(1.72,2.66),.93,cups)
            self.cup(t+self.rng.uniform(.45,.94),p,self.rng.uniform(2.65,3.74),1.09,.93)
            t += self.rng.uniform(2.8,4.)
            d = self.rng.uniform(.85,1.71)
            T = _ticks(d)
            steam = (self.dust(d,192,834)*.66+self.dust(d,536,3420)*.67
                    +self.dust(d,2330,6250)*.52)
            steam *= 1.+.072*np.sin(PI2*29.1*T)
            self.touch(t,steam*_swell(T,.1,d-.39,.29),.58,-.54,.96)
            self.cup(t+d+.357,-.61,3.53,1.04,1.08)
            t += self.rng.uniform(2.34,7.1)


def background(name, n, sr, seed, *, gain, detail):
    if not n:
        return np.zeros((0,2),f32)
    b = _Bed(math.ceil(n*F/sr)+24, seed, detail)
    if name not in {"wagon", "gare", "cuisine", "cafe", "bureau"}:
        raise ValueError("Choisir une ambiance parmi les noms de décor prédéfinis.")
    getattr(b,name)()
    div = math.gcd(sr,F)
    y = resample_poly(b.bus, sr//div, F//div, axis=0)[:n].astype(f32, copy=False)
    y *= f32(gain)
    # Fondu de sécurité uniquement sur l’ambiance, sans toucher aux voix.
    k = min(n//2, round(.054*sr))
    if k:
        ramp = np.sin(np.linspace(0., np.pi/2., k, dtype=f32))**2
        y[:k] *= ramp[:,None]
        y[-k:] *= ramp[::-1,None]
    return y
