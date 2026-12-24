# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Cuenima contributors · See LICENCES-CUENIMA.txt.
r"""Importer explicitement une timeline Jeu vocal dans une nouvelle scène vide.

Usage dans la console Python de Blender
    import runpy
    importer = runpy.run_path(r"E:\...\import_blender.py")["importer"]
    scene = importer(r"E:\...\timeline.json")

L’exécution seule n’ajoute rien. La scène active, les rigs et les fichiers
existants ne sont jamais modifiés. Pour afficher la nouvelle scène, la choisir
dans le sélecteur de scènes. Aucun enregistrement automatique.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys


def _key_points(values, discrete):
    """Compression exacte des plateaux. Une courbe linéaire garde ses deux bords."""
    end = len(values)-1
    for k, val in enumerate(values):
        if k == 0 or val != values[k-1] or (
            not discrete and k < end and val != values[k+1]
        ):
            yield k+1, val


def _curves(action):
    if getattr(action, 'fcurves', None) is not None:
        yield from action.fcurves
        return
    for layer in getattr(action, 'layers', ()):
        for strip in layer.strips:
            for bag in getattr(strip, 'channelbags', ()):
                yield from bag.fcurves


def _add_track(bpy, scene, data, track, character, ix):
    obj = bpy.data.objects.new(f"Bouche • {character}", None)
    scene.collection.objects.link(obj)
    obj.location = (1.4 * ix, 0., 0.)
    obj.empty_display_type = 'PLAIN_AXES'
    order = data['visemes']
    obj['ordre_visemes'] = order
    obj['personnage'] = character
    col, row = data['atlas']['columns'], data['atlas']['rows']
    fields = {
        'viseme': [order.index(p) for p in track['ph']],
        'replique': track['i'],
        'atlas': track['atlas'],
        'u': [(k % col) / col for k in track['atlas']],
        'v': [1 - (k // col + 1) / row for k in track['atlas']],
        'ouverture': track['open'],
        'rms': track['rms'],
    }
    smooth = {'["ouverture"]', '["rms"]'}
    for key, values in fields.items():
        path = f'["{key}"]'
        for frame, value in _key_points(values, path not in smooth):
            obj[key] = value
            if not obj.keyframe_insert(data_path=path, frame=frame):
                raise RuntimeError(f"clé non créée sur {obj.name}, {key}, image {frame}")
        obj[key] = values[0]
    for fc in _curves(obj.animation_data.action):
        mode = 'LINEAR' if fc.data_path in smooth else 'CONSTANT'
        for keyframe in fc.keyframe_points:
            keyframe.interpolation = mode
        fc.update()


def marques(timeline, data, dossier):
    """Écarter les propositions d’un autre montage avant de créer une scène."""
    if isinstance(timeline,dict):
        raise ValueError("Donner le chemin de timeline.json pour charger les repères du partenaire")
    import hashlib
    path=dossier/'Partenaire.json'
    obj=json.loads(path.read_text('utf-8-sig'))
    digest=hashlib.sha256(Path(timeline).read_bytes()).hexdigest()
    if obj.get('chronologies',{}).get(Path(timeline).name)!=digest:
        raise ValueError("Les repères du partenaire appartiennent à un autre montage")
    items=[]
    for r in obj['items']:
        frame=1+math.floor(float(r['t'])*float(data['fps'])+.5)
        if not 1<=frame<=data['frames']:raise ValueError('Repère hors montage')
        label='Regard' if r['type']=='regard' else 'Silence'
        items.append((f"Suggestion • {r['personnage']} {label} {r['i']:02d}",frame))
    return items


def importer(timeline, *, mots=False, partenaire=False):
    """Crée et retourne une scène de contrôle. N’appelle aucun opérateur de rendu."""
    import bpy
    if isinstance(timeline, dict):
        data = timeline
    else:
        data = json.loads(Path(timeline).read_text(encoding='utf-8-sig'))
    if data.get('format') != 'jeu-vocal/1':
        raise ValueError("timeline Jeu vocal attendue")
    gestes=marques(timeline,data,Path(timeline).parent if not isinstance(timeline,dict) else None) if partenaire else []
    n = int(data['frames'])
    fps = float(data['fps'])
    for p, tr in data['tracks'].items():
        if any(len(tr[k]) != n for k in ('ph', 'i', 'open', 'rms', 'atlas')):
            raise ValueError(f"piste incomplète pour {p}")
    scene = bpy.data.scenes.new(f"Repères • {data['id']}")
    scene.frame_start, scene.frame_end = 1, n
    scene.render.fps = math.ceil(fps)
    scene.render.fps_base = scene.render.fps / fps
    for ix, (p, track) in enumerate(data['tracks'].items()):
        _add_track(bpy, scene, data, track, p, ix)
    for line in data['lines']:
        name = f"{line['i']:02d} {line['p']} • {line['text'][:38]}"
        scene.timeline_markers.new(name, frame=1+line['a'])
        if mots:
            for idx, (word, a, _) in enumerate(line['words'], 1):
                scene.timeline_markers.new(f"{line['p']}{line['i']}.{idx} {word[:24]}", frame=1+a)
    for titre,image in gestes:scene.timeline_markers.new(titre,frame=image)
    scene.frame_set(1)
    return scene


if __name__ == '__main__' and '--' in sys.argv:
    args = sys.argv[sys.argv.index('--')+1:]
    if args[:1] == ['--calage'] and len(args) >= 2:
        importer(args[1], mots='--mots' in args[2:], partenaire='--partenaire' in args[2:])
