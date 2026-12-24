# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Réglages et références de reprise sérialisés dans le seul fichier .blend."""

import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty,
                       IntProperty, PointerProperty, StringProperty)
from bpy.types import PropertyGroup

from . import lieux
from .source import ORDER


class PS_Role(PropertyGroup):
    code: StringProperty()
    display: StringProperty()
    present: BoolProperty()
    active: BoolProperty(name="Animer ce rôle", default=False)
    target: PointerProperty(type=bpy.types.Object, name="Objet", description="Bouche, maillage ou contrôleur du personnage")
    expanded: BoolProperty(name="Réglages du rôle", default=False)
    mode: EnumProperty(name="Commande", default="UV", items=[
        ("UV", "Atlas papier", "Atlas 17 × 14 du projet, modificateur UV ou nœud du matériau"),
        ("SHAPE", "Clés de forme", "Clés relatives animées par poses ou par une simple ouverture"),
        ("RIG", "Propriété du rig", "Propriété personnalisée sur un objet ou un os de pose"),
    ])
    control: StringProperty(name="Commande UV", default="Pose", description="Nom du modificateur UV Warp ou du nœud Vector Math en mode Addition")
    expression: EnumProperty(name="Expression", default="SOURCE", items=[
        ("SOURCE", "Du calage", "Utiliser exactement les dessins du montage"),
        ("ORIGINAL", "Du plan d’origine", "Conserver le sourire ou la moue de l’action active du plateau en recalant les sons"),
        ("0", "Moue", "Première série de l’atlas"),
        ("1", "Doute", "Deuxième série de l’atlas"),
        ("2", "Neutre", "Troisième série de l’atlas"),
        ("3", "Sourire", "Quatrième série de l’atlas"),
        ("4", "Large sourire", "Dernière série de l’atlas"),
    ])
    jaw: StringProperty(name="Ouverture", description="Clé facultative, distincte des quinze poses. Seule, elle suffit à ouvrir et fermer la bouche")
    gain: FloatProperty(name="Amplitude", min=.05, max=3, default=1)
    approximate: BoolProperty(name="Rapprocher les poses absentes", default=True,
        description="Associer une voyelle manquante à une forme disponible. Le repos et les P, B, M restent fermés")
    bone: StringProperty(name="Os de pose", description="Facultatif. Laissez ce champ vide pour viser l’objet")
    prop: StringProperty(name="Propriété", default="viseme", description="Nom exact d’une propriété personnalisée existante")
    rig: EnumProperty(name="Valeur", default="INDEX", items=[
        ("INDEX", "Numéro de pose", "Entier selon l’ordre des quinze poses"),
        ("TILE", "Case de l’atlas", "Entier de 0 à 234 avant décalage"),
        ("OPEN", "Ouverture", "Valeur décimale de 0 à 1"),
    ])
    first: IntProperty(name="Premier numéro", min=0, max=1000, default=0)
    order: StringProperty(name="Ordre", default=ORDER, description="Une seule occurrence de chacune des quinze lettres")
    paper: EnumProperty(name="Dessin", items=[
        ("I", "Inès", "Découpe d’Inès"), ("L", "Léo", "Découpe de Léo"), ("M", "Mamie", "Découpe de Mamie"),
    ])


for letter in ORDER:
    PS_Role.__annotations__["v_" + letter] = StringProperty(name=letter.upper())


class PS_Cue(PropertyGroup):
    frame: IntProperty()
    finish: IntProperty()
    kind: StringProperty()
    title: StringProperty()
    detail: StringProperty()
    role: StringProperty()
    number: IntProperty()


class PS_Target(PropertyGroup):
    obj: PointerProperty(type=bpy.types.Object)
    kind: StringProperty()
    material: PointerProperty(type=bpy.types.Material)
    key_owner: PointerProperty(type=bpy.types.Key)
    initial: StringProperty()  # Couples canal / valeur de repos, jamais du code.
    main: PointerProperty(type=bpy.types.Action)
    base: PointerProperty(type=bpy.types.Action)
    original: PointerProperty(type=bpy.types.Action)
    original_slot: IntProperty()
    original_track: StringProperty()
    anim_created: BoolProperty()
    gesture: BoolProperty()


class PS_Batch(PropertyGroup):
    token: StringProperty()
    title: StringProperty()
    source_id: StringProperty()
    digest: StringProperty()
    acting_signature: StringProperty()
    start: IntProperty()
    end: IntProperty()
    fps: FloatProperty()
    original_end: IntProperty()
    applied_end: IntProperty()
    seq_created: BoolProperty()
    sound: PointerProperty(type=bpy.types.Sound)
    records: CollectionProperty(type=PS_Target)
    cues: CollectionProperty(type=PS_Cue)
    info: StringProperty()
    notes: StringProperty()
    gestures_off: BoolProperty()


class PS_Settings(PropertyGroup):
    path: StringProperty(name="Chronologie", subtype="FILE_PATH", options={"PATH_SUPPORTS_BLEND_RELATIVE"},
                         description="Fichier Bouches/timeline.json ou timeline-30.json")
    title: StringProperty()
    digest: StringProperty()
    acting_signature: StringProperty()
    shifts: IntProperty()
    directions: IntProperty()
    acting_notes: StringProperty()
    frames: IntProperty()
    duration: FloatProperty()
    fps: FloatProperty()
    lines: IntProperty()
    proposals: IntProperty()
    has_partner: BoolProperty()
    links: CollectionProperty(type=PS_Role)
    batches: CollectionProperty(type=PS_Batch)
    start: IntProperty(name="Départ", min=0, max=1048573, default=1, description="Première image du mix dans cette scène")
    extend: BoolProperty(name="Prolonger la scène au besoin", default=True,
        description="Préserver au minimum la fin actuelle de la scène. Enlever le calage restaure la fin d’origine si elle n’a pas été modifiée")
    fit: BoolProperty(name="Terminer la scène avec le mix", default=False,
        description="Adapter aussi la fin quand la nouvelle version est plus courte. Activé sur les nouveaux plateaux papier")
    audio: BoolProperty(name="Son · intégrer Mix.wav", default=True,
        description="Ajouter une bande sonore et empaqueter ce seul média. Les autres bandes du montage restent intactes")
    partner: BoolProperty(name="Suggestions du partenaire", default=True,
        description="Ajouter les suggestions vérifiées de Partenaire.json, si ce fichier existe")
    words: BoolProperty(name="Débuts de mots", default=False)
    closures: BoolProperty(name="Fermetures P, B, M", default=False)
    game: BoolProperty(name="Répliques, bascules et écoute", default=True)
    preserve: BoolProperty(name="Garder les réactions hors parole", default=True,
        description="Ne remplacer les poses qu’à l’intérieur des répliques de chaque personnage")
    gestures: BoolProperty(name="Jeu du visage", default=True,
        description="Sourcils, tête et regards sur le plateau papier, en suivant la dose et les bascules du studio")
    presence: BoolProperty(name="Accentuer le regard", default=False,
        description="Animer les regards, la tête et les sourcils plus franchement et garder certaines réactions après les mots")
    body: BoolProperty(name="Jeu du corps", default=False,
        description="Animer le buste et les bras, les poignets en solo. Souligner les mots d’appui avec les sourcils et la posture. Réservé aux nouveaux plateaux papier")
    reactions: BoolProperty(name="Réactions du partenaire", default=True,
        description="Jeu silencieux pendant l’écoute, à partir des indications de regard et des changements d’émotion")
    mimics: BoolProperty(name="Nuancer aussi les lèvres", default=False,
        description="Puiser dans les sourires et les moues de l’atlas selon le ton. Garder la même pose et la même ouverture")
    portraits: BoolProperty(name="Alterner les portraits", default=False,
        description="À la création du plateau, cadrer les rôles un à un. Les clés de caméra restent ensuite à vous")
    background: EnumProperty(name="Décor du plateau", default="AUTO", items=lieux.ITEMS,
        description="Choisir le fond du prochain plateau. Le calage conserve le décor en place")
    studio_place: StringProperty()
    options: BoolProperty(name="Options du calage", default=False)
    size: FloatProperty(name="Largeur de la bouche", min=.0001, max=10000, default=.25, subtype="DISTANCE")
    orientation: EnumProperty(name="Plan", default="XY", items=[
        ("XY", "XY · vue de dessus", "La bouche est parallèle au plan XY de son parent"),
        ("XZ", "XZ · vue de face", "La bouche est parallèle au plan XZ de son parent"),
    ])


CLASSES = (PS_Role, PS_Cue, PS_Target, PS_Batch, PS_Settings)

