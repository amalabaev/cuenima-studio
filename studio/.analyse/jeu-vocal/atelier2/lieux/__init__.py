"""Extension locale de acoustique. Aucun changement de registre au chargement."""
from __future__ import annotations

import math
import numpy as np
import acoustique as _base
from acoustique import Room
from acoustique.acoustique import _db, _length, _number
from .fonds import background

__all__ = ["render", "stems", "ambience", "rooms", "Room", "DECORS"]

DECORS = {
    "chambre": Room(
        "chambre", (3.86, 4.58, 2.56), (1.62, 1.49, 1.19),
        ("meubles", "tissu", "tissu", "feutre", "tissu", "platre"),
        (.328, .202, .123), .013, .315, -23.4, -53.6, 641),
    "hall": Room(
        "hall", (4.72, 13.6, 3.18), (2.08, 3.21, 1.50),
        ("vitre", "platre", "pierre", "sortie", "sol", "platre"),
        (1.19, .965, .669), .022, .555, -14.25, -49.6, 759),
    "jardin": Room(
        "jardin", (22., 39., 15.), (5.8, 7.1, 1.47),
        ("meubles", "sortie", "sortie", "sortie", "feutre", "sortie"),
        (.402, .281, .157), .037, .233, -31.2, -48.5, 833),
}
rooms = {**_base.rooms, **DECORS}


def _decor(scene):
    if isinstance(scene, Room):
        return scene if scene.name in DECORS else None
    return DECORS.get(str(scene).strip().lower())


def ambience(duration, scene, sr=48000, *, seed=14, ambience_db=0., detail_db=0.):
    """Fond seul. Les valeurs -inf suppriment tout le fond ou ses détails."""
    room = _decor(scene)
    if room is None:
        return _base.ambience(duration, scene, sr, seed=seed, ambience_db=ambience_db,
                              detail_db=detail_db)
    n = _length(duration, sr)
    if not n or ambience_db == -math.inf:
        return np.zeros((n, 2), np.float32)
    gain = _db(room.bed_rms_db + _number(ambience_db, "ambience_db", -120., 36.))
    detail = 0. if detail_db == -math.inf else _db(_number(detail_db, "detail_db", -120., 36.))
    return background(room.name, n, int(sr), (int(seed)+room.code*13) % (1<<63),
                      gain=gain, detail=detail)


def stems(events, duration, scene, sr=48000, *, seed=14, listener=None, yaw=0.,
          ambience_db=0., detail_db=0., early_db=0., late_db=0.):
    """Mêmes arguments, mêmes quatre pistes et même origine que acoustique.stems."""
    room = _decor(scene)
    if room is None:
        return _base.stems(events, duration, scene, sr, seed=seed, listener=listener,
                           yaw=yaw, ambience_db=ambience_db, detail_db=detail_db,
                           early_db=early_db, late_db=late_db)
    # Passer Room directement évite de confondre le hall et l'alias de gare.
    tracks = _base.stems(events, duration, room, sr, seed=seed, listener=listener,
                         yaw=yaw, ambience_db=-math.inf, early_db=early_db,
                         late_db=late_db)
    if ambience_db != -math.inf:
        del tracks["ambience"]
        tracks["ambience"] = ambience(duration, room, sr, seed=seed,
                                      ambience_db=ambience_db, detail_db=detail_db)
    return tracks


def render(events, duration, scene, sr=48000, **options):
    """Mix stéréo float32 sans limiteur, compatible avec le moteur existant."""
    tracks = stems(events, duration, scene, sr, **options)
    y = tracks.pop("direct")
    for x in tracks.values():
        y += x
    return y
