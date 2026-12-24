# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Lecture locale du format jeu-vocal/1, indépendante de Blender."""

from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
import wave

from .lieux import studio
from .nuances import directions

ORDER = "xbfslaeiuorndjh"
NAMES = {"I": "Inès", "L": "Léo", "M": "Mamie"}
PHONES = {
    "x": "Repos", "b": "P, B, M", "f": "F, V", "s": "S, Z", "l": "L",
    "a": "A", "e": "É, È", "i": "I", "u": "U, OU", "o": "O", "r": "R",
    "n": "Voyelle nasale", "d": "T, D, N", "j": "CH, J", "h": "Souffle",
}
# Les 5 expressions de notre atlas de 235 dessins reprennent le même ordre.
ONE_FACE = "".join(c * (1 if c in "xb" else 4 if c in "laeuon" else 3)
                   for c in ORDER)
IDLE = 2 * len(ONE_FACE)
LIMIT = 64 * 1024 * 1024


class Problem(ValueError):
    """Erreur d’import à présenter dans le panneau français."""


def check(ok, message):
    if not ok:
        raise Problem(message)


def short(text, size=63):
    """Une étiquette Blender limitée en octets, sans mutiler les accents."""
    text = " ".join(str(text).split())
    if len(text.encode("utf-8")) <= size:
        return text
    return text.encode("utf-8")[:size - 3].decode("utf-8", "ignore").rstrip() + "…"


def _number(value, low=0, high=1.e8):
    return type(value) in (int, float) and low <= value <= high and math.isfinite(value)


def _int(value, low, high):
    return type(value) is int and low <= value <= high


def _read(path):
    check(path.is_file(), f"Fichier introuvable • {path.name}")
    check(path.stat().st_size <= LIMIT, f"Fichier trop volumineux • {path.name}")
    try:
        content = path.read_bytes()
        data = json.loads(content.decode("utf-8-sig"))
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise Problem(f"Fichier JSON illisible • {path.name}") from exc
    check(isinstance(data, dict), f"Fichier JSON incomplet • {path.name}")
    return data, hashlib.sha256(content).hexdigest()


def find(path):
    """Comprendre aussi une création qu’on a ouverte à son premier niveau."""
    path = Path(path).expanduser().resolve()
    if path.is_dir() or path.name.lower() in {"mix.wav", "reperes.json", "scene.json"}:
        folder = path if path.is_dir() else path.parent
        path = next((folder / name for name in ("Bouches/timeline.json", "timeline.json")
                     if (folder / name).is_file()), folder / "Bouches/timeline.json")
    return path


def _timeline(t):
    check(t.get("format") == "jeu-vocal/1", "Choisissez le fichier Bouches/timeline.json de la création.")
    n = t.get("frames")
    check(_int(n, 1, 200000), "Longueur de chronologie invalide.")
    check(_number(t.get("fps"), 1, 240) and _number(t.get("duration"), .000001, 200000),
          "Cadence ou durée invalide.")
    check(math.ceil(t["duration"] * t["fps"] - 1e-8) == n, "Cadence, durée et nombre d’images incohérents.")
    check(t.get("frame_base") == 0, "Le premier repère de la chronologie doit partir de zéro.")
    check(t.get("visemes") == ORDER, "Jeu de poses inconnu. Il faut les quinze poses de Cuenima Studio.")
    check(isinstance(t.get("id"), (str, int)) and str(t["id"]).strip(), "Identifiant du montage absent.")
    atlas = t.get("atlas", {})
    check(isinstance(atlas, dict) and (atlas.get("columns"), atlas.get("rows"), atlas.get("size")) == (17, 14, 235),
          "Atlas incompatible. Il faut une grille de 17 × 14 avec 235 dessins.")
    tracks = t.get("tracks")
    check(isinstance(tracks, dict) and 0 < len(tracks) <= 32, "Pistes de dialogue absentes ou illisibles.")
    check(all(isinstance(p, str) and 0 < len(p) <= 32 and p.isprintable() for p in tracks),
          "Identifiant de personnage invalide.")
    check(isinstance(t.get("lines"), list) and t["lines"], "Aucune réplique dans cette chronologie.")
    by_id = {}
    for row in t["lines"]:
        check(isinstance(row, dict) and isinstance(row.get("p"), str) and row["p"] in tracks
              and isinstance(row.get("text"), str), "Réplique incomplète.")
        i = row.get("i")
        check(_int(i, 1, 1000000) and i not in by_id, "Numéro de réplique invalide ou répété.")
        check(_int(row.get("a"), 0, n - 1) and _int(row.get("z"), row["a"] + 1, n),
              f"Réplique {i} hors montage.")
        check(_number(row.get("start"), 0, t["duration"])
              and _number(row.get("end"), row["start"], t["duration"] + .00005),
              f"Temps de la réplique {i} hors montage.")
        check(isinstance(row.get("words", []), list), f"Liste de mots invalide • réplique {i}.")
        for item in row.get("words", []):
            check(isinstance(item, list) and len(item) == 3 and isinstance(item[0], str)
                  and _int(item[1], row["a"], row["z"] - 1) and _int(item[2], item[1] + 1, row["z"]),
                  f"Repère de mot hors réplique • ligne {i}.")
        if "respiration_jeu" in row:
            x = row["respiration_jeu"]
            error = f"Souffle ou rire incohérent • réplique {i}."
            check(isinstance(x, dict) and x.get("nature") in ("souffle","bref","inspire","retenu","rire")
                  and x.get("position") in ("avant","apres","pause"), error)
            a, b = x.get("debut"), x.get("fin")
            check(_number(a, 0., t["duration"]) and _number(b, a, t["duration"]+.00005)
                  and .08999 <= b-a <= 1.20001
                  and row["a"] <= a*t["fps"]+.51 and b*t["fps"] <= row["z"]+.51, error)
            check((x["position"] == "avant" and b <= row["start"]+.00005 and row["start"]-a <= 2.)
                  or (x["position"] == "apres" and a >= row["end"]-.00005 and b-row["end"] <= 2.)
                  or (x["position"] == "pause" and a >= row["start"]-.00005 and b <= row["end"]+.00005), error)
        by_id[i] = row
    for p, tr in tracks.items():
        check(isinstance(tr, dict) and isinstance(tr.get("ph"), str) and len(tr["ph"]) == n
              and all(isinstance(tr.get(k), list) and len(tr[k]) == n for k in ("i", "atlas", "open", "rms")),
              f"Piste incomplète pour {p}.")
        for k, (ph, i, tile, height, rms) in enumerate(zip(tr["ph"], tr["i"], tr["atlas"], tr["open"], tr["rms"])):
            if not (_int(i, 0, 1000000) and _int(tile, 0, 234) and ONE_FACE[tile % len(ONE_FACE)] == ph
                    and _number(height, 0, 2) and _number(rms, 0, 4)
                    and (ph not in "xb" or height == 0)
                    and ((i == 0 and ph == "x") or (i in by_id and by_id[i]["p"] == p
                         and by_id[i]["a"] <= k < by_id[i]["z"]))):
                raise Problem(f"Piste {p} incohérente à l’image {k + 1}.")
    return by_id


def _details(path, timeline, by_id):
    if not path.is_file():
        return {}, ""
    data, digest = _read(path)
    message = "Reperes.json ne correspond pas au montage. Rouvrez la création complète."
    check(str(data.get("id")) == str(timeline["id"]) and isinstance(data.get("lines"), list)
          and len(data["lines"]) == len(by_id), message)
    found = set()
    for line in data["lines"]:
        check(isinstance(line, dict) and type(line.get("i")) is int and line["i"] in by_id
              and line["i"] not in found, message)
        src = by_id[line["i"]]
        check(all(line.get(k) == src[k] for k in ("p", "text"))
              and all(_number(line.get(k)) and abs(line[k] - src[k]) <= .00003 for k in ("start", "end")), message)
        found.add(line["i"])
    return data, digest


def _suggestions(path, timeline, by_id, filename, digest):
    if not path.is_file():
        return [], ""
    data, mark = _read(path)
    check(data.get("version") == 1 and isinstance(data.get("chronologies"), dict)
          and data["chronologies"].get(filename) == digest,
          "Partenaire.json appartient à un autre montage. Vérifiez le dossier ou décochez « Suggestions ».")
    items = data.get("items")
    check(isinstance(items, list), "Liste de suggestions invalide.")
    for s in items:
        check(isinstance(s, dict) and s.get("type") in ("regard", "pause")
              and isinstance(s.get("personnage"), str) and s["personnage"] in timeline["tracks"]
              and type(s.get("i")) is int and s["i"] in by_id
              and s.get("parole") == by_id[s["i"]]["p"] and s["personnage"] != s["parole"]
              and _number(s.get("t"), 0, timeline["duration"])
              and _number(s.get("duree", 0), 0, timeline["duration"])
              and isinstance(s.get("mot", ""), str), "Suggestion d’écoute invalide.")
    return items, mark


def _audio(path, timeline):
    check(path.is_file(), "Mix.wav introuvable. Rouvrez le dossier complet ou décochez « Son ».")
    try:
        with wave.open(str(path), "rb") as wav:
            frames = wav.getnframes()
            rate = wav.getframerate()
            check(rate > 0 and abs(timeline["duration"] * rate - frames) <= 2,
                  "La durée de Mix.wav diffère du calage. Utilisez les fichiers de la même création.")
            check(frames and wav.getsampwidth() > 0 and wav.getnchannels() in (1, 2),
                  "Mix.wav doit être en PCM mono ou stéréo.")
            wav.setpos(frames - 1)
            check(len(wav.readframes(1)) == wav.getnchannels() * wav.getsampwidth(), "Mix.wav est tronqué.")
    except (wave.Error, EOFError, ZeroDivisionError, OverflowError) as exc:
        raise Problem("Mix.wav illisible. Utilisez le WAV PCM de la création.") from exc


@dataclass
class Source:
    path: Path
    timeline: dict
    digest: str
    names: dict
    title: str
    details: dict
    suggestions: list
    audio: Path | None
    partner_available: bool
    directions: dict
    signature: str
    warnings: list
    place: str = ""
    telephone: frozenset = frozenset()

    @property
    def fps(self):
        return self.timeline["fps"]

    @property
    def duration(self):
        return self.timeline["duration"]

    @property
    def roles(self):
        return tuple(self.timeline["tracks"])


def read(path, *, audio=True, suggestions=True):
    path = find(path)
    raw, digest = _read(path)
    by_id = _timeline(raw)
    folder = path.parent
    parent = folder.parent if folder.name.casefold() == "bouches" else folder
    other, _ = _details(parent / "Reperes.json", raw, by_id)
    partner = folder / "Partenaire.json"
    items = _suggestions(partner, raw, by_id, path.name, digest)[0] if suggestions else []
    wav = parent / "Mix.wav" if audio else None
    if audio:
        _audio(wav, raw)
    details = {row["i"]: row for row in other.get("lines", ())}
    warnings, scene = [], {}
    scene_path = parent / "Scene.json"
    if scene_path.is_file():
        try:
            scene, _ = _read(scene_path)
        except (Problem, OSError):
            warnings.append("Lecture de Scene.json impossible. Les indications des autres fichiers restent disponibles.")
    acting, signature = directions(raw, details, scene, warnings)
    names = {p: NAMES.get(p, p) for p in raw["tracks"]}
    for row in details.values():
        name = row.get("name")
        if isinstance(name, str) and name.strip():
            names[row["p"]] = short(name, 56)
    place, telephone = studio(raw, other, scene)
    return Source(path, raw, digest, names, short(other.get("title") or raw["id"], 120),
                  details, items, wav, partner.is_file(), acting, signature, warnings, place, telephone)


def runs(values):
    start = None
    for k, enabled in enumerate(values):
        if enabled and start is None:
            start = k
        if not enabled and start is not None:
            yield start, k
            start = None
    if start is not None:
        yield start, len(values)


def _sample(track, count, ratio):
    """Échantillonnage au milieu de chaque image, sans accumulation de retard."""
    last = len(track["ph"]) - 1
    idx = [min(last, int((k + .5) * ratio)) for k in range(count)]
    # Une fermeture de courte durée peut tomber entre deux images à basse cadence.
    # Préférer alors l’image la plus proche du même tour de parole.
    lost = 0
    for a, z in runs([c == "b" for c in track["ph"]]):
        center = (a + z) / (2 * ratio) - .5
        near = max(0, min(count - 1, math.floor(center + .5)))
        if a <= idx[near] < z:
            continue
        choices = [k for k in (near, near - 1, near + 1) if 0 <= k < count and abs(k - center) <= 1
                   and track["i"][idx[k]] == track["i"][a] and track["ph"][idx[k]] != "b"]
        if choices:
            idx[min(choices, key=lambda k: abs(k - center))] = (a + z - 1) // 2
        else:
            lost += 1
    return {key: [track[key][k] for k in idx] for key in ("ph", "i", "atlas", "open", "rms")}, lost


@dataclass
class Clip:
    source: Source
    start: int
    fps: float
    frames: int
    tracks: dict
    lost: int
    reactions: list = field(default_factory=list)

    @property
    def end(self):
        return self.start + self.frames - 1

    def at(self, frame):
        return self.start + min(self.frames - 1, max(0, math.floor(frame * self.fps / self.source.fps + .5)))

    def seconds(self, seconds):
        return self.start + min(self.frames - 1, max(0, math.floor(seconds * self.fps + .5)))

    def intervals(self, role):
        return [(self.start + a, self.start + z) for a, z in runs(self.tracks[role]["i"])]

    def cues(self, words=False, closures=False):
        result = []
        for row in self.source.timeline["lines"]:
            i, p = row["i"], row["p"]
            acting = self.source.directions[i]
            name = self.source.names[p]
            desc = self.source.details.get(i, {})
            listen = desc.get("ecoute")
            direction = desc.get("direction")
            game = desc.get("jeu")
            if acting.explicit:
                speed = direction.get("rythme") if isinstance(direction, dict) else ""
                game = " · ".join(filter(None, [str(game or ""), acting.summary(), str(speed or "")]))
            elif isinstance(direction, dict):
                guide = " · ".join(str(direction.get(k)) for k in ("ton", "rythme") if direction.get(k))
                game = " · ".join(filter(None, [str(game or ""), guide]))
            if desc.get("geste"):
                game = " · ".join(filter(None, [str(game or ""), str(desc["geste"])]))
            detail = str(game or "")
            if isinstance(listen, dict) and listen.get("mot"):
                detail = f"Sur « {listen['mot']} »  {detail}".strip()
            label = "Écoute" if listen else "Jeu"
            title = f"{i:02d} {name} · {row['text']}"
            if listen:
                title = "Écoute · " + title
            frame = self.at(row["a"])
            finish = max(frame, self.at(row["z"] - 1))
            result.append((frame, finish, label, title, detail, p, i))
            air = row.get("respiration_jeu")
            if air:
                heading = {"rire": "Rire","retenu": "Rire retenu","souffle": "Soupir",
                           "inspire": "Inspiration","bref": "Souffle bref"}[air["nature"]]
                desc = {"avant": "Avant les mots","pause": "Dans la pause","apres": "Après les mots"}[air["position"]]
                a = min(self.end, self.start + math.floor(air["debut"] * self.fps))
                z = min(self.end, self.start + math.ceil(air["fin"] * self.fps) - 1)
                result.append((a, max(a,z), "Geste vocal", f"{heading} · {name} {i:02d}", desc, p, i))
            if acting.active:
                pivot = acting.frame(self)
                heading = f"Bascule · {name} · {acting.mark()}"
                result.append((pivot, pivot, "Bascule", heading, acting.explanation(), p, i))
            if words:
                for ix, (word, a, z) in enumerate(row.get("words", [])):
                    begin = acting.frame(self) if acting.active and acting.word_index == ix else self.at(a)
                    result.append((begin, max(begin, self.at(z - 1)), "Mot", f"{p}{i} · {word}", name, p, i))
        if closures:
            for p, tr in self.tracks.items():
                for a, z in runs([ph == "b" for ph in tr["ph"]]):
                    i = tr["i"][a]
                    result.append((self.start + a, self.start + z - 1, "Fermeture",
                                   f"P B M · {self.source.names[p]} {i:02d}", "Lèvres jointes", p, i))
        for item in self.source.suggestions:
            p, i = item["personnage"], item["i"]
            name = self.source.names[p]
            mark = "Regard" if item["type"] == "regard" else "Pause"
            title = f"? {mark} · {name} {i:02d}"
            if item.get("mot"):
                title += f" · {item['mot']}"
            frame = self.seconds(item["t"])
            detail = "Suggestion du partenaire"
            if item.get("duree"):
                detail += f" · au plus {round(1000 * item['duree'])} ms"
            result.append((frame, frame, "Suggestion", title, detail, p, i))
        return sorted(result + self.reactions, key=lambda row: row[0])


def clip(source, start, fps):
    check(_int(start, 0, 1048574) and _number(fps, 1, 240), "Image de départ ou cadence de scène invalide.")
    same = abs(source.fps - fps) <= 1e-6
    count = source.timeline["frames"] if same else math.ceil(source.duration * fps - 1e-8)
    check(count <= 200000 and start + count < 1048574, "Ce montage dépasse la plage animable.")
    tracks, lost = source.timeline["tracks"], 0
    if not same:
        tracks = {}
        for p, tr in source.timeline["tracks"].items():
            tracks[p], missing = _sample(tr, count, source.fps / fps)
            lost += missing
    return Clip(source, start, fps, count, tracks, lost)

