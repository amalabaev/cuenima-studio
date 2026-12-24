# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Des canaux RNA explicites, toujours résolus à partir de l’objet lié au rôle."""

from dataclasses import dataclass
import json
import math
import unicodedata

import bpy

from .source import ORDER, ONE_FACE, Problem, check


def _slug(name):
    return "".join(c for c in unicodedata.normalize("NFKD", name).casefold() if c.isalnum())


ALIASES = {
    "x": ("repos", "sil", "silence", "rest", "neutral"),
    "b": ("pbm", "mbp", "bmp", "p", "m", "pp", "ferme", "fermee", "close", "closed", "mouthclose"),
    "f": ("fv", "ff", "v"), "s": ("sz", "ss", "z"), "l": ("ll", "tongue"),
    "a": ("aa", "ah", "aaa"), "e": ("eh", "ey"), "i": ("ih", "ee", "ii"),
    "u": ("ou", "uu", "oo"), "o": ("oh",), "r": ("rr",), "n": ("nasal", "an"),
    "d": ("tdn", "td", "dd", "t"), "j": ("ch", "sh"), "h": ("souffle", "breath"),
}
JAW = ("jawopen", "ouverture", "open", "ouvrir", "mouthopen", "machoire", "ouverturebouche")
FAMILY = {
    "f": "side", "s": "ifed", "l": "deai", "a": "neo", "e": "ian", "i": "esf",
    "u": "ojh", "o": "unra", "r": "euo", "n": "aeo", "d": "leis", "j": "usr", "h": "uef",
}


def keys_for(obj):
    return getattr(getattr(obj, "data", None), "shape_keys", None)


def default_keys(link):
    keys = keys_for(link.target)
    names = {}
    if keys:
        for key in list(keys.key_blocks)[1:]:
            text = _slug(key.name)
            names[text] = key.name
            for prefix in ("viseme", "bouche", "mouth", "pose", "ph", "vis", "v"):
                if text.startswith(prefix) and len(text) > len(prefix):
                    names.setdefault(text[len(prefix):], key.name)
    for phoneme in ORDER:
        aliases = (phoneme, *ALIASES[phoneme])
        setattr(link, "v_" + phoneme, next((names[k] for k in aliases if k in names), ""))
    link.jaw = next((names[k] for k in JAW if k in names), "")


def auto_link(link, obj):
    check(obj is not None, "Sélectionnez un personnage ou sa bouche.")
    link.target = obj
    mat = obj.active_material
    mod = next((m for m in obj.modifiers if m.type == "UV_WARP" and m.name == "Pose"), None)
    node = mat.node_tree.nodes.get("Pose") if mat and mat.use_nodes else None
    if mod or node:
        link.mode = "UV"
        link.control = "Pose"
    elif keys_for(obj):
        link.mode = "SHAPE"
        default_keys(link)
    else:
        link.mode = "RIG"
        link.bone = ""
        q = next((k for k in ("viseme", "atlas", "ouverture") if k in obj), "viseme")
        link.prop = q
        link.rig = {"viseme": "INDEX", "atlas": "TILE", "ouverture": "OPEN"}[q]
    link.active = True


@dataclass
class Host:
    obj: object
    kind: str = "OBJECT"
    material: object = None

    @property
    def owner(self):
        if self.kind == "KEY":
            return keys_for(self.obj)
        if self.kind == "TREE":
            return self.material.node_tree if self.material else None
        return self.obj

    def check(self, scene):
        check(self.obj and scene.objects.get(self.obj.name) == self.obj, "La bouche liée n’appartient pas à cette scène.")
        check(len(self.obj.users_scene) == 1, f"{self.obj.name} est partagé entre plusieurs scènes. Rendez-le indépendant.")
        owner = self.owner
        check(owner and self.obj.is_editable and owner.is_editable and not owner.library,
              f"La cible de {self.obj.name} doit être locale et modifiable.")
        if self.kind == "KEY":
            check(len([o for o in bpy.data.objects if o.data == self.obj.data]) == 1,
                  f"{self.obj.name} partage ses clés avec un autre objet. Rendez les données indépendantes.")
        if self.kind == "TREE":
            users = [o for o in bpy.data.objects if any(s.material == self.material for s in o.material_slots)]
            check(users == [self.obj] and self.material.is_editable,
                  "Le matériau de bouche doit appartenir à ce seul personnage.")


@dataclass
class Field:
    """Un seul canal, identifié sans chemin RNA arbitraire fourni par le JSON."""
    spec: tuple
    values: list
    linear: bool = False

    @staticmethod
    def access(owner, spec):
        kind, label, axis = spec
        if kind == "UV":
            return owner.modifiers[label], "offset", axis
        if kind == "POSE":
            return owner.nodes[label].inputs[1], "default_value", axis
        if kind == "KEY":
            return owner.key_blocks[label], "value", None
        if kind == "PROP":
            return owner.pose.bones[axis] if axis else owner, label, None
        if kind == "ROT":
            return owner, "delta_rotation_euler", axis
        if kind == "LOC":
            return owner, "delta_location", axis
        raise Problem("Type de canal inconnu.")

    @staticmethod
    def get(owner, spec):
        obj, member, idx = Field.access(owner, spec)
        if spec[0] == "PROP":
            return obj[member]
        raw = getattr(obj, member)
        return raw if idx is None else raw[idx]

    @staticmethod
    def set(owner, spec, value):
        obj, member, idx = Field.access(owner, spec)
        if spec[0] == "PROP":
            if member in obj:
                obj[member] = value
        elif idx is None:
            setattr(obj, member, value)
        else:
            getattr(obj, member)[idx] = value

    def path(self, owner):
        obj, member, idx = self.access(owner, self.spec)
        if self.spec[0] == "PROP":
            prefix = obj.path_from_id() if obj != owner else ""
            return prefix + '["' + bpy.utils.escape_identifier(member) + '"]', 0
        return obj.path_from_id(member), idx or 0


@dataclass
class Plan:
    host: Host
    fields: list
    intervals: list
    label: str
    role: str
    gesture: bool = False


def offsets(tiles, columns, rows):
    return ([(k % columns) / columns for k in tiles], [1 - (k // columns + 1) / rows for k in tiles])


def uv_fields(tiles, columns=17, rows=14, control="Pose", kind="UV"):
    return [Field((kind, control, j), vals) for j, vals in enumerate(offsets(tiles, columns, rows))]


def _keep_expression(scene, host, fields, data, tiles):
    """Relire l’action originale par emplacement, y compris après une reprise."""
    owner = host.owner
    anim = owner.animation_data
    batch = scene.ps_atelier.batches[0] if scene.ps_atelier.batches else None
    backup = next((r for r in batch.records if r.obj == host.obj and r.kind == host.kind
                   and r.material == host.material), None) if batch else None
    initial = {tuple(key): val for key, val in json.loads(backup.initial)} if backup else {}
    action = anim.action if anim else None
    slot = anim.action_slot_handle if action else None
    if backup and backup.original:
        action, slot = backup.original, backup.original_slot
    addresses = [f.path(owner) for f in fields]
    values = [initial.get(f.spec, Field.get(owner, f.spec)) for f in fields]
    curves = {}
    if action:
        curves = {(fc.data_path, fc.array_index): fc for layer in action.layers for strip in layer.strips
                  for bag in strip.channelbags if bag.slot_handle == slot for fc in bag.fcurves if not fc.mute}
    # Une expression déjà mélangée dans des bandes tierces n’est pas assimilable
    # à l’action simple du plateau d’origine. Ne pas inventer une pose.
    if anim:
        for tr in anim.nla_tracks:
            if tr.mute or (backup and tr.name == backup.original_track):
                continue
            for st in tr.strips:
                if not st.action or st.mute or (backup and st.action in (backup.main, backup.base)):
                    continue
                external = {(fc.data_path, fc.array_index) for layer in st.action.layers for strip in layer.strips
                            for bag in strip.channelbags if bag.slot == st.action_slot for fc in bag.fcurves}
                check(external.isdisjoint(addresses),
                      "Le sourire d’origine est déjà mélangé dans la NLA. Choisissez une expression fixe ou celle du calage.")
    result = []
    for k, tile in enumerate(tiles):
        frame = data.start + k
        u, v = [curves[path].evaluate(frame) if path in curves else values[j] for j, path in enumerate(addresses)]
        old_tile = round(u * 17) + 17 * round(13 - v * 14)
        check(0 <= old_tile < 235, "Un dessin de bouche sort de l’atlas d’origine.")
        result.append(tile % len(ONE_FACE) + len(ONE_FACE) * (old_tile // len(ONE_FACE)))
    return result


def _uv(scene, link, track, data, tone_lips):
    obj = link.target
    name = link.control.strip() or "Pose"
    modifier = obj.modifiers.get(name)
    tiles = track["atlas"]
    if link.expression not in ("SOURCE", "ORIGINAL"):
        block = int(link.expression) * len(ONE_FACE)
        tiles = [n % len(ONE_FACE) + block for n in tiles]
    elif link.expression == "SOURCE" and tone_lips and obj.get("ps_marionnette"):
        from .jeu import with_lips
        tiles = with_lips(data, link.code)
    if modifier and modifier.type == "UV_WARP":
        check(modifier.show_viewport and modifier.show_render,
              f"Le modificateur « {name} » doit être visible en aperçu et au rendu.")
        check(obj.type == "MESH" and obj.data.uv_layers, f"Aucune carte UV sur {obj.name}.")
        check(not modifier.object_from and not modifier.object_to, f"« {name} » reçoit déjà une transformation externe.")
        host, kind = Host(obj), "UV"
    else:
        material = obj.active_material
        node = material.node_tree.nodes.get(name) if material and material.use_nodes else None
        check(node and node.type == "VECT_MATH" and node.operation == "ADD" and not node.inputs[1].is_linked
              and node.outputs[0].is_linked,
              f"Il manque le modificateur UV ou le nœud Addition « {name} » sur {obj.name}.")
        host, kind = Host(obj, "TREE", material), "POSE"
    if link.expression == "ORIGINAL":
        tiles = _keep_expression(scene, host, uv_fields([], control=name, kind=kind), data, tiles)
    return host, uv_fields(tiles, control=name, kind=kind)


def _shape(link, track, notes):
    obj = link.target
    keys = keys_for(obj)
    check(keys and keys.use_relative, f"{obj.name} doit avoir des clés de forme relatives.")
    check(not getattr(obj, "show_only_shape_key", False), f"Désactivez l’épinglage des clés de {obj.name}.")
    mapping = {p: getattr(link, "v_" + p) for p in ORDER if getattr(link, "v_" + p)}
    used = set(mapping.values())
    if link.jaw:
        check(link.jaw not in used, "La clé d’ouverture ne peut pas aussi recevoir une pose.")
        used.add(link.jaw)
    check(link.jaw or set(mapping) - {"x", "b"}, f"Associez au moins une clé d’ouverture sur {obj.name}.")
    for name in used:
        key = keys.key_blocks.get(name)
        check(key and key != keys.reference_key, f"Clé absente ou clé de base • {obj.name} / {name}.")
        check(not key.mute and not key.lock_shape, f"La clé « {name} » est désactivée ou verrouillée.")
        check(key.slider_min <= 0 and key.slider_max >= 1, f"La plage de « {name} » doit couvrir 0 à 1.")
    approximate = []
    if mapping and (set(mapping) - {"x", "b"}):
        for p in ORDER:
            if p not in mapping and p not in "xb" and p in track["ph"]:
                nearest = next((code for code in FAMILY[p] + "aeiounflsrdjh" if code in mapping), None)
                if nearest and link.approximate:
                    mapping[p] = mapping[nearest]
                    approximate.append(p)
        if approximate:
            notes.append(f"{link.display} · poses rapprochées pour {' '.join(approximate).upper()}")
        missing = sorted(set(track["ph"]) - set(mapping) - {"x", "b"})
        if missing:
            notes.append(f"{link.display} · sans forme dédiée pour {' '.join(missing).upper()}")
    fields = []
    for name in sorted(used):
        if name == link.jaw:
            vals = [min(1., max(0., val * link.gain)) for val in track["open"]]
        else:
            vals = [1. if mapping.get(code) == name else 0. for code in track["ph"]]
        fields.append(Field(("KEY", name, 0), vals, name == link.jaw))
    return Host(obj, "KEY"), fields


def _rig(link, track):
    obj = link.target
    if link.bone:
        check(obj.type == "ARMATURE" and obj.pose.bones.get(link.bone), f"Os introuvable • {link.bone}.")
        holder = obj.pose.bones[link.bone]
    else:
        holder = obj
    check(link.prop and link.prop in holder, f"Propriété absente • {holder.name} / {link.prop}.")
    current = holder[link.prop]
    check(type(current) in (int, float) and math.isfinite(current), "Le contrôleur doit être un entier ou un réel.")
    if link.rig == "OPEN":
        check(type(current) is float, "L’ouverture nécessite une propriété décimale.")
        vals = [min(1., max(0., val * link.gain)) for val in track["open"]]
    elif link.rig == "TILE":
        vals = [tile + link.first for tile in track["atlas"]]
    else:
        order = link.order.lower().strip()
        check(sorted(order) == sorted(ORDER), f"L’ordre des poses doit contenir toutes les lettres de {ORDER}.")
        vals = [order.index(c) + link.first for c in track["ph"]]
    limits = holder.id_properties_ui(link.prop).as_dict()
    check(min(vals) >= limits.get("min", -1e8) and max(vals) <= limits.get("max", 1e8),
          f"La plage de « {link.prop} » ne couvre pas les valeurs de cette prise.")
    return Host(obj), [Field(("PROP", link.prop, link.bone), vals, link.rig == "OPEN")]


def mouth(scene, link, clip, notes, keep_idle=True):
    check(link.target, f"Associez un objet à {link.display} ou décochez ce rôle.")
    track = clip.tracks[link.code]
    if link.mode == "UV":
        settings = scene.ps_atelier
        host, fields = _uv(scene, link, track, clip, settings.gestures and settings.mimics)
    elif link.mode == "SHAPE":
        host, fields = _shape(link, track, notes)
    else:
        host, fields = _rig(link, track)
    host.check(scene)
    intervals = clip.intervals(link.code) if keep_idle else [(clip.start, clip.end + 1)]
    check(intervals, f"Aucune réplique jouée par {link.display}.")
    return Plan(host, fields, intervals, f"{link.display} · Bouche", link.code)

