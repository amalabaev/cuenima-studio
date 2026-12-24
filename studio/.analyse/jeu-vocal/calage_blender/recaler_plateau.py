# SPDX-License-Identifier: Apache-2.0
"""Recale les cases de bouche d’un plateau existant dans un NOUVEAU fichier.

Exemple
    python recaler_plateau.py plateau.json timeline-30.json plateau-recale.json
Ce script n’ouvre pas Blender. Il ne change ni les plans, ni le jeu des yeux,
ni les transformations, ni les acteurs visibles, ni aucune image source.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def _read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def _poses(atlas, order):
    groups = {c: [] for c in order}
    for ix, (pose, smile, values) in enumerate(atlas['keys']):
        if pose in groups:
            groups[pose].append((ix, smile, values[0]))
    if not all(groups.values()):
        raise ValueError("jeu de bouches incompatible")
    return groups


def _update(story, timeline, close_idle=False):
    """Modifie exclusivement la copie en mémoire, champ 7 des clés de bouche."""
    if timeline.get('format') != 'jeu-vocal/1':
        raise ValueError("timeline Jeu vocal attendue")
    fps, frames = timeline['fps'], timeline['frames']
    if fps != story.get('fps', 30) or frames != story['frames']:
        raise ValueError("les cadences et longueurs doivent coïncider avec le plateau")
    tracks = timeline['tracks']
    seen = {p: set() for p in tracks}
    changed = 0
    total = 0
    nodes = []
    for name, spec in story['nodes'].items():
        tex = spec.get('tex')
        if tex not in ('Ibouche', 'Lbouche', 'Mbouche') or tex[0] not in tracks:
            continue
        p = tex[0]
        track = tracks[p]
        atlas = story['parts'][tex]['atlas']
        groups = _poses(atlas, timeline['visemes'])
        nodes.append(name)
        for key in spec['keys']:
            k = key[0]
            if not (isinstance(k, int) and 0 <= k < frames):
                raise ValueError(f"image de bouche hors plateau pour {p}")
            active = bool(track['i'][k])
            if not active and not close_idle:
                continue
            if active:
                seen[p].add(k)
            old = key[7]
            if not (isinstance(old, int) and 0 <= old < len(atlas['keys'])):
                raise ValueError(f"ancienne case UV invalide pour {name}")
            # Conserver le sourire ou la moue du plan. Seules la pose et la
            # hauteur sont réévaluées sur le calage de la nouvelle prise.
            smile = atlas['keys'][old][1]
            target = track['open'][k]
            pose = track['ph'][k]
            _, new = min(((s-smile)**2 + 3*(h-target)**2, ix) for ix, s, h in groups[pose])
            key[7] = new
            changed += int(new != old)
            total += 1
    if not nodes:
        raise ValueError("aucune bouche du plateau ne correspond aux pistes")
    off = {p: sum(1 for k, value in enumerate(tracks[p]['i']) if value and k not in visible)
           for p, visible in seen.items()}
    return dict(frames=frames, fps=fps, nodes=nodes, considered=total, changed=changed,
                off_camera_frames=off, same_id=str(story.get('id')) == str(timeline.get('id')))


def recaler(plateau, timeline, sortie, *, fermer_hors_voix=False):
    """Accepte trois chemins. Refuse une sortie déjà existante, même distincte."""
    path = Path(sortie).resolve()
    if path.exists():
        raise FileExistsError(f"destination déjà utilisée {path}")
    story = _read(plateau)
    result = _update(story, _read(timeline), fermer_hors_voix)
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(story, f, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        f.write('\n')
    return dict(output=str(path), **result)


def main():
    cli = argparse.ArgumentParser(description="Recopier un plateau à poses de bouche recalées.")
    cli.add_argument('plateau')
    cli.add_argument('timeline')
    cli.add_argument('sortie')
    cli.add_argument('--fermer-hors-voix', action='store_true',
                     help='fermer aussi les bouches de réaction en dehors des répliques')
    args = cli.parse_args()
    try:
        result = recaler(args.plateau, args.timeline, args.sortie,
                         fermer_hors_voix=args.fermer_hors_voix)
    except (OSError, ValueError, KeyError) as exc:
        cli.error(str(exc))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
