# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Panneau de la vue 3D et commandes accessibles par F3."""

import textwrap
import traceback
from pathlib import Path

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty
from bpy.types import Operator, Panel

from . import animation, liaisons, lieux, plateau
from .source import ORDER, PHONES, Problem, check, short


def _role(context, code):
    link = next((r for r in context.scene.ps_atelier.links if r.present and r.code == code), None)
    check(link, "Ce rôle n’appartient plus à la création chargée.")
    return link


def _selected(context):
    obj = context.active_object
    check(obj and obj.select_get(), "Sélectionnez l’objet actif dans la vue 3D.")
    return obj


def _different(settings, playing):
    if not playing:
        return False
    if playing.digest != settings.digest:
        return True
    return bool((playing.acting_signature or settings.directions) and
                playing.acting_signature != settings.acting_signature)


def _run(operator, task):
    try:
        message = task()
    except Problem as exc:
        operator.report({"ERROR"}, str(exc))
        return {"CANCELLED"}
    except OSError as exc:
        operator.report({"ERROR"}, f"Lecture impossible • {exc.filename or 'fichier de la création'}")
        return {"CANCELLED"}
    except Exception as exc:
        traceback.print_exc()
        operator.report({"ERROR"}, f"Blender n’a pas pu terminer l’opération • {str(exc)[:180]}")
        return {"CANCELLED"}
    if message:
        operator.report({"INFO"}, message)
    return {"FINISHED"}


class PS_OT_ouvrir(Operator):
    bl_idname = "cuenima_studio.ouvrir"
    bl_label = "Ouvrir une création Cuenima Studio"
    bl_description = "Choisir Bouches/timeline.json ou timeline-30.json. Les pistes existantes restent en place jusqu’à l’application"
    bl_options = {"UNDO"}

    filepath: StringProperty(subtype="FILE_PATH")
    filter_glob: StringProperty(default="*.json;*.wav", options={"HIDDEN"})
    relire: BoolProperty(default=False, options={"HIDDEN", "SKIP_SAVE"})

    def invoke(self, context, event):
        if self.relire:
            return self.execute(context)
        path = context.scene.ps_atelier.path
        if path and Path(bpy.path.abspath(path)).is_file():
            self.filepath = bpy.path.abspath(path)
        else:
            self.filepath = ""
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        def task():
            path = context.scene.ps_atelier.path if self.relire else self.filepath
            check(path, "Choisissez une chronologie.")
            data = animation.load(context.scene, path)
            context.scene.ps_atelier.studio_place = data.place
            return f"{data.title} · {len(data.timeline['lines'])} répliques"
        return _run(self, task)


class PS_OT_plateau(Operator):
    bl_idname = "cuenima_studio.plateau"
    bl_label = "Nouveau plateau papier"
    bl_description = "Créer et cadrer une scène verticale séparée. Les personnages, leurs poses et le son sont intégrés"
    bl_options = {"UNDO"}

    def execute(self, context):
        def task():
            check(context.window, "Ouvrez une vue 3D pour afficher le nouveau plateau.")
            settings = context.scene.ps_atelier
            source = animation.reread(settings)
            scene = plateau.new_scene(source, settings)
            context.window.scene = scene
            context.view_layer.update()
            plateau.camera_view(context)
            return f"Plateau créé · {animation.active(scene).info}"
        return _run(self, task)


class PS_OT_lier(Operator):
    bl_idname = "cuenima_studio.lier"
    bl_label = "Lier l’objet actif"
    bl_description = "Utiliser la bouche sélectionnée et reconnaître son atlas, ses clés de forme ou son contrôleur"
    bl_options = {"UNDO"}

    role: StringProperty()

    def execute(self, context):
        def task():
            obj = _selected(context)
            link = _role(context, self.role)
            liaisons.auto_link(link, obj)
            if link.mode == "RIG" and context.active_pose_bone:
                link.bone = context.active_pose_bone.name
            link.expanded = link.mode != "UV"
            return f"{link.display} · {obj.name}"
        return _run(self, task)


class PS_OT_cles(Operator):
    bl_idname = "cuenima_studio.cles"
    bl_label = "Détecter les clés par leur nom"
    bl_description = "Remplacer les associations de ce rôle par les clés reconnues sur le maillage"
    bl_options = {"UNDO"}

    role: StringProperty()

    def execute(self, context):
        def task():
            link = _role(context, self.role)
            check(liaisons.keys_for(link.target), "Le maillage sélectionné ne comporte aucune clé de forme.")
            liaisons.default_keys(link)
            n = sum(bool(getattr(link, "v_" + p)) for p in ORDER)
            return f"{n} poses reconnues"
        return _run(self, task)


class PS_OT_ajouter(Operator):
    bl_idname = "cuenima_studio.ajouter"
    bl_label = "Ajouter une bouche au curseur 3D"
    bl_description = "Créer une découpe enfant de l’objet actif. Le curseur 3D donne le centre, le parent donne l’orientation"
    bl_options = {"UNDO"}

    role: StringProperty()
    width: FloatProperty(name="Largeur du calque", subtype="DISTANCE", min=.0001, default=.25)
    orientation: EnumProperty(name="Plan du parent", items=[
        ("XY", "XY · vue de dessus", "Plan XY"), ("XZ", "XZ · vue de face", "Plan XZ")])
    art: EnumProperty(name="Dessin", items=[("I", "Inès", ""), ("L", "Léo", ""), ("M", "Mamie", "")])

    def invoke(self, context, event):
        if not context.active_object or not context.active_object.select_get():
            self.report({"ERROR"}, "Sélectionnez la tête du personnage.")
            return {"CANCELLED"}
        settings = context.scene.ps_atelier
        self.width, self.orientation = settings.size, settings.orientation
        self.art = _role(context, self.role).paper
        return context.window_manager.invoke_props_dialog(self, width=365, confirm_text="Ajouter et lier")

    def draw(self, context):
        col = self.layout.column(align=True)
        col.label(text="Parent · " + context.active_object.name, icon="OUTLINER_OB_MESH")
        col.label(text="Centre sur le curseur 3D", icon="CURSOR")
        col.separator()
        col.prop(self, "art")
        col.prop(self, "orientation")
        col.prop(self, "width")

    def execute(self, context):
        def task():
            parent = _selected(context)
            link = _role(context, self.role)
            settings = context.scene.ps_atelier
            settings.size, settings.orientation = self.width, self.orientation
            link.paper = self.art
            obj = plateau.add_mouth(context.scene, link, parent)
            context.view_layer.update()
            for selected in list(context.selected_objects):
                selected.select_set(False)
            obj.select_set(True)
            context.view_layer.objects.active = obj
            return f"Bouche liée à {link.display}. Ajustez sa position, puis appliquez le calage."
        return _run(self, task)


class PS_OT_appliquer(Operator):
    bl_idname = "cuenima_studio.appliquer"
    bl_label = "Animer les rôles cochés"
    bl_description = "Valider les liens et placer des bandes NLA, le son et les repères. Le calage précédent de ce panneau est remplacé"
    bl_options = {"UNDO"}

    def execute(self, context):
        def task():
            check(context.mode in {"OBJECT", "POSE"}, "Passez en mode Objet ou Pose avant d’animer.")
            batch = animation.apply(context.scene)
            context.view_layer.update()
            if batch.notes:
                self.report({"WARNING"}, batch.notes.splitlines()[0])
            return "Calage terminé · " + batch.info
        return _run(self, task)


class PS_OT_retirer(Operator):
    bl_idname = "cuenima_studio.retirer"
    bl_label = "Retirer le calage"
    bl_description = "Retirer les pistes, les repères et le son de ce panneau. Rétablir les actions d’origine et garder les objets"
    bl_options = {"UNDO"}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event, title="Retirer ce calage ?",
            message="Les pistes, le son et les repères seront détachés. Les personnages resteront en place.",
            confirm_text="Retirer le calage")

    def execute(self, context):
        def task():
            saved = animation.remove(context.scene)
            context.view_layer.update()
            if saved:
                return f"Calage retiré · {saved} action(s) retouchée(s) conservée(s) sous « Reprise »"
            return "Calage retiré · objets et liens conservés"
        return _run(self, task)


class PS_OT_gestes(Operator):
    bl_idname = "cuenima_studio.gestes"
    bl_label = "Comparer le jeu des personnages"
    bl_description = "Masquer ou réactiver les gestes du visage et du corps. Les bouches et le son restent identiques"
    bl_options = {"UNDO"}

    def execute(self, context):
        return _run(self, lambda: animation.toggle_gestures(context.scene))


class PS_OT_depart(Operator):
    bl_idname = "cuenima_studio.depart"
    bl_label = "Commencer à l’image courante"
    bl_description = "Choisir l’image courante pour le début du mix"
    bl_options = {"UNDO"}

    def execute(self, context):
        context.scene.ps_atelier.start = max(0, context.scene.frame_current)
        return {"FINISHED"}


class PS_OT_aller(Operator):
    bl_idname = "cuenima_studio.aller"
    bl_label = "Parcourir les repères"
    bl_description = "Aller au repère précédent ou suivant. Après le dernier, revenir au premier"
    scope: EnumProperty(items=[
        ("LINE", "Réplique", ""), ("LISTEN", "Écoute", ""),
        ("PIVOT", "Bascule", ""),
        ("CLOSE", "Fermeture", ""), ("START", "Début du mix", ""),
        ("AIR", "Souffles et rires", "")], default="LINE")
    step: IntProperty(default=1)

    def execute(self, context):
        scene = context.scene
        batch = animation.active(scene)
        if not batch:
            return {"CANCELLED"}
        if self.scope == "START":
            scene.frame_set(batch.start)
            return {"FINISHED"}
        valid = {"LINE": {"Jeu", "Écoute"}, "LISTEN": {"Écoute", "Suggestion", "Réaction"},
                 "PIVOT": {"Bascule"}, "AIR": {"Geste vocal"}, "CLOSE": {"Fermeture"}}
        times = sorted({cue.frame for cue in batch.cues if cue.kind in valid[self.scope]})
        if not times:
            return {"CANCELLED"}
        if self.step < 0:
            frame = next((k for k in reversed(times) if k < scene.frame_current), times[-1])
        else:
            frame = next((k for k in times if k > scene.frame_current), times[0])
        scene.frame_set(frame)
        return {"FINISHED"}


def _paragraph(layout, context, text):
    width = max(18, int(context.region.width / max(1., context.preferences.system.ui_scale) / 7.4) - 6)
    col = layout.column(align=True)
    for line in textwrap.wrap(str(text), width=width) or [""]:
        col.label(text=line, translate=False)


def _toggle(row, settings, name, label):
    row.prop(settings, name, text=label, emboss=False, icon="TRIA_DOWN" if getattr(settings, name) else "TRIA_RIGHT")


def _game(settings, layout):
    col = layout.column(align=True)
    col.prop(settings, "gestures")
    if settings.gestures:
        col.prop(settings, "presence")
        col.prop(settings, "body")
        col.prop(settings, "reactions")
        col.prop(settings, "mimics")


def _mapping(box, link):
    target = link.target
    box.prop(link, "mode")
    if link.mode == "UV":
        box.prop(link, "control")
        box.prop(link, "expression")
    elif link.mode == "SHAPE":
        keys = liaisons.keys_for(target)
        if not keys:
            box.label(text="Associez un maillage à formes.", icon="INFO")
            return
        box.operator("cuenima_studio.cles", icon="FILE_REFRESH").role = link.code
        box.prop_search(link, "jaw", keys, "key_blocks")
        if link.jaw:
            box.prop(link, "gain")
        box.prop(link, "approximate")
        col = box.column(align=True)
        for p in ORDER:
            row = col.split(factor=.4, align=True)
            row.label(text=PHONES[p])
            row.prop_search(link, "v_" + p, keys, "key_blocks", text="")
    else:
        if target and target.type == "ARMATURE":
            box.prop_search(link, "bone", target.pose, "bones")
        box.prop(link, "prop")
        box.prop(link, "rig")
        if link.rig == "INDEX":
            box.prop(link, "order")
        box.prop(link, "gain" if link.rig == "OPEN" else "first")


class PS_Panel:
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Cuenima Studio"


class PS_PT_creation(PS_Panel, Panel):
    bl_idname = "PS_PT_creation"
    bl_label = "Cuenima Studio"
    bl_order = 0

    def draw(self, context):
        layout = self.layout
        state = context.scene.ps_atelier
        row = layout.row(align=True)
        row.scale_y = 1.3
        row.operator("cuenima_studio.ouvrir", text="Ouvrir une création", icon="FILE_FOLDER")
        if state.path:
            row.operator("cuenima_studio.ouvrir", text="Relire", icon="FILE_REFRESH").relire = True
        if not state.digest:
            _paragraph(layout, context, "Choisissez Bouches/timeline.json dans le dossier de votre création.")
            layout.prop(state, "audio")
            layout.prop(state, "partner")
            return
        layout.prop(state, "path", text="")
        _paragraph(layout, context, state.title)
        layout.label(text=f"{state.duration:.2f} s · {state.fps:g} i/s · {state.lines} répliques", icon="TIME")
        if state.directions:
            n = state.shifts
            layout.label(text=f"{state.directions} direction{'s' if state.directions > 1 else ''} · {n} bascule{'s' if n > 1 else ''}")
        if state.acting_notes:
            _paragraph(layout, context, state.acting_notes)
        playing = animation.active(context.scene)
        if _different(state, playing):
            prompt = layout.box()
            _paragraph(prompt, context, "La direction a changé. Recalez les nouvelles attitudes sur la prise."
                       if state.digest == playing.digest else "Les rôles sont repris par code. Vérifiez les liens avant de recaler.")
            row = prompt.row()
            row.scale_y = 1.25
            row.enabled = any(link.present and link.active for link in state.links)
            row.operator("cuenima_studio.appliquer", text="Recaler cette scène", icon="ANIM_DATA")
        if len([r for r in state.links if r.present]) <= 3:
            box = layout.box()
            box.prop(state, "background", text="Décor")
            box.prop(state, "portraits")
            if state.portraits:
                box.label(text="Les changements de plan restent à ajuster après une reprise.", icon="INFO")
            if state.background == "AUTO":
                label = lieux.LABELS[lieux.resolve("AUTO", state.studio_place)]
                box.label(text=label if state.studio_place else "Cuisine par défaut", icon="IMAGE_DATA")
            _game(state, box)
            row = box.row()
            row.scale_y = 1.2
            row.operator("cuenima_studio.plateau", icon="SCENE_DATA")


class PS_PT_roles(PS_Panel, Panel):
    bl_idname = "PS_PT_roles"
    bl_label = "Mes personnages"
    bl_order = 2

    @classmethod
    def poll(cls, context):
        return bool(context.scene.ps_atelier.digest)

    def draw(self, context):
        settings = context.scene.ps_atelier
        for link in settings.links:
            if not link.present:
                continue
            box = self.layout.box()
            row = box.row(align=True)
            row.prop(link, "active", text=f"{link.code} · {link.display}")
            row.operator("cuenima_studio.lier", text="Lier l’actif", icon="EYEDROPPER").role = link.code
            if link.target or link.active:
                box.prop(link, "target", text="")
            if not link.target:
                box.operator("cuenima_studio.ajouter", text="Bouche au curseur", icon="ADD").role = link.code
            else:
                labels = {"UV": "Atlas papier", "RIG": "Contrôleur du rig", "SHAPE": "Clés de forme"}
                _toggle(box.row(align=True), link, "expanded", labels[link.mode])
            if link.expanded:
                _mapping(box, link)
                if link.target:
                    box.operator("cuenima_studio.ajouter", text="Nouvelle bouche au curseur", icon="ADD").role = link.code
            if not link.target or link.expanded:
                box.prop(link, "paper", text="Découpe")


class PS_PT_calage(PS_Panel, Panel):
    bl_idname = "PS_PT_calage"
    bl_label = "Calage dans cette scène"
    bl_order = 3

    @classmethod
    def poll(cls, context):
        return bool(context.scene.ps_atelier.digest)

    def draw(self, context):
        state = context.scene.ps_atelier
        current = animation.active(context.scene)
        row = self.layout.row(align=True)
        row.prop(state, "start")
        row.operator("cuenima_studio.depart", text="Ici", icon="TIME")
        pace = animation.fps(context.scene)
        if abs(state.fps - pace) > 1.e-5:
            self.layout.label(text=f"Adaptation à {pace:g} i/s", icon="INFO")
        _toggle(self.layout.row(), state, "options", "Son, repères et réactions")
        if state.options:
            col = self.layout.column(align=True)
            for prop in ("audio", "game", "partner", "words", "closures", "preserve", "fit"):
                col.prop(state, prop)
            if not state.fit:
                col.prop(state, "extend")
            if state.partner and state.has_partner:
                col.label(text=f"{state.proposals} suggestion(s) d’écoute")
        row = self.layout.row()
        row.enabled = any(link.present and link.active for link in state.links)
        row.scale_y = 1.3
        row.operator("cuenima_studio.appliquer", icon="ANIM_DATA",
                     text="Recaler cette scène" if current else "Animer les rôles cochés")


class PS_PT_lecture(PS_Panel, Panel):
    bl_idname = "PS_PT_lecture"
    bl_label = "Lecture et reprise"
    bl_order = 1

    @classmethod
    def poll(cls, context):
        return bool(animation.active(context.scene))

    def draw(self, context):
        scene = context.scene
        batch = animation.active(scene)
        layout = self.layout
        if _different(scene.ps_atelier, batch):
            _paragraph(layout, context, "Montage encore en lecture")
            _paragraph(layout, context, batch.title)
        layout.label(text=batch.info, icon="SOUND" if batch.sound else "ANIM_DATA")
        if abs(animation.fps(scene) - batch.fps) > 1.e-4:
            _paragraph(layout, context, "Cadence modifiée. Recalez les bouches sur le son.")
        row = layout.row(align=True)
        row.operator("cuenima_studio.aller", text="Début", icon="REW").scope = "START"
        playing = context.screen.is_animation_playing
        row.operator("screen.animation_play", text="Pause" if playing else "Lecture", icon="PAUSE" if playing else "PLAY")
        kinds = {cue.kind for cue in batch.cues}
        for scope, title, wanted in (("LINE", "Réplique", {"Jeu", "Écoute"}),
                                     ("PIVOT", "Bascule", {"Bascule"}),
                                     ("AIR", "Souffles et rires", {"Geste vocal"}),
                                     ("LISTEN", "Écoute", {"Écoute", "Suggestion", "Réaction"}),
                                     ("CLOSE", "P, B, M", {"Fermeture"})):
            if kinds.isdisjoint(wanted):
                continue
            row = layout.row(align=True)
            row.label(text=title)
            for step, icon in ((-1, "PREV_KEYFRAME"), (1, "NEXT_KEYFRAME")):
                button = row.operator("cuenima_studio.aller", text="", icon=icon)
                button.scope, button.step = scope, step
        for cue in batch.cues:
            if cue.frame <= scene.frame_current <= cue.finish and cue.kind == "Fermeture":
                layout.label(text=cue.title, icon="MARKER_HLT", translate=False)
            if cue.frame <= scene.frame_current <= cue.finish and cue.kind not in {"Mot", "Fermeture"}:
                box = layout.box()
                _paragraph(box, context, cue.title)
                if cue.detail:
                    _paragraph(box, context, cue.detail)
        if any(r.gesture for r in batch.records):
            layout.operator("cuenima_studio.gestes", text="Rétablir les gestes" if batch.gestures_off else "Isoler les bouches",
                            icon="MUTE_IPO_ON")
        for note in batch.notes.splitlines():
            _paragraph(layout, context, note)
        layout.operator("cuenima_studio.retirer", icon="REMOVE")


CLASSES = (PS_OT_ouvrir, PS_OT_plateau, PS_OT_lier, PS_OT_cles, PS_OT_ajouter,
           PS_OT_appliquer, PS_OT_retirer, PS_OT_gestes, PS_OT_depart, PS_OT_aller,
           PS_PT_creation, PS_PT_roles, PS_PT_calage, PS_PT_lecture)


def menu_import(self, context):
    self.layout.operator("cuenima_studio.ouvrir", text="Cuenima Studio · Dialogue (timeline.json)")

