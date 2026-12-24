"""Rendu stéréo de dialogues mono en décor simplifié.

Les temps sont en secondes. Le son direct n'est jamais retardé. Signaux
float32 non limités. Le niveau final relève du monteur. Aucun appel réseau.
"""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
import math
import numpy as np
from scipy.signal import lfilter, oaconvolve, butter, sosfilt

if __package__:
    from ._ambiances import background
else:
    from _ambiances import background


__all__ = ["render", "stems", "ambience", "rooms", "Room"]
_F = np.float32
_C = 343.0


@dataclass(frozen=True)
class Room:
    """Décor hypothétique, repère X vers la droite, Y vers l’avant, Z vertical."""
    name: str
    size: tuple
    listener: tuple
    faces: tuple       # −X, +X, −Y, +Y, sol, plafond
    decay: tuple       # T60 cible grave, médium, aigu en secondes
    predelay: float
    reflection: float  # gain artistique des sources images
    tail_db: float
    bed_rms_db: float
    code: int


# Coefficients de pression simplifiés par bande. Réglages d’écoute,
# sans prétention à représenter l'absorption mesurée d’un bâtiment.
_MAT = {
    "tissu":    (.56, .29, .15),
    "sieges":   (.51, .25, .17),
    "vitre":    (.71, .83, .71),
    "panneau":  (.72, .61, .48),
    "feutre":   (.62, .38, .22),
    "bois":     (.80, .70, .54),
    "pierre":   (.88, .86, .78),
    "faience":  (.83, .91, .78),
    "platre":   (.78, .72, .62),
    "meubles":  (.63, .45, .26),
    "rayons":   (.62, .43, .29),
    "toit":     (.67, .55, .38),
    "quai":     (.76, .66, .39),
    "sol":      (.88, .83, .78),
    "sortie":   (.15, .10, .05),
}
rooms = {
    "wagon": Room(
        "wagon", (2.88, 17.8, 2.30), (1.04, 6.3, 1.28),
        ("vitre", "panneau", "sieges", "sieges", "feutre", "panneau"),
        (.39, .272, .181), .014, .58, -17.15, -39.0, 104),
    "cuisine": Room(
        "cuisine", (3.71, 4.52, 2.58), (2.15, 1.12, 1.46),
        ("meubles", "faience", "sortie", "platre", "bois", "platre"),
        (.533, .413, .307), .019, .60, -14.6, -46.0, 209),
    "gare": Room(
        "gare", (34., 68., 12.65), (9.8, 14.2, 1.61),
        ("pierre", "quai", "vitre", "sortie", "sol", "toit"),
        (2.07, 1.67, 1.06), .034, .91, -9.6, -42.5, 317),
    "bureau": Room(
        "bureau", (6.6, 7.9, 2.81), (2.9, 2.1, 1.45),
        ("rayons", "vitre", "platre", "meubles", "tissu", "feutre"),
        (.49, .35, .20), .021, .55, -20.3, -45.7, 420),
    "cafe": Room(
        "cafe", (8.52, 12.20, 3.6), (5.13, 3.4, 1.23),
        ("bois", "vitre", "panneau", "meubles", "bois", "platre"),
        (.96, .738, .522), .023, .715, -12.0, -42.6, 537),
}
_alias = {"hall": "gare", "station": "gare", "kitchen": "cuisine",
          "tgv": "wagon", "train": "wagon", "office": "bureau",
          "café": "cafe", "dry": "sec", "studio": "sec", "film": "sec"}
_default_pos = {"I": (.13, .88), "L": (-.21, .97), "M": (.25, 1.31),
                "INES": (.13, .88), "INÈS": (.13, .88),
                "LÉO": (-.21, .97), "LEO": (-.21, .97), "MAMIE": (.25, 1.31)}


def _get_room(scene):
    if isinstance(scene, Room):
        return scene
    key = str(scene).lower().strip()
    key = _alias.get(key, key)
    if key == "sec":
        return None
    if key not in rooms:
        raise ValueError(f"Décor inconnu {scene!r}. Choisir parmi {', '.join(rooms)}, sec.")
    return rooms[key]


def _db(g):
    return _F(10.0 ** (g / 20.0))


def _length(d, sr):
    if not isinstance(sr, (int, np.integer)) or not 16000 <= sr <= 96000:
        raise ValueError("Fréquence entière attendue entre 16 et 96 kHz.")
    if not math.isfinite(d) or d < 0.:
        raise ValueError("Durée incorrecte.")
    return int(round(d * sr))


def _number(x, label, lo=-1e6, hi=1e6):
    x = float(x)
    if not lo <= x <= hi:
        raise ValueError(f"{label} hors plage [{lo}, {hi}].")
    return x


def _stereo(p):
    return np.sqrt(np.stack((1.-p, 1.+p), axis=-1))


def _cutoff(x, freq, sr, zi):
    # Filtre bilinéaire à un pôle. Les bandes se recomposent échantillon par échantillon.
    f = math.tan(math.pi * freq/sr)
    g = f / (1.+f)
    return lfilter(np.array((g, g), _F), np.array((1., (f-1.)/(f+1.)), _F), x, zi=zi)


def _split(x, sr):
    # Borner la mémoire même lors d'une narration continue.
    step = 2*sr
    i = np.empty_like(x)
    j = np.empty_like(x)
    za, zb = np.zeros(1, _F), np.zeros(1, _F)
    for p in range(0, len(x), step):
        z = slice(p, p+step)
        a, za = _cutoff(x[z], 690, sr, za)
        b, zb = _cutoff(x[z], 3020, sr, zb)
        i[z], j[z] = a, b
    return i, j-i, x-j


def _add(dest, start, src):
    i, j = max(0, -start), min(len(src), len(dest)-start)
    if j > i:
        dest[start+i:start+j] += src[i:j]


def _pose(event, room, ear, yaw):
    """Positions de jeu et trajectoires en espace scène."""
    p, d = _default_pos.get(str(event["speaker"]).upper(), (0., 1.))
    if event.get("whisper", False):
        d *= .76
    attrs = ("pan", "distance", "angle", "occlusion", "height")
    limits = [(-1., 1.), (.12, 60.), (-720., 720.), (0., 1.), (.1, room.size[2]-.08)]
    init = np.array([event.get(k, default) for k, default in zip(attrs, (p, d, 0., 0., ear[2]))], float)

    # xyz et end_xyz en mètres permettent un import depuis un plan 3D déjà positionné.
    if "xyz" in event:
        def spatial(xyz, pose):
            xyz = np.asarray(xyz, float)
            if xyz.shape != (3,) or np.min(xyz) < .06 or np.any(xyz > np.array(room.size)-.06):
                raise ValueError("Les coordonnées xyz doivent être à l'intérieur de la salle.")
            delta = xyz - ear
            azimuth = math.atan2(delta[0], delta[1]) - yaw
            if math.cos(azimuth) < -.02:
                raise ValueError("Les sources xyz doivent être devant le micro virtuel.")
            pose[0] = np.clip(math.sin(azimuth), -1., 1.)
            pose[1] = np.linalg.norm(delta)
            pose[-1] = xyz[2]
        spatial(event["xyz"], init)
    end = np.array([event.get("end_"+k, v) for k, v in zip(attrs, init)], float)
    if "end_xyz" in event:
        spatial(event["end_xyz"], end)
    anchors = [(0., init)]
    for row in event.get("motion", ()):
        t = _number(row["u"], "u", 0., 1.)
        if not anchors[-1][0] < t < 1.:
            raise ValueError("Les clés u de motion doivent être croissantes dans ]0,1[.")
        state = np.array([row.get(k, v) for k, v in zip(attrs, anchors[-1][1])], float)
        if "xyz" in row:
            spatial(row["xyz"], state)
        anchors.append((t, state))
    anchors.append((1., end))
    for _, anchor in anchors:
        for key, val, (a, b) in zip(attrs, anchor, limits):
            _number(val, key, a, b)
    if len(anchors) == 2 and np.array_equal(init, end):
        return [(0., init)]
    return anchors


def _images(room, source, listener, right, forward, angle, sr):
    """Réflexions spéculaires. Délais exprimés par rapport au son direct."""
    size = np.asarray(room.size)
    ray = listener - source
    direct_dist = np.linalg.norm(ray)
    toward = ray / max(direct_dist, .001)
    c, s = math.cos(angle), math.sin(angle)
    # Une orientation positive tourne vers +X lorsque la bouche est de face.
    facing = np.array((c*toward[0]-s*toward[1], s*toward[0]+c*toward[1], toward[2]))
    indices, signs, albedo = _walls(room)
    reflected = indices*size + ((size/2.) + signs*(source - size/2.))
    vec = reflected-listener
    dist = np.linalg.norm(vec, axis=1)
    dt = (dist-direct_dist) / _C
    good = (dt > .00012) & (dt < (.133 if room.name == "gare" else .068))
    dist, dt = dist[good], dt[good]
    if not len(dt):
        return np.zeros((1, 2, 3), _F)
    arrival = vec[good] / dist[:, None]
    depart = -arrival * signs[good]
    radiance = _radiation(np.sum(depart*facing, axis=1))
    # Les retours arrière sont atténués au micro. La stéréo s’ouvre sur les touches latérales.
    mic = .78+.22*(arrival @ forward)
    pan = arrival @ right
    gains = radiance * albedo[good] * ((mic*room.reflection)/np.maximum(dist, .75))[:, None]
    gains *= np.exp(-np.outer(dist, (.0004, .003, .012)))
    gains = gains[:, None, :] * _stereo(.86*pan)[:, :, None]
    offsets = sr * (dt[:, None]+np.outer(pan, (.076/_C, -.076/_C)))
    offsets = np.maximum(1.0, offsets)
    return _taps(gains, offsets)


@lru_cache(maxsize=12)
def _walls(room):
    order = 2 if room.name == 'gare' else 3
    grid = np.asarray([p for p in product(range(-order, order+1), repeat=3)
                       if 1 <= sum(abs(x) for x in p) <= order], int)
    signs = 1 - 2*(grid % 2)
    albedo = np.ones((len(grid), 3))
    for axis in range(3):
        for plus in (0, 1):
            k = grid[:, axis] * (2*plus-1)
            hops = (np.abs(k)+(k>0))//2
            albedo *= np.power(_MAT[room.faces[2*axis+plus]], hops[:, None])
    # Les surfaces meublées diffusent une part croissante de chaque nouveau rebond.
    albedo *= np.power((.84, .74, .62), np.sum(abs(grid), axis=1)[:, None]-1)
    return grid, signs, albedo


def _taps(gains, offsets):
    """Interpolation de Lagrange cubique des retours fractionnaires."""
    k = offsets.astype(np.int64)
    f = offsets-k
    taps = np.zeros((int(k.max())+3, 2, 3), _F)
    weights = (-f*(f-1)*(f-2)/6, (f+1)*(f-1)*(f-2)/2,
               -(f+1)*f*(f-2)/2, (f+1)*f*(f-1)/6)
    for i, w in enumerate(weights):
        for ear in [0, 1]:
            np.add.at(taps[:, ear], k[:, ear]-1+i, gains[:, ear]*w[:, ear, None])
    return taps


def _radiation(cosine):
    behind = np.expand_dims(np.maximum(0., .5-.5*cosine), -1)
    return np.exp(-behind*np.array([.085, .627, 1.42]))


def _snapshot(state, room, ear, yaw, sr, whisper, natural_gain):
    pan, d, angle, occ, h = state
    right = np.array((math.cos(yaw), -math.sin(yaw), 0.))
    forward = np.array((math.sin(yaw), math.cos(yaw), 0.))
    planar = math.sqrt(max(.0036, d*d-(h-ear[2])**2))
    shift = planar * (right*pan + forward*math.sqrt(max(0., 1.-pan*pan)))
    shift[2] = h-ear[2]
    # Pour une source hors champ, limiter sa projection au mur, en gardant
    # la distance artistique demandée pour le niveau du son direct.
    borders = np.where(shift >= 0., np.asarray(room.size)-.055-ear, ear-.055)
    limit = min(1., np.min(borders/np.maximum(.001, abs(shift))))
    xyz = ear + shift*limit
    ang = math.radians(angle)
    tilt = _radiation(math.cos(ang))
    tilt *= np.exp(-occ*np.array((.36, .93, 2.15)))
    tilt *= np.exp(np.clip(.84-d, 0., .41)*np.array((.42, .07, -.08)))
    tilt *= np.exp(-max(d-.5, 0.)*np.array((.0001, .009, .029)))
    # Resserrement des graves pour protéger le centre en mono.
    atten = _db(np.clip(-8.9*math.log10(d), -15.0, 3.7))
    direct = _stereo(pan*np.array((.63, .93, 1.))).T * tilt[None, :] * atten
    reverb = _images(room, xyz, ear, right, forward, ang, sr)
    reverb *= np.exp(-occ*np.array((.13, .24, .43)))
    airy = .76 if whisper else 1.
    reverb *= airy
    # Départ diffus. La main filtre surtout le son direct, les réflexions restent présentes.
    send = _db(room.tail_db) * _stereo(.16*pan) * airy
    send *= np.exp(-.17*occ) * np.clip((d+.14)**(-.155), .65, 1.15)
    return direct.astype(_F)*natural_gain, reverb*natural_gain, send.astype(_F)*natural_gain


@lru_cache(maxsize=8)
def _tail(room, sr, seed):
    """Réponse diffuse du même décor pour tous les intervenants."""
    rng = np.random.default_rng((seed + room.code*917 + 13) % (1<<63))
    length = round((max(room.decay)*1.085)*sr)
    t = np.arange(length, dtype=_F)/sr
    fade_in = np.sin(np.minimum(np.pi/2., t*(np.pi/2.)/(room.predelay*.94)))**2
    fade_out = np.clip((t[-1]-t)*110., 0., 1.)
    h = np.zeros((length, 2), _F)
    # Champs aléatoires indépendants et filtres plus raides que pour le son direct.
    # Le déclin lent des graves ne doit pas réapparaître dans l'aigu.
    boundaries = [58., 585., 2490., min(.46*sr,13500.)]
    for b in range(3):
        src = rng.standard_normal((length, 3), dtype=_F)
        sos = butter(4, boundaries[b:b+2], fs=sr, btype='bandpass', output='sos')
        band = sosfilt(sos.astype(_F), src, axis=0)
        # Même enveloppe aux deux oreilles, part commune plus marquée dans le grave.
        corr = (.61, .29, .17)[b]
        x = band[:, 1:]*_F(math.sqrt(1.-corr))+band[:, :1]*_F(math.sqrt(corr))
        env = np.exp(-6.907755*t/room.decay[b])*fade_in*fade_out
        env *= _F((1.00, .88, .61)[b]/np.linalg.norm(env))
        h += x*env[:, None]
    # Mise à niveau sur une référence rose, indépendante du contenu et de la durée.
    f = np.fft.rfftfreq(length, 1./sr)
    w = np.where((f>96.) & (f<7600.), 1./np.maximum(f, 1.)**1.2, 0.)
    energy = np.abs(np.fft.rfft(h, axis=0))**2
    h /= np.sqrt(np.average(energy, weights=w, axis=0)).astype(_F)
    h.flags.writeable = False
    return h


def _late_into(bus, room, sr, seed, gain):
    ir = _tail(room, sr, seed)
    pre = round(sr*room.predelay)
    if len(bus) <= pre:
        bus.fill(0)
        return
    # Convolution par blocs. L'état n'est jamais vidé entre deux répliques.
    for ch in (0, 1):
        x = bus[:, ch].copy()
        y = bus[:, ch]
        y.fill(0)
        for lo in range(0, len(x)-pre, sr*3):
            block = x[lo:lo+sr*3]
            if np.any(block):
                z = oaconvolve(block, ir[:, ch])
                _add(y, lo+pre, z*gain)


def _weights(anchors, n):
    """Enveloppes complémentaires dans le temps d'émission."""
    if len(anchors) == 1:
        yield 0, n, 1., anchors[0][1]
        return
    times = [round(u*n) for u, _ in anchors]
    for i, (u, pose) in enumerate(anchors):
        lo = times[max(i-1, 0)]
        p = times[i]
        hi = times[min(i+1, len(anchors)-1)]
        if hi <= lo:
            continue
        w = np.empty(hi-lo, _F)
        if p > lo:
            w[:p-lo] = .5-.5*np.cos(np.arange(p-lo, dtype=_F)*(np.pi/(p-lo)))
        if hi > p:
            w[p-lo:] = .5+.5*np.cos(np.arange(hi-p, dtype=_F)*(np.pi/(hi-p)))
        yield lo, hi, w, pose


def _interpolate(anchors):
    if len(anchors) == 1:
        return anchors
    result = []
    for (t, a), (u, b) in zip(anchors, anchors[1:]):
        delta = b-a
        delta[2] = (delta[2]+180.)%360.-180.
        steps = min(8, max(1, math.ceil(np.max(abs(delta)/(.38, .56, 68., .66, .41)))))
        for j in range(steps):
            result.append((t+(u-t)*j/steps, a+delta*(j/steps)))
    result.append(anchors[-1])
    return result


def _route(event, tracks, room, ear, yaw, sr, early_gain, late_gain):
    start = round(_number(event["start"], "start", 0.)*sr)
    p = event["speaker"]
    x = np.asarray(event["audio"])
    if x.ndim == 2 and x.shape[1] == 1:
        x = x[:, 0]
    if x.ndim != 1 or x.dtype.kind not in 'f':
        raise ValueError(f"{p} attend une voix mono en virgule flottante.")
    if not np.isfinite(x).all():
        raise ValueError(f"La piste de {p} contient une valeur non finie.")
    gx = _db(_number(event.get("gain_db", 0.), "gain_db", -120., 36.))
    stop = min(len(tracks["direct"]), start+len(x))
    if stop <= start:
        return
    if room is None:
        tracks["direct"][start:stop] += np.asarray(x[:stop-start], _F)[:, None]*gx
        return
    anchors = _interpolate(_pose(event, room, ear, yaw))
    whisper = bool(event.get("whisper", False))
    base = np.asarray(x[:stop-start], _F)
    bands = _split(base, sr)
    for low, high, w, state in _weights(anchors, len(x)):
        high = min(high, stop-start)
        if high <= low:
            break
        if isinstance(w, np.ndarray):
            w = w[:high-low]
        dry, h, wet = _snapshot(state, room, ear, yaw, sr, whisper, gx)
        for p0 in range(low, high, sr*2):
            p1 = min(p0+sr*2, high)
            i, j = start+p0, start+p1
            ww = w[p0-low:p1-low] if isinstance(w, np.ndarray) else w
            if late_gain:
                tracks["late"][i:j] += (base[p0:p1]*ww)[:, None]*wet[None, :]
            for b, band in enumerate(bands):
                part = band[p0:p1]*ww
                tracks["direct"][i:j] += part[:, None]*dry[:, b]
                if early_gain:
                    z = oaconvolve(part[:, None], h[:, :, b], axes=0)
                    _add(tracks["early"], i, z*early_gain)


def ambience(duration, scene, sr=48000, *, seed=14, ambience_db=0., detail_db=0.):
    """Ambiance continue, même grille, aucune dépendance au contenu des voix."""
    n = _length(duration, sr)
    room = _get_room(scene)
    if room is None or n == 0 or ambience_db == -math.inf:
        return np.zeros((n, 2), _F)
    detail = 0. if detail_db == -math.inf else _db(_number(detail_db, "detail_db", -120., 36.))
    gain = _db(room.bed_rms_db + _number(ambience_db, "ambience_db", -120., 36.))
    return background(room.name, n, int(sr), (int(seed)+room.code*13) % (1<<63),
                      gain=gain, detail=detail)


def stems(events, duration, scene, sr=48000, *, seed=14, listener=None, yaw=0.,
          ambience_db=0., detail_db=0., early_db=0., late_db=0.):
    """Pistes séparées direct, early, late et ambience. Somme sans limitation.

    Chaque événement contient audio (mono float), start (s) et speaker (texte).
    Options pan (−1 gauche, +1 droite), distance (m), angle (°), occlusion (0 à 1),
    height (m), whisper (bool), gain_db. Préfixer par end_ pour le point d'arrivée.
    Les données « motion » sont des clés relatives u entre zéro et un.
    """
    n = _length(duration, sr)
    room = _get_room(scene)
    tracks = {k:np.zeros((n, 2), _F) for k in ("direct", "early", "late")}
    ear = None
    if room is not None:
        ear = np.asarray(room.listener if listener is None else listener, float)
        if (ear.shape != (3,) or not np.isfinite(ear).all()
            or np.min(ear)<.08 or np.any(ear > np.asarray(room.size)-.08)):
            raise ValueError("La position listener doit être dans le décor à 8 cm des parois.")
    yaw = math.radians(_number(yaw, "yaw"))
    early_gain = 0. if early_db == -math.inf else _db(_number(early_db, "early_db", -120., 36.))
    late_gain = 0. if late_db == -math.inf else _db(_number(late_db, "late_db", -120., 36.))
    for e in events:
        _route(e, tracks, room, ear, yaw, sr, early_gain, late_gain)
    if room is not None and late_gain and np.any(tracks["late"]):
        _late_into(tracks["late"], room, sr, int(seed), late_gain)
    tracks["ambience"] = ambience(duration, scene, sr, seed=seed,
                                  ambience_db=ambience_db, detail_db=detail_db)
    return tracks


def render(events, duration, scene, sr=48000, **options):
    """Mix float32 (arrondi de durée × fréquence, 2), sans gain final automatique."""
    tracks = stems(events, duration, scene, sr, **options)
    y = tracks.pop("direct")
    for x in tracks.values():
        y += x
    return y
