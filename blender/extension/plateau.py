# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Petit plateau frontal. Les dessins originaux restent dans le plan de la caméra."""

from functools import lru_cache
from pathlib import Path
import json
import math
import uuid

import bpy

from . import animation, appuis, corps, lieux
from .liaisons import Field, Host, Plan, uv_fields
from .source import IDLE, check, short

ART = Path(__file__).resolve().parent / "papier"
S = .01
PUPPET = "ps_marionnette"
PART = "ps_decoupe"
POSTURE = "ps_posture"
PIECE = "ps_piece"


@lru_cache(maxsize=1)
def catalogue():
    with (ART / "catalogue.json").open(encoding="utf-8") as f:
        return json.load(f)


def _color(hexcode):
    rgb = [int(hexcode[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb) + (1.,)


def _xy(info, tile):
    return ((tile % info["C"]) / info["C"], 1 - (1 + tile // info["C"]) / info["R"])


def _eye(grid, x, y, blink):
    return min(range(len(grid)), key=lambda i: 8 * (grid[i][2] - blink) ** 2
               + ((grid[i][0] - x) ** 2 + (grid[i][1] - y) ** 2 if grid[i][2] < 1 else 0))


def _soft_focus(make, connect, sampler, radius):
    """Flou fixe du seul décor. Les treize lectures partagent le PNG intégré."""
    uv = make("UVMap", -1080, 140)
    uv.uv_map = "Patron"
    sampler.extension = "EXTEND"
    connect(uv.outputs[0], sampler.inputs[0])
    total = sampler.outputs[0]
    width, height = sampler.image.size
    # Six paires opposées évitent de décaler les motifs. Aucun bruit animé ni
    # filtre du compositeur qui toucherait les silhouettes au premier plan.
    n = 1
    for i, distance in enumerate((.27, .43, .56, .7, .84, 1.)):
        angle = math.pi * .618033989 * i
        for sign in (-1, 1):
            size = sign * radius * distance
            y = -210 - 60 * (n - 1)
            offset = make("VectorMath", -820, y)
            offset.operation = "ADD"
            offset.inputs[1].default_value = (size * math.cos(angle) / width, size * math.sin(angle) / height, 0)
            connect(uv.outputs[0], offset.inputs[0])
            sample = make("TexImage", -520, y)
            sample.image = sampler.image
            sample.extension = "EXTEND"
            sample.interpolation = "Linear"
            connect(offset.outputs[0], sample.inputs[0])
            add = make("VectorMath", -220, y)
            add.operation = "ADD"
            connect(total, add.inputs[0])
            connect(sample.outputs[0], add.inputs[1])
            total = add.outputs[0]
            offset.hide = sample.hide = add.hide = True
            n += 1
    average = make("VectorMath", 55, y)
    average.operation = "SCALE"
    average.inputs["Scale"].default_value = 1 / n
    connect(total, average.inputs[0])
    return average.outputs[0]


class Builder:
    """Inventaire strict des blocs créés, pour pouvoir défaire un montage interrompu."""

    def __init__(self):
        self.created = []
        self.materials = {}

    def keep(self, group, item):
        self.created.append((group, item))
        return item

    def abort(self):
        for group, item in reversed(self.created):
            try:
                group.remove(item, do_unlink=True)
            except ReferenceError:
                pass

    def collection(self, scene, label):
        col = self.keep(bpy.data.collections, bpy.data.collections.new(short(label)))
        scene.collection.children.link(col)
        return col

    def obj(self, group, name, payload=None, parent=None, pos=(0., 0., 0.)):
        obj = self.keep(bpy.data.objects, bpy.data.objects.new(short(name), payload))
        group.objects.link(obj)
        if parent:
            obj.parent = parent
        obj.location = pos
        if not payload:
            obj.empty_display_type = "PLAIN_AXES"
            obj.empty_display_size = .05
        return obj

    def material(self, image=None, color=None, strength=1., blur=0.):
        key = (image, color, strength, blur)
        if key in self.materials:
            return self.materials[key]
        label = image or color
        mat = self.keep(bpy.data.materials, bpy.data.materials.new("Papier · " + label))
        mat.use_nodes = True
        tree = mat.node_tree
        tree.nodes.clear()

        def make(typ, x, y):
            node = tree.nodes.new("ShaderNode" + typ)
            node.location = (x, y)
            return node

        connect = tree.links.new
        output = make("OutputMaterial", 560, 0)
        emission = make("Emission", 80, 150)
        emission.inputs[1].default_value = strength
        if image:
            path = ART / (image + ".png")
            im = self.keep(bpy.data.images, bpy.data.images.load(str(path), check_existing=False))
            im.pack()
            check(im.packed_file and im.packed_file.size == path.stat().st_size, f"Impossible d’intégrer le dessin {image}.")
            im.filepath_raw = "//Medias/" + image + ".png"
            for packed in im.packed_files:
                packed.filepath = im.filepath_raw
            sampler = make("TexImage", -520, 140)
            sampler.image = im
            sampler.extension = "CLIP"
            sampler.interpolation = "Linear"
            rgb = _soft_focus(make, connect, sampler, blur) if blur else sampler.outputs[0]
            connect(rgb, emission.inputs[0])
            if image != "Cuisine" and not blur:
                # Transparence déterministe sous Cycles. Le dessin porte son éclairage.
                mat.surface_render_method = "BLENDED"
                inv = make("Math", -210, -130)
                inv.operation = "SUBTRACT"
                inv.inputs[0].default_value = 1
                transparent = make("BsdfTransparent", 80, -90)
                add = make("AddShader", 330, 50)
                connect(sampler.outputs[1], emission.inputs[1])
                connect(sampler.outputs[1], inv.inputs[1])
                connect(inv.outputs[0], transparent.inputs[0])
                connect(transparent.outputs[0], add.inputs[1])
                connect(emission.outputs[0], add.inputs[0])
                connect(add.outputs[0], output.inputs["Surface"])
            else:
                connect(emission.outputs[0], output.inputs["Surface"])
            tree.nodes.active = sampler
        else:
            mat.diffuse_color = _color(color)
            emission.inputs[0].default_value = _color(color)
            connect(emission.outputs[0], output.inputs["Surface"])
        self.materials[key] = mat
        return mat

    def quad(self, group, name, material, coords, uv=(0., 0., 1., 1.), parent=None, pos=(0., 0., 0.)):
        x0, y0, x1, y1 = coords
        mesh = self.keep(bpy.data.meshes, bpy.data.meshes.new(short("Papier · " + name)))
        mesh.from_pydata([(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], [], [(0, 1, 2, 3)])
        mesh.update()
        u0, v0, u1, v1 = uv
        chart = mesh.uv_layers.new(name="Patron")
        for cell, xy in zip(chart.data, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
            cell.uv = xy
        mesh.materials.append(material)
        obj = self.obj(group, name, mesh, parent, pos)
        obj.visible_shadow = False
        return obj

    def cutout(self, group, name, key, parent=None, pos=(0, 0, 0), tile=None, width=None):
        item = catalogue()[key]
        w, h = item["size"]
        ox, oy = item["origin"]
        scale = item["scale"]
        sx, sy = scale if isinstance(scale, list) else (scale, scale)
        sx, sy = S * sx, S * sy
        if width:
            sx = sy = width / w
            ox, oy = w / 2, h / 2
        coords = (-ox * sx, (oy - h) * sy, (w - ox) * sx, oy * sy)
        uv = (0., 0., 1., 1.)
        grid = item.get("atlas")
        if grid:
            w0, h0, c, rows = (grid[p] for p in ("W", "H", "C", "R"))
            tw, th = (w0 + 6) * c, (h0 + 6) * rows
            uv = (3 / tw, 3 / th, (w0 + 3) / tw, (h0 + 3) / th)
        obj = self.quad(group, name, self.material(image=key), coords, uv, parent, pos)
        obj["Patron"] = key
        if grid:
            mod = obj.modifiers.new("Pose", "UV_WARP")
            mod.uv_layer = "Patron"
            mod.offset = _xy(grid, tile)
        return obj


def add_mouth(scene, link, parent):
    check(parent and scene.objects.get(parent.name) == parent, "Sélectionnez le personnage à équiper.")
    check(parent.is_editable and len(parent.users_scene) == 1, "Le personnage doit être local à cette seule scène.")
    check(abs(parent.matrix_world.determinant()) > 1e-10, "L’échelle du parent est nulle.")
    settings = scene.ps_atelier
    builder = Builder()
    try:
        local = parent.matrix_world.inverted() @ scene.cursor.location
        obj = builder.cutout(scene.collection, f"{link.display} · Bouche 2D", link.paper + "bouche",
                             parent, local, IDLE, settings.size)
        obj.rotation_euler.x = math.pi / 2 if settings.orientation == "XZ" else 0
        link.target, link.mode, link.control, link.active = obj, "UV", "Pose", True
        return obj
    except Exception:
        builder.abort()
        raise


def _camera(builder, scene, group):
    ca = builder.keep(bpy.data.cameras, bpy.data.cameras.new("Cuenima Studio · 9 × 16"))
    obj = builder.obj(group, "Caméra de face", ca, pos=(0, 0, 6))
    ca.type = "ORTHO"
    ca.sensor_fit = "VERTICAL"
    ca.ortho_scale = 512 * S
    ca.clip_start, ca.clip_end = .05, 30
    ca.passepartout_alpha = 1.
    scene.camera = obj
    scene.world = builder.keep(bpy.data.worlds, bpy.data.worlds.new("Toile"))
    scene.world.color = _color("182934")[:3]


def _panel(builder, group, art, index, count, style, telephone=False):
    h = 512 / count
    top = 256 - index * h
    bottom = top - h
    z = .5 * index
    # Un léger débord protège les bords du cadre au filtrage sous-pixel.
    coords = (-146 * S, (bottom - 2) * S, 146 * S, (top + (2 if index == 0 else 0)) * S)
    if style == "KITCHEN":
        u, v, span = {"I": (.01, .91, .71), "L": (.28, .81, .72), "M": (.12, .61, .83)}[art]
        if count == 1:
            u, v, span = 0., 1., 1.
        material = builder.material(image="Cuisine", strength=.96)
        builder.quad(group, f"Cuisine · {index + 1}", material, coords,
                     (u, v - span / count, u + span, v), pos=(0, 0, z))
    elif style in lieux.EPISODES:
        aspect = (coords[2] - coords[0]) / (coords[3] - coords[1])
        uv = lieux.framing(style, art, count, aspect, telephone)
        material = builder.material(image=style.title(), strength=.75 if style == "CHAMBRE" else .83, blur=11.)
        builder.quad(group, f"{lieux.LABELS[style]} · {index + 1}", material, coords, uv, pos=(0, 0, z))
    else:
        shade = {"I": "246362", "L": "B7DCC7", "M": "E1A567"}[art]
        builder.quad(group, f"Fond · {index + 1}", builder.material(color=shade), coords, pos=(0, 0, z))
    if index:
        builder.quad(group, f"Filet · {index}", builder.material(color="182934"),
                     (-146 * S, (top - 1.55) * S, 146 * S, (top + 1.55) * S), pos=(0, 0, z + .35))
        builder.quad(group, f"Liseré · {index}", builder.material(color="FFE9BD"),
                     (-146 * S, (top - .78) * S, 146 * S, (top + .78) * S), pos=(0, 0, z + .351))
    return (top + bottom) / 2, z


def _puppet(builder, scene, link, index, count, center, z):
    art = link.paper
    name = link.display
    cat = catalogue()
    scale = cat[art + "tete"]["scale"]
    pivot = cat["pivots"][art]
    side = 1 if art == "L" else -1
    factor = {1: 1.27, 2: 1.04, 3: .69}[count] * (.92 if art == "M" else 1.)
    dx = -side * {1: 1, 2: 19, 3: 37}[count]
    if count == 1 and art == "I":
        # La couronne de boucles occupe davantage de place du côté droit.
        dx, factor = -4, 1.22
    dy = 10 if count == 1 else center - (61 if art == "M" else 43) * factor
    group = builder.collection(scene, f"{index + 1:02d} · {name}")
    root = builder.obj(group, f"{name} · Personnage", pos=(dx * S, dy * S, z + .04))
    root.scale = (factor, factor, factor)
    tag = uuid.uuid4().hex
    root[POSTURE], root[PIECE], root["ps_nb_roles"] = tag, "racine", count
    head = builder.obj(group, f"{name} · Tête", parent=root, pos=(0, 0, .072))
    head[PUPPET], head[PART] = tag, "tete"
    torso_x, torso_y = corps.TORSO[art]

    def piece(part, suffix, parent, xyz, tile=None):
        obj = builder.cutout(group, f"{name} · {suffix}", art + part, parent, xyz, tile)
        if part in ("oeil0", "oeil1", "sourcil0", "sourcil1", "bouche"):
            obj[PUPPET], obj[PART] = tag, part
        return obj

    if count == 1:
        waist_x, waist_y = corps.WAIST[art]
        piece("bas", "Taille", root, ((torso_x + waist_x) * S, (torso_y - waist_y) * S, .008))
    for j in (0, 1):
        # Pivots de l’épaule et du coude des découpes originales.
        near = j == 1
        sign = -side if near else side
        offset_x, offset_y, upper, lower = {
            "I": (43 if near else 37, 25 if near else 27, 54, 74),
            "L": (52 if near else 41, 23 if near else 26, 56, 77),
            "M": (70 if near else 40, 29 if near else 24, 53, 75),
        }[art]
        shoulder_x = (torso_x + sign * offset_x) * S
        shoulder_y = (torso_y - offset_y) * S
        z_arm = .044 if near else .003
        arm = piece("bras", f"Bras {j + 1}", root, (shoulder_x, shoulder_y, z_arm))
        arm[POSTURE], arm[PIECE] = tag, f"bras{j}"
        arm.rotation_euler.z = sign * .15
        if count == 1:
            elbow_x = shoulder_x + math.sin(arm.rotation_euler.z) * upper * S
            elbow_y = shoulder_y - math.cos(arm.rotation_euler.z) * upper * S
            sleeve = piece("manche", f"Manche {j + 1}", root, (elbow_x, elbow_y, z_arm + .003))
            sleeve[POSTURE], sleeve[PIECE] = tag, f"manche{j}"
            sleeve.rotation_euler.z = -sign * (.23 if near else .07)
            wrist_x = elbow_x + math.sin(sleeve.rotation_euler.z) * lower * S
            wrist_y = elbow_y - math.cos(sleeve.rotation_euler.z) * lower * S
            hand = builder.cutout(group, f"{name} · Main {j + 1}", "detente" if near else "relache",
                                  root, (wrist_x, wrist_y, z_arm + .001))
            hand[POSTURE], hand[PIECE] = tag, f"main{j}"
            hand.rotation_euler.z = sign * .1
            hand.scale.x = -sign
    piece("veste", "Costume", root, (torso_x * S, torso_y * S, .01))
    piece("cou", "Cou", root, (torso_x * S, (torso_y + (28 if art == "M" else 38)) * S, .02))
    piece("col", "Col", root, (torso_x * S, torso_y * S, .03))
    piece("tete", "Portrait", head, (0, 0, 0))
    for j in (0, 1):
        eye = "oeil" + str(j)
        brow = "sourcil" + str(j)
        tile = _eye(cat[art + eye]["atlas"]["keys"], .5 + side * .18, .5, 0)
        piece(eye, f"Œil {j + 1}", head, (0, 0, .03 + j * .001), tile)
        x, y = cat[art + brow]["pivot"]
        obj = piece(brow, f"Sourcil {j + 1}", head,
                    ((x - pivot[0]) * scale * S, (pivot[1] - y) * scale * S, .04 + j * .001))
        if art == "M":
            obj.location.y += .007
    mouth_obj = piece("bouche", "Bouche", head, (0, 0, .037), IDLE)
    mouth_obj["ps_regard_y"] = .5 + (.16 if index == 0 else -.16 if index == count - 1 else 0) if count > 1 else .5
    root["Rôle"] = link.code
    root["Nom"] = name
    link.target, link.mode, link.active = mouth_obj, "UV", True


def _setup(scene, source):
    scene.frame_start = 1
    scene.frame_end = source.timeline["frames"]
    scene.sync_mode = "AUDIO_SYNC"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    render = scene.render
    render.fps = math.ceil(source.fps)
    render.fps_base = render.fps / source.fps
    render.resolution_x = 1080
    render.resolution_y = 1920
    render.resolution_percentage = 100
    render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 4
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.cycles.transparent_max_bounces = 28
    scene.cycles.filter_width = 1.08
    render.use_motion_blur = False
    render.threads_mode = "FIXED"
    render.threads = 1
    render.use_sequencer = True
    render.image_settings.file_format = "FFMPEG"
    render.ffmpeg.format = "MPEG4"
    render.ffmpeg.codec = "H264"
    render.ffmpeg.constant_rate_factor = "HIGH"
    render.ffmpeg.audio_codec = "AAC"
    render.ffmpeg.audio_mixrate = 48000
    render.ffmpeg.audio_bitrate = 256
    render.filepath = "//Rendus/Cuenima-Studio-"


def new_scene(source, settings=None, *, decoupage=None):
    """Aucun changement sur la scène courante, pas de sauvegarde ni de rendu."""
    check(len(source.roles) <= 3, "Le plateau papier accueille au plus trois personnages.")
    builder = Builder()
    try:
        scene = builder.keep(bpy.data.scenes, bpy.data.scenes.new(short("Plateau · " + source.title)))
        _setup(scene, source)
        config = scene.ps_atelier
        animation.opened(config, source)
        config.studio_place = source.place
        config.audio = bool(source.audio)
        config.fit = True
        if settings:
            for prop in ("game", "partner", "words", "closures", "gestures", "reactions", "mimics", "background"):
                setattr(config, prop, getattr(settings, prop))
            config.body = getattr(settings, "body", False)
            config.presence = getattr(settings, "presence", False)
        config.portraits = bool(getattr(settings, "portraits", False)) or decoupage is not None
        style = lieux.resolve(config.background, source.place)
        scene["Décor"] = lieux.LABELS[style]
        group = builder.collection(scene, "00 · Décor et caméra")
        _camera(builder, scene, group)
        roles = list(config.links)
        papiers = {}
        if config.portraits:
            from . import cadrage
            plans = cadrage.prevoir(source, decoupage)
        for i, link in enumerate(roles):
            if settings:
                previous = next((r for r in settings.links if r.code == link.code), None)
                if previous:
                    link.paper = previous.paper
            if not config.portraits:
                center, z = _panel(builder, group, link.paper, i, len(roles), style, link.code in source.telephone)
                _puppet(builder, scene, link, i, len(roles), center, z)
            else:
                # Un même rôle garde un seul corps, une bouche, une chronologie.
                mark = len(builder.created)
                center, z = _panel(builder, group, link.paper, 0, 1, style, link.code in source.telephone)
                _puppet(builder, scene, link, 0, 1, center, z)
                for _, ob in builder.created[mark:]:
                    if isinstance(ob, bpy.types.Object) and ob.parent is None:
                        ob.location.x += cadrage.ECART * i * S
                papiers[link.code] = (i, link.paper)
        animation.apply(scene, source)
        if config.portraits:
            cadrage.poser(builder, scene, source, plans, papiers, S)
        return scene
    except Exception:
        builder.abort()
        raise


def camera_view(context, material=True):
    if not context.screen:
        return
    areas = [area for area in context.screen.areas if area.type == "VIEW_3D"]
    for area in ([context.area] if context.area and context.area.type == "VIEW_3D" else areas[:1]):
        view = area.spaces.active
        view.region_3d.view_perspective = "CAMERA"
        view.region_3d.view_camera_zoom = 0
        view.region_3d.view_camera_offset = (0, 0)
        view.overlay.show_overlays = False
        view.shading.light = "FLAT"
        view.shading.color_type = "TEXTURE"
        view.shading.type = "MATERIAL" if material else "SOLID"


def _body_plans(scene, link, data, acting, art, head, token, notes):
    """N’agir que sur la famille complète de pièces créée avec cette bouche."""
    members = [obj for obj in scene.objects if obj.get(POSTURE) == token]
    if not members:
        if notes is not None:
            notes.append(f"{link.display} · Créez un nouveau plateau papier pour activer le jeu du corps.")
        return [], ()
    pieces = {obj.get(PIECE): obj for obj in members}
    root = pieces.get("racine")
    warning = f"{link.display} · Les attaches du corps ont changé. Vérifiez les pièces ou décochez « Jeu du corps »."
    check(len(pieces) == len(members) and root and root.type == "EMPTY"
          and link.target.parent == head and head.parent == root, warning)
    count = root.get("ps_nb_roles")
    required = {"bras0": art + "bras", "bras1": art + "bras"}
    if count == 1:
        required.update(manche0=art + "manche", manche1=art + "manche", main0="relache", main1="detente")
    check(count in (1, 2, 3) and set(pieces) == set(required) | {"racine"}, warning)
    for part, patron in required.items():
        obj = pieces[part]
        check(obj.type == "MESH" and obj.get("Patron") == patron and obj.parent == root
              and obj.parent_type == "OBJECT" and all(abs(obj.matrix_parent_inverse[i][j] - int(i == j)) < 1.e-6
                                                       for i in range(4) for j in range(4)), warning)
    # Relire les deltas de repos du calage précédent. La pose affichée à
    # l’image courante ne doit jamais s’ajouter à la prise de remplacement.
    batch = animation.active(scene)
    former = {r.obj: r for r in batch.records if r.obj in members} if batch else {}
    initial = {obj: {tuple(k): v for k, v in json.loads(r.initial)} for obj, r in former.items()}
    for obj in members:
        check(obj.rotation_mode == "XYZ" and not any(not c.mute and c.influence for c in obj.constraints), warning)
        if obj == root or not obj.animation_data:
            continue
        # Une clé extérieure sur un seul segment pourrait ouvrir le coude au
        # milieu du plan. Ne pas la masquer sous une autre animation de bras.
        anim = obj.animation_data
        known = (former[obj].main, former[obj].base) if obj in former else ()
        transforms = {"location", "rotation_euler", "scale", "delta_location", "delta_rotation_euler", "delta_scale"}
        sources = [(s.action, s.action_slot) for tr in anim.nla_tracks if not tr.mute
                   for s in tr.strips if not s.mute and s.action and s.action not in known]
        if anim.action:
            sources.append((anim.action, anim.action_slot))
        check(not any(d.data_path in transforms for d in anim.drivers)
              and not any(path in transforms for action, slot in sources
                          for path, _ in animation._channels(action, slot)),
              f"Un geste anime déjà {obj.name}. Décochez « Jeu du corps » pour le garder.")

    def rest(obj, spec):
        values = initial.get(obj, {})
        return values[spec] if spec in values else Field.get(obj, spec)

    def anchor(obj):
        return tuple(obj.location[j] + rest(obj, ("LOC", "", j)) for j in (0, 1))

    def field(obj, spec, deltas):
        base = rest(obj, spec)
        return Field(spec, [base + val for val in deltas] if base else deltas, True)

    result = []
    intervals = [(data.start, data.end + 1)]

    def add(obj, label, angles, shift=None):
        fields = [field(obj, ("ROT", "", 2), angles)]
        if shift is not None:
            fields.extend(field(obj, ("LOC", "", j), shift[j]) for j in (0, 1))
        result.append(Plan(Host(obj), fields, intervals, f"{link.display} · {label}", link.code))

    sx, sy = (root.scale[j] * root.delta_scale[j] for j in (0, 1))
    check(sx > 0 and math.isclose(sx, sy, rel_tol=1.e-5), warning)
    angle = root.rotation_euler.z + rest(root, ("ROT", "", 2))
    motion = corps.perform(data, link.code, art, acting, sx, scene.ps_atelier.reactions, angle)
    add(root, "Buste", motion.angle, ([S * x for x in motion.x], [S * y for y in motion.y]))
    for j, poses in enumerate(motion.arms):
        arm = pieces[f"bras{j}"]
        add(arm, f"Bras {j + 1}", poses.upper)
        if count == 1:
            sleeve, hand = pieces[f"manche{j}"], pieces[f"main{j}"]
            elbow = corps.follow(anchor(arm), anchor(sleeve), poses.upper)
            wrist = corps.follow(anchor(sleeve), anchor(hand), poses.sleeve, elbow)
            add(sleeve, f"Manche {j + 1}", poses.sleeve, elbow)
            add(hand, f"Main {j + 1}", poses.hand, wrist)
    return result, motion.emphases


def gestures(scene, link, data, notes=None):
    """Jeu léger des seules marionnettes créées ici. Aucune expression ajoutée aux rigs de l’artiste."""
    token = link.target.get(PUPPET)
    if not token or link.target.get(PART) != "bouche":
        return []
    matches = [o for o in scene.objects if o.get(PUPPET) == token]
    pieces = {o.get(PART): o for o in matches}
    check(len(pieces) == len(matches), "Certaines découpes du plateau sont dupliquées. Désactivez le jeu du visage ou isolez la copie.")
    if not all(k in pieces for k in ("tete", "oeil0", "oeil1", "sourcil0", "sourcil1")):
        return []
    role, name = link.code, link.display
    art = link.target.get("Patron", "Ibouche")[0]
    from .jeu import perform
    act = perform(data, role, art, link.target.get("ps_regard_y", .5), scene.ps_atelier.reactions)
    posture = []
    if getattr(scene.ps_atelier, "body", False):
        posture, emphases = _body_plans(scene, link, data, act, art, pieces["tete"], token, notes)
        act = appuis.face(data, act, emphases)
    if getattr(scene.ps_atelier, "presence", False):
        from .presence import jouer
        act = jouer(data, role, art, act)
    for response in act.reactions:
        frame = data.seconds(response.peak)
        heading = f"Réaction · {name} · {response.name}"
        detail = f"Jeu silencieux proposé après {response.trigger} de {data.source.names[response.speaker]}"
        data.reactions.append((frame, frame, "Réaction", heading, detail, role, response.number))
    cat = catalogue()
    intervals = [(data.start, data.end + 1)]
    heading, bob, eyes = act.head, act.bounce, act.eyes
    left, right, raise_l, raise_r = act.left, act.right, act.lift_left, act.lift_right
    result = [Plan(Host(pieces["tete"]), [Field(("ROT", "", 2), heading, True), Field(("LOC", "", 1), bob, True)],
                   intervals, f"{name} · Tête", role)]
    for j in (0, 1):
        eye = "oeil" + str(j)
        grid = cat[art + eye]["atlas"]
        lookup = {}
        tiles = []
        for vec in eyes:
            if vec not in lookup:
                lookup[vec] = _eye(grid["keys"], *vec)
            tiles.append(lookup[vec])
        result.append(Plan(Host(pieces[eye]), uv_fields(tiles, grid["C"], grid["R"]), intervals,
                           f"{name} · Œil {j + 1}", role))
        result.append(Plan(Host(pieces["sourcil" + str(j)]),
                           [Field(("ROT", "", 2), (left, right)[j], True),
                            Field(("LOC", "", 1), (raise_l, raise_r)[j], True)], intervals,
                           f"{name} · Sourcil {j + 1}", role))
    result.extend(posture)
    return result

