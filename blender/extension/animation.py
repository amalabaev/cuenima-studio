# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Calage NLA local. Préparer la nouvelle prise avant de détacher l’ancienne."""

from dataclasses import dataclass
import hashlib
import json
import math
import uuid

import bpy

from .liaisons import Field, Host, keys_for, mouth
from .source import NAMES, Problem, check, clip, read, short

TAG = "ps_calage_v1"
REFERENCE = "ps_cles_initiales"


def active(scene):
    batches = scene.ps_atelier.batches
    return batches[0] if batches else None


def fps(scene):
    return scene.render.fps / scene.render.fps_base


def _local_path(path):
    return bpy.path.relpath(str(path)) if bpy.data.filepath else str(path)


def opened(settings, source):
    """Actualiser les choix. Ce chargement ne touche ni aux pistes ni au montage."""
    settings.path = _local_path(source.path)
    settings.title = source.title
    settings.digest = source.digest
    settings.acting_signature = source.signature
    settings.shifts = sum(g.active for g in source.directions.values())
    settings.directions = sum(g.explicit for g in source.directions.values())
    settings.acting_notes = "\n".join(source.warnings)
    settings.frames = source.timeline["frames"]
    settings.fps = source.fps
    settings.duration = source.duration
    settings.lines = len(source.timeline["lines"])
    settings.proposals = len(source.suggestions)
    settings.has_partner = source.partner_available
    for link in settings.links:
        link.present = False
    for i, code in enumerate(source.roles):
        link = next((r for r in settings.links if r.code == code), None)
        if link is None:
            link = settings.links.add()
            link.code = code
            link.paper = code if code in NAMES else tuple(NAMES)[i % len(NAMES)]
        link.display = source.names[code]
        link.present = True


def load(scene, path):
    settings = scene.ps_atelier
    source = read(bpy.path.abspath(str(path)), audio=settings.audio, suggestions=settings.partner)
    opened(settings, source)
    return source


def reread(settings):
    check(settings.path and settings.digest, "Ouvrez le fichier Bouches/timeline.json.")
    source = read(bpy.path.abspath(settings.path), audio=settings.audio, suggestions=settings.partner)
    check(source.digest == settings.digest, "Ce fichier a changé. Cliquez sur « Relire » avant de remplacer le calage.")
    check(not settings.acting_signature or settings.acting_signature == source.signature,
          "Le jeu de la scène a changé. Cliquez sur « Relire » avant de recaler les gestes.")
    return source


def _channels(action, slot):
    if action:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    if slot is None or bag.slot == slot:
                        for curve in bag.fcurves:
                            yield curve.data_path, curve.array_index


def _track_for(anim, action, token):
    if not action or not anim:
        return None
    check(action.get(TAG) == token, f"L’action « {action.name} » a été réaffectée. Vérifiez les pistes NLA.")
    candidates = [t for t in anim.nla_tracks if any(s.action == action for s in t.strips)]
    if not candidates:
        return None
    check(len(candidates) == 1 and all(s.action == action for s in candidates[0].strips),
          f"La piste « {action.name} » a été divisée ou mélangée. Isolez ses bandes NLA.")
    return candidates[0]


def _slot(action, handle):
    return next((s for s in action.slots if s.handle == handle), None)


@dataclass
class Existing:
    record: object
    owner: object
    main: object
    base: object
    original: object
    initial: dict


def _previous(scene, batch):
    found = {}
    if not batch:
        return found
    check(not any(other != scene and active(other) and active(other).token == batch.token
                  for other in bpy.data.scenes),
          "Ce calage est partagé par deux scènes. Travaillez sur un fichier contenant une seule version du plateau.")
    for record in batch.records:
        host = Host(record.obj, record.kind, record.material)
        # Le maillage a pu être remplacé sur l’objet depuis le premier calage.
        # Dans ce cas, ne jamais restaurer les anciennes valeurs sur les nouvelles clés.
        owner = record.key_owner if record.kind == "KEY" and record.key_owner else host.owner
        if not owner:
            continue
        if record.kind == "KEY":
            check(not any(o != host.obj and keys_for(o) == owner for o in bpy.data.objects),
                  "Les clés du calage sont maintenant partagées. Rendez les données indépendantes avant la reprise.")
        elif record.kind == "TREE":
            check(not any(o != host.obj and any(s.material == record.material for s in o.material_slots)
                          for o in bpy.data.objects),
                  "Le matériau du calage est maintenant partagé. Rendez-le indépendant avant la reprise.")
        if host.obj:
            check(len(host.obj.users_scene) <= 1 and (not host.obj.users_scene or scene in host.obj.users_scene),
                  f"{host.obj.name} appartient à une autre scène. Vérifiez le lien avant de revenir au jeu d’origine.")
        anim = owner.animation_data
        check(not anim or not anim.use_tweak_mode, "Sortez du mode d’édition de bande NLA avant de continuer.")
        main = _track_for(anim, record.main, batch.token)
        base = _track_for(anim, record.base, batch.token)
        original = None
        if record.original:
            tracks = anim.nla_tracks if anim else ()
            original = next((t for t in tracks if t.name == record.original_track), None)
            check(original and len(original.strips) == 1 and original.strips[0].action == record.original
                  and _slot(record.original, record.original_slot),
                  "La piste de l’action d’origine a changé. Rétablissez-la avant de remplacer le calage.")
            check(not anim.action, "Une nouvelle action est active sur la bouche. Rangez-la dans la NLA avant de poursuivre.")
        initial = {tuple(key): val for key, val in json.loads(record.initial)}
        found[owner] = Existing(record, owner, main, base, original, initial)
    return found


@dataclass
class Prepared:
    plan: object
    previous: object
    initial: dict
    original: object
    original_slot: object
    animated: set
    fields: list


def _prepare(plan, old):
    owner = plan.host.owner
    anim = owner.animation_data
    fields = [(f.path(owner), f) for f in plan.fields]
    relevant = {address for address, field in fields}
    check(len(relevant) == len(fields), "Deux commandes visent le même canal de bouche.")
    base = {}
    for address, field in fields:
        value = old.initial.get(field.spec) if old else None
        if value is None:
            value = Field.get(owner, field.spec)
        check(type(value) in (int, float) and math.isfinite(value), f"Valeur initiale invalide sur {owner.name}.")
        base[field.spec] = value
    animated = set()
    original, slot = None, None
    if anim:
        check(not anim.use_tweak_mode and anim.use_nla and not any(tr.is_solo for tr in anim.nla_tracks),
              f"Réactivez la NLA de {owner.name} sans piste solo ni bande en édition.")
        for driver in anim.drivers:
            check((driver.data_path, driver.array_index) not in relevant,
                  f"Un pilote commande déjà {plan.label}. Liez plutôt sa propriété de contrôle.")
        for tr in anim.nla_tracks:
            if tr.mute or (old and tr in (old.main, old.base)):
                continue
            for st in tr.strips:
                if not st.mute:
                    animated.update(_channels(st.action, st.action_slot))
        if anim.action and relevant.intersection(_channels(anim.action, anim.action_slot)):
            check(anim.action_slot and anim.action_extrapolation == "HOLD"
                  and anim.action_blend_type == "REPLACE" and abs(anim.action_influence - 1) < 1e-6,
                  f"L’action de {owner.name} a un mélange particulier. Rangez-la dans la NLA avant de lier ce rôle.")
            original, slot = anim.action, anim.action_slot
            animated.update(_channels(original, slot))
    return Prepared(plan, old, base, original, slot, animated & relevant, fields)


def _points(values, start, linear):
    """Éliminer seulement les valeurs redondantes sur une portion constante."""
    last = len(values) - 1
    for k, value in enumerate(values):
        if k in (0, last) or values[k - 1] != value or (linear and k < last and values[k + 1] != value):
            yield start + k, value


def _fingerprint(action):
    """Les clés et leurs interpolations, indépendamment de la sélection dans l’éditeur."""
    digest = hashlib.sha256()
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    attrs = (curve.data_path, curve.array_index, curve.mute, curve.extrapolation,
                             tuple(m.type for m in curve.modifiers))
                    digest.update(repr(attrs).encode("utf8"))
                    for key in curve.keyframe_points:
                        digest.update(repr((key.co[:], key.interpolation)).encode("ascii"))
    return digest.hexdigest()


def _keep_edits(action):
    if action and action.get(REFERENCE) and action.get(REFERENCE) != _fingerprint(action):
        # Une correction de l’animateur reste disponible sans superposer deux
        # prises sur la NLA. Les actions non retouchées restent jetables.
        action.use_fake_user = True
        action.name = short("Reprise · " + action.name)
        del action[TAG]
        del action[REFERENCE]
        return 1
    return 0


def _action(batch, prep, curves, label):
    owner = prep.plan.host.owner
    action = bpy.data.actions.new(short(f"PS · {prep.plan.label}{label}"))
    action[TAG] = batch.token
    action["role"] = prep.plan.role
    action["montage"] = batch.source_id
    slot = action.slots.new(id_type=owner.id_type, name=short(owner.name, 56))
    layer = action.layers.new("Cuenima Studio")
    bag = layer.strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    for (path, index), points, linear in curves:
        fc = bag.fcurves.new(path, index=index)
        kp = fc.keyframe_points
        kp.add(len(points))
        kp.foreach_set("co", [x for pair in points for x in pair])
        mode = "LINEAR" if linear else "CONSTANT"
        for key in kp:
            key.interpolation = mode
            key.select_control_point = False
        fc.update_autoflags(owner)
        fc.update()
    action[REFERENCE] = _fingerprint(action)
    return action, slot


def _new_track(anim, name, staged):
    tracks = anim.nla_tracks
    track = tracks.new(prev=tracks[-1]) if len(tracks) else tracks.new()
    staged.append((anim, track))
    track.name = short(name)
    track.mute = True
    track.select = False
    return track


def _segment(track, action, slot, a, z, hold=False):
    # z est exclue. Une bande d’une seule image reçoit une demi-image de longueur.
    end = max(a + .5, z - 1)
    strip = track.strips.new(track.name, math.floor(a), action)
    strip.action_slot = slot
    strip.use_sync_length = False
    strip.extrapolation = "HOLD" if hold else "NOTHING"
    strip.blend_type = "REPLACE"
    strip.action_frame_end = end
    strip.action_frame_start = a
    strip.scale = 1
    strip.frame_start_raw = a
    strip.frame_end_raw = end
    strip.select = False
    check(abs(strip.frame_start - a) < 1e-4 and abs(strip.frame_end - end) < 1e-4,
          "Une bande NLA ne tient pas dans la plage demandée.")
    return strip


def _stage_target(batch, prep, staged, parked, created):
    old, host = prep.previous, prep.plan.host
    owner = host.owner
    record = batch.records.add()
    record.obj, record.kind, record.material = host.obj, host.kind, host.material
    if host.kind == "KEY":
        record.key_owner = owner
    record.gesture = prep.plan.gesture
    record.initial = json.dumps(list(prep.initial.items()), ensure_ascii=False)
    if not owner.animation_data:
        created.append(owner)
    record.anim_created = old.record.anim_created if old else not owner.animation_data
    anim = owner.animation_data_create()
    if old and old.original:
        record.original = old.record.original
        record.original_slot = old.record.original_slot
        record.original_track = old.record.original_track
    elif prep.original:
        action = prep.original
        track = _new_track(anim, f"PS · Original · {batch.token[:8]}", staged)
        a, z = action.curve_frame_range
        _segment(track, action, prep.original_slot, a, z + 1, hold=True)
        record.original = action
        record.original_slot = prep.original_slot.handle
        record.original_track = track.name
        parked.append((anim, action, prep.original_slot))
    curves, defaults = [], []
    start, end = batch.start, batch.end
    n = end - start + 1
    enabled = bytearray(n)
    for a, z in prep.plan.intervals:
        enabled[a - start:z - start] = b"\1" * (z - a)
    for address, field in prep.fields:
        check(len(field.values) == n, "Nombre de poses incohérent.")
        initial = prep.initial[field.spec]
        if prep.animated:
            points = list(_points(field.values, start, field.linear))
            if address not in prep.animated:
                defaults.append((address, [(start, initial), (end + 1, initial)], False))
        else:
            # Sans autres courbes sur ces canaux, une seule bande suffit.
            # Les deux images de garde restaurent la pose hors montage.
            raw = [initial] + [v if enabled[k] else initial for k, v in enumerate(field.values)] + [initial]
            points = list(_points(raw, start - 1, field.linear))
        curves.append((address, points, field.linear))
    if defaults:
        record.base, slot = _action(batch, prep, defaults, " · Repos")
        track = _new_track(anim, f"PS · {prep.plan.label} · Repos", staged)
        _segment(track, record.base, slot, start, end + 2, hold=True)
    record.main, slot = _action(batch, prep, curves, "")
    track = _new_track(anim, f"PS · {prep.plan.label}", staged)
    if prep.animated:
        for a, z in prep.plan.intervals:
            _segment(track, record.main, slot, a, z)
    else:
        _segment(track, record.main, slot, start - 1, end + 2, hold=True)


def _channel(seq, start, end):
    occupied = {s.channel for s in seq.strips if s.frame_final_start < end + 1 and s.frame_final_end > start}
    for channel in range(1, 129):
        state = seq.channels[channel] if channel < len(seq.channels) else None
        if channel not in occupied and (not state or not (state.mute or state.lock)):
            return channel
    raise Problem("Aucun canal libre dans le séquenceur pour Mix.wav.")


def _stage_audio(scene, batch, source):
    if not source.audio:
        return None
    seq = scene.sequence_editor_create()
    check(not seq.meta_stack, "Sortez du méta-strip dans le séquenceur avant de lancer le calage.")
    index = _channel(seq, batch.start, batch.end)
    sound = bpy.data.sounds.load(str(source.audio), check_existing=False)
    check(sound is not None and sound.users == 0, "Blender n’a pas chargé un exemplaire indépendant du son.")
    sound[TAG] = batch.token
    batch.sound = sound
    sound.name = short(f"PS · {source.title} · Mix")
    sound.pack()
    check(sound.packed_file and sound.packed_file.size == source.audio.stat().st_size, "Impossible d’intégrer Mix.wav au fichier.")
    # Les octets sont embarqués. Ne pas exposer le chemin absolu du poste d’origine.
    sound.filepath = f"//Medias/PS-{batch.token[:12]}.wav"
    # Dans 4.5.9, new_sound conserve aussi le chemin initial dans le séquenceur,
    # même une fois le son empaqueté. Créer le conteneur dans le dossier du
    # .blend et lui affecter le bloc Son évite cette dépendance supplémentaire.
    strip = seq.strips.new_sound(short(f"PS · {source.title}"), "//", index, batch.start)
    strip[TAG] = batch.token
    strip.mute = True
    placeholder = strip.sound
    strip.sound = sound
    if placeholder and not placeholder.users:
        bpy.data.sounds.remove(placeholder)
    # Recalcul local de la durée après liaison, sans retoucher la cadence de scène.
    strip.animation_offset_start = 0
    check(abs(strip.frame_duration - (batch.end - batch.start + 1)) <= 1, "La bande son ne suit pas la durée du montage.")
    # Audaspace arrondit au plus proche. La chronologie conserve la dernière image partielle.
    strip.frame_final_end = batch.end + 1
    strip.show_waveform = True
    strip.select = False
    return strip


def _stage_marks(scene, batch, data, settings):
    # Les fermetures restent accessibles avec les flèches du panneau, même si
    # on choisit de ne pas surcharger la ligne de temps de marqueurs P, B, M.
    for frame, finish, kind, title, detail, role, number in data.cues(settings.words, True):
        cue = batch.cues.add()
        cue.frame, cue.finish, cue.kind = frame, finish, kind
        cue.title, cue.detail, cue.role, cue.number = title, detail, role, number
        if kind in ("Jeu", "Écoute", "Bascule", "Réaction", "Geste vocal") and not settings.game:
            continue
        if kind == "Fermeture" and not settings.closures:
            continue
        marker = scene.timeline_markers.new(short(title), frame=frame)
        marker[TAG] = batch.token
        marker["role"] = role
        marker["type"] = kind
        marker["indication"] = detail
        marker["replique"] = number
        marker.select = False


def _remove_media(scene, token):
    for marker in list(scene.timeline_markers):
        if marker.get(TAG) == token:
            if marker.camera:
                del marker[TAG]  # Une caméra du monteur a repris le marqueur.
            else:
                # Le retrait RNA seul laisse les propriétés du marqueur allouées dans Blender 4.5.
                marker.id_properties_clear()
                scene.timeline_markers.remove(marker)
    seq = scene.sequence_editor
    if seq:
        for strip in list(seq.strips):
            if strip.get(TAG) != token:
                continue
            if strip.type == "SOUND" and (not strip.sound or strip.sound.get(TAG) == token):
                seq.strips.remove(strip)
            else:
                del strip[TAG]


def _empty(owner):
    anim = owner.animation_data
    if anim and not anim.action and not anim.drivers and not anim.nla_tracks:
        owner.animation_data_clear()


def _purge(token):
    """Enlever seulement nos médias et actions sans utilisateur restant."""
    for group in (bpy.data.actions, bpy.data.sounds):
        for item in list(group):
            if item.users == 0 and item.get(TAG) == token:
                group.remove(item)


def _retire(scene, batch, old, current):
    saved = 0
    for owner, former in old.items():
        anim = owner.animation_data
        if anim:
            for track in (former.main, former.base):
                if track:
                    anim.nla_tracks.remove(track)
            if owner not in current and former.original:
                anim.action = former.record.original
                anim.action_slot = _slot(former.record.original, former.record.original_slot)
                anim.nla_tracks.remove(former.original)
        for spec, value in former.initial.items():
            if owner in current and spec in current[owner].initial:
                continue
            try:
                Field.set(owner, spec, value)
            except (AttributeError, KeyError, IndexError, TypeError, RuntimeError):
                # Un utilisateur a pu supprimer volontairement une forme ou un nœud.
                pass
        if former.record.anim_created and owner not in current:
            _empty(owner)
        saved += _keep_edits(former.record.main) + _keep_edits(former.record.base)
        owner.update_tag()
    token = batch.token
    _remove_media(scene, token)
    if batch.seq_created and scene.sequence_editor and not scene.sequence_editor.strips:
        scene.sequence_editor_clear()
    scene.ps_atelier.batches.remove(0)
    _purge(token)
    return saved


def _refresh(scene):
    scene.frame_set(scene.frame_current, subframe=scene.frame_subframe)


def remove(scene):
    batch = active(scene)
    check(batch, "Aucun calage Cuenima Studio à retirer.")
    old = _previous(scene, batch)
    restore = batch.original_end if scene.frame_end == batch.applied_end else scene.frame_end
    saved = _retire(scene, batch, old, {})
    scene.frame_end = max(scene.frame_start, restore)
    _refresh(scene)
    return saved


def toggle_gestures(scene):
    """Comparer avec et sans mouvements, même hors du dossier de fabrication."""
    batch = active(scene)
    check(batch and any(record.gesture for record in batch.records),
          "Le calage ne comporte aucun mouvement de visage.")
    previous = _previous(scene, batch)
    targets = [old for old in previous.values() if old.record.gesture]
    off = not batch.gestures_off
    for old in targets:
        for track in (old.main, old.base):
            if track:
                track.mute = off
        if off:
            for spec, value in old.initial.items():
                try:
                    Field.set(old.owner, spec, value)
                except (AttributeError, IndexError, KeyError, RuntimeError, TypeError):
                    pass
        old.owner.update_tag()
    batch.gestures_off = off
    _refresh(scene)


def _plans(scene, settings, data, notes):
    from .plateau import gestures
    result, roles = [], 0
    for link in settings.links:
        if not link.present or not link.active or link.code not in data.tracks:
            continue
        target = mouth(scene, link, data, notes, settings.preserve)
        result.append(target)
        roles += 1
        if settings.gestures:
            for movement in gestures(scene, link, data, notes):
                movement.gesture = True
                result.append(movement)
    check(roles, "Associez un rôle à un objet ou créez un nouveau plateau papier.")
    return result, roles


def apply(scene, source=None):
    """Stage réversible puis remplacement. Aucun chargement de code dans la création."""
    settings = scene.ps_atelier
    source = source or reread(settings)
    check(scene.is_editable and not scene.library, "La scène doit être locale et modifiable.")
    data = clip(source, settings.start, fps(scene))
    notes = list(source.warnings)
    if source.fps != data.fps and abs(source.fps - data.fps) > 1e-6:
        notes.append(f"Conversion de {source.fps:g} à {data.fps:g} i/s")
    if data.lost:
        notes.append(f"{data.lost} fermeture(s) trop brève(s) pour cette cadence")
    plans, roles = _plans(scene, settings, data, notes)
    before = active(scene)
    previous = _previous(scene, before)
    current = {}
    for plan in plans:
        plan.host.check(scene)
        owner = plan.host.owner
        check(owner not in current, f"Deux rôles ou gestes visent le même objet • {plan.host.obj.name}.")
        current[owner] = _prepare(plan, previous.get(owner))
    seq_was_absent = not scene.sequence_editor
    original_end = before.original_end if before and scene.frame_end == before.applied_end else scene.frame_end
    wanted_end = data.end if settings.fit else max(original_end, data.end) if settings.extend else original_end
    check(wanted_end >= scene.frame_start, "La fin du mix précède le début de la scène. Ajustez l’image de départ.")
    if wanted_end < data.end:
        notes.append(f"Le calage se termine à l’image {data.end}, après la fin de la scène")
    if source.audio and scene.sequence_editor:
        other = [st for st in scene.sequence_editor.strips if st.type == "SOUND" and not st.mute
                 and (not before or st.get(TAG) != before.token)
                 and st.frame_final_start < data.end + 1 and st.frame_final_end > data.start]
        if other:
            notes.append("D’autres sons jouent en même temps dans le séquenceur")
    batch = settings.batches.add()
    token = batch.token = uuid.uuid4().hex
    batch.title = source.title
    batch.source_id = str(source.timeline["id"])
    batch.digest = source.digest
    batch.acting_signature = source.signature
    batch.start, batch.end, batch.fps = data.start, data.end, data.fps
    batch.original_end, batch.applied_end = original_end, wanted_end
    batch.seq_created = bool((source.audio and seq_was_absent) or (before and before.seq_created))
    batch.notes = "\n".join(notes)
    batch.info = f"{roles} rôle{'s' if roles > 1 else ''} · {data.start}–{data.end} · {data.fps:g} i/s"
    staged, parked, created = [], [], []
    try:
        for prep in current.values():
            _stage_target(batch, prep, staged, parked, created)
        soundstrip = _stage_audio(scene, batch, source)
        _stage_marks(scene, batch, data, settings)
        for anim, action, slot in parked:
            anim.action = None
        for anim, track in staged:
            track.mute = False
        if soundstrip:
            soundstrip.mute = False
    except Exception:
        for anim, action, slot in parked:
            anim.action = action
            anim.action_slot = slot
        for anim, tr in reversed(staged):
            anim.nla_tracks.remove(tr)
        for owner in created:
            _empty(owner)
        _remove_media(scene, token)
        if seq_was_absent and scene.sequence_editor and not scene.sequence_editor.strips:
            scene.sequence_editor_clear()
        settings.batches.remove(len(settings.batches) - 1)
        _purge(token)
        _refresh(scene)
        raise
    if before:
        saved = _retire(scene, before, previous, current)
        if saved:
            notes.append(f"{saved} action(s) retouchée(s) conservée(s) sous « Reprise »")
            active(scene).notes = "\n".join(notes)
    settings.proposals = len(source.suggestions)
    settings.has_partner = source.partner_available
    settings.title = source.title
    settings.acting_signature = source.signature
    for link in settings.links:
        if link.code in source.names:
            link.display = source.names[link.code]
    scene.frame_end = max(scene.frame_start, wanted_end)
    if settings.fit and scene.frame_current > wanted_end:
        scene.frame_set(data.start)
    else:
        _refresh(scene)
    return active(scene)

