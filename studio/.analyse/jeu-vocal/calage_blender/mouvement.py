"""Calage à fréquence libre sur les temps de la prise et le canal de voix seul."""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
import soundfile as sf

from .francais import Anchor, OPENING, VOWELS, atlas_index

# Le solveur travaille en secondes, avec des pénalités calibrées à 30 i/s pour
# garder le même type de jeu que l’épisode 14. Aucune cascade de conversions.
REST = 'x'
CLOSURE = 'b'
_EPS = 1e-8


def first_frame(t, fps):
    return math.floor(t * fps + _EPS)


def after_frame(t, fps):
    return math.ceil(t * fps - _EPS)


def interval(start, end, fps, frames):
    a = min(frames - 1, max(0, first_frame(start, fps)))
    z = min(frames, max(a + 1, after_frame(end, fps)))
    return a, z


def _runs(mask):
    """Intervalles [a,z) d’un tableau booléen, avec les bords de ligne."""
    positions = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return list(zip(positions[::2], positions[1::2]))


def _wav_energy(path, dry_start, edges, start, end):
    """RMS par fenêtre d’image, en incluant le silence des fractions hors prise."""
    with sf.SoundFile(path, 'r') as wav:
        rate = wav.samplerate
        # Conversion directe des seules bornes de fenêtre. Pas d’erreur cumulative,
        # y compris si la prise est à 24 kHz et le mix à 48 kHz.
        bounds = np.rint((edges - dry_start) * rate).astype(np.int64)
        nt = np.maximum(1, np.diff(bounds))
        lo = max(0, round((start-dry_start)*rate))
        hi = min(len(wav), round((end-dry_start)*rate))
        if hi <= lo:
            raise ValueError("aucun échantillon dans la réplique")
        clip = np.clip(bounds, lo, hi)
        power = np.zeros(len(edges)-1)
        j = 0
        # Tranches de 192 000 échantillons au plus pour une piste mono.
        step = max(4096, 192000 // wav.channels)
        while j < len(power):
            k = min(len(power), max(j+1, int(np.searchsorted(
                clip, clip[j] + step, side='right')) - 1))
            if clip[k] > clip[j]:
                wav.seek(int(clip[j]))
                block = wav.read(int(clip[k] - clip[j]), dtype='float32', always_2d=True)
                if not np.isfinite(block).all():
                    raise ValueError("échantillons non finis")
                sq = np.mean(np.square(block, dtype=np.float64), axis=1)
                sums = np.r_[0., np.cumsum(sq, dtype=np.float64)]
                power[j:k] = np.diff(sums[clip[j:k+1] - clip[j]])
            j = k
        rms = np.sqrt(np.maximum(power, 0.) / nt)
        return rms, wav.channels


def _energy(line, edges, paused, notes):
    if line.dry is not None:
        try:
            rms, channels = _wav_energy(line.dry, line.dry_start, edges, line.start, line.end)
            if channels != 1:
                notes.append("WAV multicanal, moyenne des énergies des canaux")
            if not np.any(rms > 1e-6):
                notes.append("prise silencieuse, bouche au repos")
            return rms, 'wav'
        except (OSError, RuntimeError, ValueError) as err:
            notes.append(f"énergie estimée, lecture impossible de {line.dry.name} ({type(err).__name__})")
    # Ne génère aucun faux contour syllabique. Une valeur fixe permet de relire
    # le champ rms dans le moteur historique, et la provenance est explicite.
    return np.where(paused, 0., .08), 'estimated'


def _yield_chunks(begin, end, clock, tags, fps):
    """Partitionne les prises inhabituellement longues dans les plus grands interstices."""
    lo, hi = int(begin), int(end)
    j = 0
    while hi - lo > math.ceil(12*fps):
        first = lo + math.ceil(7*fps)
        last = min(hi - 1, lo + math.ceil(11*fps))
        candidates = np.arange(first, last+1)
        if tags[j:]:
            times = np.array([tag.time for tag in tags[j:]])
            k = np.searchsorted(times, clock[candidates])
            padded = np.r_[-np.inf, times, np.inf]
            margin = np.minimum(clock[candidates]-padded[k], padded[k+1]-clock[candidates])
            stop = int(candidates[np.argmax(margin)])
        else:
            stop = last
        split = j
        mid = .5 * (clock[stop-1]+clock[stop])
        while split < len(tags) and tags[split].time < mid:
            split += 1
        yield lo, stop, tags[j:split]
        lo, j = stop, split
    yield lo, hi, tags[j:]


def _assign(tags, clock, paused, fps):
    """Un repère proche du début d’une pause reste sur le dernier cadre articulable."""
    pieces = _runs(~paused)
    owners = np.full(len(clock), -1, dtype=np.int32)
    groups = [[] for _ in pieces]
    for j, (lo, hi) in enumerate(pieces):
        owners[lo:hi] = j
    usable = np.flatnonzero(~paused)
    usable_clock = clock[usable]
    dropped = []
    for tag in tags:
        if usable.size:
            n = int(np.searchsorted(usable_clock, tag.time))
            matches = usable[max(0, n-1):n+1]
            ix = min(matches, key=lambda p: abs(clock[p] - tag.time))
            if abs(clock[ix]-tag.time) <= max(.085, .75/fps):
                groups[int(owners[ix])].append(tag)
                continue
        dropped.append(tag)
    return [(a, z, tags) for (a, z), tags in zip(pieces, groups)], dropped


def _anticipation(tag):
    if hasattr(tag, 'lead'):
        return tag.lead
    if tag.pose == CLOSURE and tag.letter != 'm':
        return .027
    return .017 if tag.pose in 'bsfj' else .013


def _targets(tags, clock, env):
    centers = []
    for tag in tags:
        target = tag.time - _anticipation(tag)
        plosive = tag.pose == CLOSURE and tag.letter != 'm'
        if plosive or tag.pose in VOWELS:
            # P/B se ferment avant le relâchement, une voyelle cherche le noyau
            # d’énergie. Limiter la recherche à son voisinage immédiat.
            a, z = np.searchsorted(clock, [target-.052, target+.052])
            if z > a:
                d2 = (30 * (clock[a:z]-target)) ** 2
                if plosive:
                    best = a + np.argmin(env[a:z] + .135*d2)
                else:
                    best = a + np.argmax(env[a:z] - .110*d2)
                target = .40 * target + .60 * clock[best]
        centers.append(float(np.clip(target, clock[0], clock[-1])))
    return np.maximum.accumulate(centers)


def _fill_gaps(tags, clock, rms):
    """Ajoute une unique posture de souffle dans les longues zones sans graphème."""
    out = []
    prev = clock[0]
    for tag in [*tags, None]:
        t = tag.time if tag else clock[-1]
        if t-prev >= .195:
            lo, hi = np.searchsorted(clock, [prev+.032, t-.02])
            quiet = np.flatnonzero(rms[lo:hi] < .024)
            if len(quiet) >= 2 or t-prev >= .32:
                center = float(clock[lo+int(np.median(quiet))]) if len(quiet) else .5*(prev+t)
                out.append(Anchor('h', center, '', ''))
        if tag:
            out.append(tag)
        prev = t
    return out


def _cost(tag, center, clock, env):
    """Coût par image et coût d’omission. Priorité aux fermetures visibles."""
    d = np.abs(clock-center)*30
    p = tag.pose
    if p in VOWELS:
        values = .13*d + .093*np.minimum(d, 5)**1.9 + .62*np.maximum(.5-env, 0.) - .091*env
        skip = 3.2 if p in 'aoeu' else 2.5
    elif p == 'h':
        values = .057*d + .03*np.minimum(d, 6)**1.82 + 3.*env
        skip = .35
    elif p == CLOSURE:
        intensity = .70 if tag.letter == 'm' else 2.1
        values = .24*d + .31*np.minimum(d, 7)**1.85 + intensity*np.maximum(env-.45, 0.)
        skip = 21.
    else:
        values = .174*d + .112*np.minimum(d, 5)**1.88 + .19*env
        skip = 1.5 if p in 'fj' else 1.2 if p in 'sl' else .77
    return values, skip


def _viterbi(tags, centers, clock, env, fps, english=False):
    """Durée libre par pose, par défaut au moins ~65 ms, dérogation sur débit vif.

    Le coût cumulé minimal permet la recherche en O(poses × images) pour une
    cadence donnée. Reste en mémoire une seule rangée de coûts et les prédécesseurs.
    """
    n = len(clock)
    min_run = max(1, min(n, round(fps/15)))
    # À 24 i/s, la quantification peut transformer une articulation en série
    # de poses d’une seule image. Favoriser les appuis de deux images, sans
    # étirer les voyelles ni remapper après coup les fermetures brèves.
    hold = min(1., max(0., (30.-fps)/6.))
    grid = np.arange(n+1)
    previous = np.full(n+1, np.inf)
    previous[0] = 0.
    pred = np.empty((len(tags), n+1), dtype=np.int32)
    for j, tag in enumerate(tags):
        # An English syllable ending in a sustained /m/ holds its closure.
        # Charging an ever increasing distance for the end of the nasal
        # makes the previous open vowel win until the very last frame.
        # Keep the onset cost. Pauses and quiet tails still return to rest.
        hold_nasal = (english and j == len(tags)-1 and tag.pose == CLOSURE
                      and tag.letter == 'm')
        points = np.minimum(clock, centers[j]+.070) if hold_nasal else clock
        cost, skip = _cost(tag, centers[j], points, env)
        if english and tag.pose == 'f':
            skip = 2.1  # Keep visible lip-to-teeth contacts in fast speech.
        if (english and 0 < j < len(tags)-2 and tag.pose in VOWELS
                and tags[j+1].pose == 'f' and tags[j+2].pose == CLOSURE
                and (centers[j+2]-centers[j-1])*fps < 5.3):
            # In a compressed vowel → V/F → P/B/M cluster, let the preceding
            # vowel yield before introducing two isolated single-frame poses.
            skip = min(skip, .7)
        if j and tags[j-1].pose == tag.pose:
            skip *= .08
        prefix = np.r_[0., np.cumsum(cost * (30./fps))]
        row = previous + skip
        pred[j] = grid
        penalty = 1.1 if tag.pose == CLOSURE else .86 if tag.pose in VOWELS else .78
        penalty *= 1. + hold * (.70 if tag.pose == CLOSURE else .90 if tag.pose in 'dlr' else .30)
        for width in range(1, min_run):
            cand = previous[:-width] + prefix[width:] - prefix[:-width]
            cand += penalty * 2 * (min_run-width) / min_run
            mask = cand < row[width:]
            row[width:][mask] = cand[mask]
            pred[j, width:][mask] = grid[:-width][mask]
        left = previous-prefix
        best = np.minimum.accumulate(left)
        owner = np.maximum.accumulate(np.where(left == best, grid, 0))
        longer = prefix[min_run:] + best[:-min_run]
        update = longer < row[min_run:]
        row[min_run:][update] = longer[update]
        pred[j, min_run:][update] = owner[:-min_run][update]
        previous = row
    path = np.empty(n, dtype=np.int32)
    end = n
    for j in range(len(tags)-1, -1, -1):
        start = int(pred[j, end])
        path[start:end] = j
        end = start
    if end:
        raise RuntimeError("impossible de retrouver la suite de visèmes")
    return path

def _realize(tags, clock, rms, fps, estimated, english=False):
    """Retourne un symbole par image. Les pauses explicites sont hors de ce bloc."""
    n = len(clock)
    if not np.any(rms > 1e-6):
        return np.full(n, REST)
    if not tags:
        if estimated:
            return np.full(n, REST)
        return np.where(rms <= .0045, REST, np.where(rms >= .054, 'e', 'h'))
    tags = _fill_gaps(tags, clock, rms)
    env = np.minimum(1.3, np.sqrt(rms/max(.019, np.percentile(rms, 89))))
    centers = _targets(tags, clock, env)
    path = _viterbi(tags, centers, clock, env, fps, english)
    codes = np.asarray([ref.pose for ref in tags])[path]
    dist = np.abs(clock-centers[path])
    # Weak labiodentals may precede the normal speech gate. Preserve only
    # acoustically present frames already assigned to an English fricative.
    soft = (english & np.isin(codes, ['f', 's', 'j']) & (dist <= .080) & (rms >= .0005))
    for lo, hi in _runs((rms < .0045) & ~soft):
        if hi-lo >= .090*fps or lo == 0 or hi == n:
            idx = np.arange(lo, hi)
            hold = (codes[idx] == CLOSURE) & (dist[idx] <= max(.056, .65/fps))
            codes[idx[~hold]] = REST
    for lo, hi in _runs(rms < .021):
        if hi-lo >= .130*fps or ((lo == 0 or hi == n) and hi-lo >= .060*fps):
            idx = np.arange(lo, hi)
            codes[idx[(dist[idx] >= .11) & (codes[idx] != REST)]] = 'h'
            codes[idx[(dist[idx] >= .087) & (rms[idx] < .007)]] = REST
    # Un /m/ soutenu peut se prolonger. Un /p/ ne doit pas fermer la voyelle qui suit.
    for lo, hi in _runs(codes == CLOSURE):
        if hi - lo < .135*fps:
            # A short stop shifted far into a trailing vowel can reappear
            # as a second closure when the real stop is restored below.
            if english and np.min(dist[lo:hi]) > max(.060, 1.3/fps):
                codes[lo:hi] = np.where(rms[lo:hi] >= .0045, 'h', REST)
            continue
        for k in range(lo, hi):
            if dist[k] > .060 and rms[k] > .025 and tags[path[k]].letter != 'm':
                j = lo-1 if clock[k] < centers[path[k]] else hi
                codes[k] = codes[j] if 0 <= j < n and codes[j] != REST else 'h'
    # Une fermeture effacée par un débit très rapide peut tenir sur une image.
    # Ne jamais déplacer une syllabe dans la réplique voisine pour la restaurer.
    for tag, target in zip(tags, centers):
        if tag.pose != CLOSURE:
            continue
        near = np.abs(clock-target)
        if np.any((codes == CLOSURE) & (near <= max(.048, 1./fps))):
            continue
        k = int(near.argmin())
        codes[k] = CLOSURE
    # Éviter les flashs d’une seule image au milieu d’une pose tenue.
    for k in range(1, n-1):
        if (codes[k-1] == codes[k+1] and codes[k-1] != CLOSURE
                and codes[k] in 'xh' and rms[k] > .0045):
            codes[k] = codes[k-1]
    return codes


def apertures(ph, rms, fps):
    """Ouverture interpolée comme dans lipShape, échantillonnée à la cadence cible."""
    grid = np.arange(len(ph))
    nominal = np.array([OPENING[c] for c in ph], dtype=float)
    smoothed = np.zeros(len(ph))
    support = np.arange(-1, len(ph)+1)
    padded = np.r_[0., nominal, 0.]
    for delta, weight in enumerate((.04, .16, .61, .15, .04), -2):
        smoothed += weight * np.interp(grid + delta * (fps/30), support, padded, left=0., right=0.)
    amp = np.clip(smoothed * (.86 + .19*np.clip(np.asarray(rms)*9, 0., 1.)), 0., 1.07)
    amp *= np.where(np.asarray(list(ph)) == 'a', 1.05, 1.)
    amp[nominal == 0.] = 0.
    return amp


def _closures(tags, omitted, ph, clock, a, fps):
    """Contrôle interne par rapport aux ancres CTC, sans vérité terrain vidéo."""
    poses = np.flatnonzero(ph == CLOSURE)
    result = []
    for tag in tags:
        if tag.pose != CLOSURE:
            continue
        target = tag.time - _anticipation(tag)
        entry = dict(word=tag.word, letter=tag.letter, ctc=round(tag.time, 6),
                     target=round(target, 6), frame=None, delta_ms=None)
        if tag in omitted:
            entry['status'] = 'pause'
        elif not len(poses):
            entry['status'] = 'missing'
        else:
            j = int(poses[np.argmin(np.abs(clock[poses] - target))])
            err = float(clock[j]-target)
            observed = float(clock[j]-tag.time)
            if abs(err) <= max(.060, 1.45/fps):
                status = 'ok'
            elif abs(observed) <= 1./fps:
                # Première image possible à la sortie d’une pause. Conserver et
                # signaler les deux écarts, y compris le retard sur la cible.
                status = 'boundary'
            else:
                status = 'missing'
            entry['status'] = status
            if status != 'missing':
                entry.update(frame=int(a+j), delta_ms=round(1000*err, 2),
                             ctc_delta_ms=round(1000*observed, 2))
        result.append(entry)
    return result


@dataclass
class Motion:
    a: int
    z: int
    ph: str
    rms: list[float]
    opening: list[float]
    atlas: list[int]
    source: str
    closures: list[dict]
    notes: list[str]
    pauses: list[tuple[int, int]]


def solve(line, fps, frames):
    a, z = interval(line.start, line.end, fps, frames)
    edges = np.arange(a, z+1, dtype=np.float64)/fps
    clock = (edges[:-1] + edges[1:]) * .5
    paused = np.zeros(z-a, dtype=bool)
    for t0, t1 in line.pauses:
        paused |= (clock >= t0-_EPS) & (clock < t1-_EPS)
    notes = []
    rms, source = _energy(line, edges, paused, notes)
    active = rms[(~paused) & (rms > 1e-6)]
    ref = max(.001, float(np.percentile(active, 90))) if active.size else .10
    # Seule la détection de silence s’adapte à la force du jeu. Le champ rms
    # exporté reste celui des échantillons bruts, y compris dans les chuchotements.
    normalized = rms * float(np.clip(.10/ref, .35, 6.))
    ph = np.full(z-a, REST)
    groups, dropped = _assign(line.tags, clock, paused, fps)
    for lo, hi, tags in groups:
        for j, k, subset in _yield_chunks(lo, hi, clock, tags, fps):
            ph[j:k] = _realize(subset, clock[j:k], normalized[j:k], fps, source == 'estimated',
                               english=line.language == 'en')
    if line.language == 'en' and source == 'wav':
        for word, start, end in line.words:
            if any(c.isdigit() for c in word):
                # Unknown reading (a year, code or date). Keep real pauses,
                # neighbouring stops and the authored word/time boundaries.
                region = (clock >= start) & (clock < end) & ~paused & (ph != CLOSURE)
                ph[region] = _realize([], clock[region], normalized[region], fps, False)
    avant_jeu = ph
    if source == 'wav':
        from atelier2.calage import animer
        ph = animer(ph, line, clock, normalized, paused, fps)
    closures = _closures(line.tags, dropped, ph, clock, a, fps)
    if dropped:
        notes.append("une pose omise en pleine pause" if len(dropped) == 1
                     else f"{len(dropped)} poses omises en pleine pause")
    missed = sum(e['status'] not in ('ok', 'boundary') for e in closures)
    if missed:
        notes.append("une fermeture P/B/M à contrôler" if missed == 1
                     else f"{missed} fermetures P/B/M à contrôler")
    quiet = [(int(lo+a), int(hi+a)) for lo, hi in _runs(paused)]
    apert = apertures(ph, rms, fps)
    if ph is not avant_jeu:
        # Un rire qui touche un mot n'influence pas ses dessins d'ouverture.
        apert = np.where(ph == avant_jeu, apertures(avant_jeu, rms, fps), apert)
    values = np.round(apert, 5).tolist()
    atlas = [atlas_index(p, h) for p, h in zip(ph, values)]
    return Motion(a, z, ''.join(ph), np.round(rms, 6).tolist(), values, atlas, source,
                  closures, notes, quiet)
