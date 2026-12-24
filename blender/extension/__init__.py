# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Cuenima Studio pour Blender 4.5 LTS."""

import bpy

from . import etat, panneau

CLASSES = (*etat.CLASSES, *panneau.CLASSES)


def register():
    if hasattr(bpy.types.Scene, "ps_atelier"):
        raise RuntimeError("Désactivez l’ancienne extension de dialogue avant d’activer Cuenima Studio.")
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ps_atelier = bpy.props.PointerProperty(type=etat.PS_Settings)
    bpy.types.TOPBAR_MT_file_import.append(panneau.menu_import)


def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(panneau.menu_import)
    del bpy.types.Scene.ps_atelier
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)

