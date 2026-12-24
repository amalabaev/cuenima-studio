"""Export de pistes faciales pour la chaîne existante et pour Blender."""
from __future__ import annotations

import argparse
import csv
import json
from itertools import groupby
from pathlib import Path
import shutil
import statistics

from .francais import ORDER, atlas_index
from .mouvement import solve, after_frame, interval
from .projet import number, read_project


def _empty(frames):
    return dict(ph=['x']*frames, rms=[0.]*frames, open=[0.]*frames,
                atlas=[atlas_index('x', 0)]*frames, i=[0]*frames)


def _intervals(mask):
    runs = []
    begin = None
    for k, flag in enumerate(mask):
        if flag and begin is None:
            begin = k
        if begin is not None and not flag:
            runs.append([begin, k])
            begin = None
    if begin is not None:
        runs.append([begin, len(mask)])
    return runs


def _candidate(track, k, lip, j, coverage, prev_coverage, new_i):
    """Une seule bouche pour une même personne filmée deux fois au même instant.

    La priorité va à la bouche active puis à la plus grande fraction d’image.
    En recouvrement réel, un peu d’hystérésis évite les bascules toutes les 40 ms.
    """
    if track['i'][k] == 0:
        return True
    previous, candidate = track['ph'][k], lip.ph[j]
    if (previous == 'x') != (candidate == 'x'):
        return previous == 'x'
    if coverage != prev_coverage and min(coverage, prev_coverage) < .999:
        return coverage > prev_coverage
    prev_i = track['i'][k-1] if k else 0
    old = track['rms'][k] * (1.30 if prev_i == track['i'][k] else 1.)
    cur = lip.rms[j] * (1.30 if prev_i == new_i else 1.)
    return cur > old


def _overlay(track, coverage, line, lip, fps):
    for j, k in enumerate(range(lip.a, lip.z)):
        span = min(1., max(0., min(k+1, line.end*fps) - max(k, line.start*fps)))
        if _candidate(track, k, lip, j, span, coverage[k], line.i):
            track['ph'][k] = lip.ph[j]
            track['rms'][k] = lip.rms[j]
            track['open'][k] = lip.opening[j]
            track['atlas'][k] = lip.atlas[j]
            track['i'][k] = line.i
            coverage[k] = span


def _overlap_seconds(project):
    """Intersections exactes de prises distinctes, pauses explicites exclues."""
    events = {}
    for line in project.lines:
        t = line.start
        for begin, end in [*line.pauses, (line.end, line.end)]:
            if begin > t:
                events.setdefault(t, []).append((line.p, 1))
                events.setdefault(begin, []).append((line.p, -1))
            t = end
    active = {}
    intervals = []
    previous = 0.
    for t, changes in sorted(events.items()):
        if t > previous and sum(v > 0 for v in active.values()) > 1:
            if intervals and intervals[-1][1] == previous:
                intervals[-1][1] = t
            else:
                intervals.append([previous, t])
        for actor, delta in changes:
            active[actor] = active.get(actor, 0) + delta
        previous = t
    return [[round(a, 6), round(z, 6)] for a, z in intervals]


def _conflicts(project):
    by_start = sorted(project.lines, key=lambda l: l.start)
    conflicts = []
    for j, line in enumerate(by_start):
        for other in by_start[j+1:]:
            if other.start >= line.end - 1e-8:
                break
            if other.p == line.p:
                conflicts.append([line.p, line.i, other.i, round(other.start, 6),
                                  round(min(line.end, other.end), 6)])
    return conflicts


def _encode(line, lip, fps):
    a, z = lip.a, lip.z
    words = []
    for word, t0, t1 in line.words:
        lo, hi = interval(t0, t1, fps, z)
        lo = min(z-1, max(a, lo))
        words.append([word, lo, min(z, max(lo+1, hi))])
    marks = [[ch, max(a, min(z-1, round(t * fps)))] for ch, t in line.marks]
    # Les cinq champs historiques sont conservés tels quels pour animation.cjs.
    return dict(a=a, z=z, ph=lip.ph, rms=lip.rms, marks=marks, i=line.i, p=line.p,
                text=line.text, start=line.start, end=line.end, words=words,
                pauses=lip.pauses, source=line.method, rms_source=lip.source,
                bilabials=lip.closures,
                **(dict(language='en', phonetics='cmudict-en') if line.language == 'en' else {}))


def _diagnostics(lines, tracks, conflict, notes):
    closure = [x for l in lines for x in l['bilabials']]
    errors = [abs(e['delta_ms']) for e in closure if e['delta_ms'] is not None]
    signed = [e['ctc_delta_ms'] for e in closure if e.get('ctc_delta_ms') is not None]
    overlaps = _intervals([
        sum(val > 0 for val in active) > 1
        for active in zip(*(tr['i'] for tr in tracks.values()))
    ])
    simultaneous = sum(
        sum(1 for x in codes if x != 'x') > 1
        for codes in zip(*(tr['ph'] for tr in tracks.values()))
    )
    holds = [sum(1 for _ in group) for line in lines
             for pose, group in groupby(line['ph']) if pose != 'x']
    return dict(
        speakers=list(tracks), lines=len(lines),
        held_poses=len(holds), single_frame_poses=holds.count(1),
        measured=sum(l['rms_source'] == 'wav' for l in lines),
        ctc=sum(l['source'] == 'ctc' for l in lines),
        overlap_ranges=overlaps,
        overlap_frames=sum(b-a for a, b in overlaps),
        simultaneous_mouths=simultaneous,
        same_actor_conflicts=conflict,
        closures=len(closure),
        matched=sum(e['status'] in ('ok', 'boundary') for e in closure),
        at_boundary=sum(e['status'] == 'boundary' for e in closure),
        missing=sum(e['status'] in ('missing', 'pause') for e in closure),
        median_abs_target_ms=round(statistics.median(errors), 2) if errors else None,
        median_signed_ctc_ms=round(statistics.median(signed), 2) if signed else None,
        max_abs_ctc_ms=round(max(map(abs, signed)), 2) if signed else None,
        warnings=notes
    )


def _build(project, fps):
    frames = max(1, after_frame(project.duration, fps))
    notes = list(project.warnings)
    conflict = _conflicts(project)
    for speaker, i, j, start, end in conflict:
        notes.append(f"Deux prises de {speaker} de {start} à {end} s, "
                     f"arbitrage visuel entre les répliques {i} et {j}")
    tracks = {p: _empty(frames) for p in sorted({l.p for l in project.lines})}
    coverage = {p: [0.]*frames for p in tracks}
    lines = []
    for line in project.lines:
        motion = solve(line, fps, frames)
        if line.respiration:
            from atelier2.calage._reactions import poser
            motion = poser(motion, line.respiration, fps, frames)
        notes.extend(f"Réplique {line.i} ({line.p}) • {note}" for note in motion.notes)
        lines.append(_encode(line, motion, fps))
        if line.respiration:
            lines[-1]['respiration_jeu']={k:v for k,v in line.respiration.items() if k!='enveloppe'}
        _overlay(tracks[line.p], coverage[line.p], line, motion, fps)
    for track in tracks.values():
        track['ph'] = ''.join(track['ph'])
    hidden = sum(1 for line in lines for event in line['bilabials']
                 if event['frame'] is not None and tracks[line['p']]['i'][event['frame']] != line['i'])
    if hidden:
        count = "Une fermeture masquée" if hidden == 1 else f"{hidden} fermetures masquées"
        notes.append(f"{count} par une autre prise du même personnage")
    report = _diagnostics(lines, tracks, conflict, notes)
    report['masked_same_actor'] = hidden
    seconds = _overlap_seconds(project)
    report.update(fps=fps, frames=frames, duration=project.duration,
                  overlap_ranges_s=seconds, overlap_s=round(sum(z-a for a, z in seconds), 6))
    timeline = dict(id=project.id, frames=frames, fps=fps, lines=lines, cues=[],
                    duration=project.duration, sr=project.sr, tracks=tracks,
                    visemes=ORDER, atlas=dict(columns=17, rows=14, size=235, smile=.075),
                    format='jeu-vocal/1', frame_base=0, blender_frame_base=1)
    return timeline, report


def _write_json(path, obj, pretty=False):
    with path.open('w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, indent=2 if pretty else None, ensure_ascii=False,
                  allow_nan=False, separators=None if pretty else (',', ':'))
        f.write('\n')


def _write_csv(path, timeline):
    """Une ligne par image couverte et par personnage. Les simultanéités restent visibles."""
    fps = timeline['fps']
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, delimiter=';')
        writer.writerow(['image_blender', 'frame', 'debut_s', 'fin_s', 'personnage', 'replique',
                         'pose', 'ouverture', 'case_uv', 'rms', 'source_rms', 'index_pose', 'u', 'v'])
        sources = {l['i']: l['rms_source'] for l in timeline['lines']}
        for k in range(timeline['frames']):
            for p, tr in timeline['tracks'].items():
                i = tr['i'][k]
                if i:
                    tile = tr['atlas'][k]
                    columns, rows = timeline['atlas']['columns'], timeline['atlas']['rows']
                    writer.writerow((k+1, k, round(k/fps, 6), round(min((k+1)/fps, timeline['duration']), 6),
                                     p, i, tr['ph'][k], tr['open'][k], tr['atlas'][k],
                                     tr['rms'][k], sources[i], ORDER.index(tr['ph'][k]),
                                     round((tile % columns) / columns, 9), round(1-(tile // columns+1)/rows, 9)))


def _write_closures(path, timeline):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, delimiter=';')
        writer.writerow(['replique', 'personnage', 'mot', 'lettre', 'source', 'ctc_s',
                         'cible_s', 'image_blender', 'ecart_cible_ms', 'ecart_ctc_ms', 'etat'])
        for line in timeline['lines']:
            for e in line['bilabials']:
                writer.writerow([line['i'], line['p'], e['word'], e['letter'], line['source'],
                                 e['ctc'], e['target'], 1+e['frame'] if e['frame'] is not None else None,
                                 e['delta_ms'], e.get('ctc_delta_ms'), e['status']])

def exporter(timeline, out_dir, fps=24):
    """Écrit les repères du mix et retourne un dictionnaire sérialisable en JSON.

    timeline est un dictionnaire ou le chemin du projet de mixage. Les deux
    fréquences sont calculées indépendamment depuis les secondes et les WAV.
    Aucune dépendance à bpy, aucun accès aux scènes ou aux images du projet.
    """
    fps = number(fps, 'fps')
    if fps < 1 or fps > 240:
        raise ValueError("cadence attendue de 1 à 240 i/s")
    fps = int(fps) if fps.is_integer() else fps
    project = read_project(timeline)
    folder = Path(out_dir).resolve()
    tools = Path(__file__).resolve().parent
    paths = dict(
        timeline=folder/'timeline.json',
        timeline30=folder/('timeline-30.json' if fps != 30 else 'timeline.json'),
        csv=folder/'reperes.csv',
        closures_csv=folder/'bilabiales.csv',
        blender=folder/'import_blender.py',
        adapter=folder/'bouches.cjs',
        recaler=folder/'recaler_plateau.py',
        guide=folder/'LISEZ-MOI.md',
        licences=folder/'LICENCES-CUENIMA.txt',
        report=folder/'rapport.json',
    )
    if project.source in paths.values() or folder == tools:
        raise ValueError("utiliser un dossier de sortie distinct des fichiers sources")
    # Keep the two license texts with exported tools, including on another workstation.
    notice = tools / paths['licences'].name
    if not notice.is_file():
        raise FileNotFoundError("Notice de licence des outils manquante")
    target = paths['licences']
    if target.is_symlink() or (target.exists() and target.read_bytes() != notice.read_bytes()):
        raise FileExistsError("Notice différente dans la destination. Choisir un autre dossier.")
    # Un dictionnaire peut provenir de mixage.py. Son timeline.json source
    # n’a pas le même schéma et ne doit jamais être remplacé par nos pistes.
    for target in {paths['timeline'], paths['timeline30']}:
        if target.exists():
            existing = json.loads(target.read_text(encoding='utf-8-sig'))
            if not isinstance(existing, dict) or existing.get('format') != 'jeu-vocal/1':
                raise FileExistsError("timeline existante non créée par cet exporteur, "
                                      "choisir un sous-dossier de sortie")
            del existing
    folder.mkdir(parents=True, exist_ok=True)
    data, report = _build(project, fps)
    _write_json(paths['timeline'], data)
    _write_csv(paths['csv'], data)
    _write_closures(paths['closures_csv'], data)
    del data
    summary = dict(id=project.id, principal=report)
    if fps != 30:
        legacy, diag = _build(project, 30)
        _write_json(paths['timeline30'], legacy)
        summary['episode14_30fps'] = diag
        del legacy
    if not paths['licences'].exists():
        with paths['licences'].open('xb') as out:
            out.write(notice.read_bytes())
    for key in ('blender', 'adapter', 'recaler', 'guide'):
        source = tools/paths[key].name
        if source.is_file():
            shutil.copyfile(source, paths[key])
        else:
            report['warnings'].append(f"Annexe non fournie avec le module • {source.name}")
            paths[key] = None
    _write_json(paths['report'], summary, pretty=True)
    return dict(id=project.id, **{k: str(p) if p else None for k, p in paths.items()}, **report)


def cli(argv=None):
    parser = argparse.ArgumentParser(description="Convertir une bande de jeu vocal en pistes faciales.")
    parser.add_argument("mix", type=Path, help="projet JSON du mixage, temps globaux en secondes")
    parser.add_argument("sortie", type=Path, help="dossier de sortie des repères")
    parser.add_argument("--fps", type=float, default=24, help="cadence principale, par défaut 24")
    args = parser.parse_args(argv)
    try:
        info = exporter(args.mix, args.sortie, fps=args.fps)
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(info, ensure_ascii=False, indent=2))
