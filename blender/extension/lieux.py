# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Décors du plateau papier. Aucun chemin ne provient du dialogue chargé."""

# Blender conserve le numéro de chaque choix dans les .blend. La cuisine et
# les aplats des anciens plateaux doivent donc rester respectivement à 0 et 1.
ITEMS = (
    ("AUTO", "Lieu du studio", "Suivre le lieu du mix pour le prochain plateau", 2),
    ("KITCHEN", "Cuisine", "Cuisine de Mamie", 0),
    ("CHAMBRE", "Chambre de nuit", "Lampe de chevet et fenêtre au clair de lune", 3),
    ("GARE", "Gare", "Horloge et verrière de la gare", 4),
    ("WAGON", "Wagon", "Fauteuils rouges et paysage du train", 5),
    ("BUREAU", "Bureau", "Baie vitrée sur les toits de Paris", 6),
    ("CAFE", "Café", "Banquette et lumières du soir", 7),
    ("JARDIN", "Jardin", "Portillon dans la haie fleurie", 8),
    ("HALL", "Hall", "Entrée de la maison de Mamie", 9),
    ("DESK", "Studio de couleur", "Aplats calmes pour relire les lèvres", 1),
)
LABELS = {key: label for key, label, *_ in ITEMS}
EPISODES = {"CHAMBRE": "13", "GARE": "03", "WAGON": "14", "BUREAU": "02",
            "CAFE": "08", "JARDIN": "09", "HALL": "17"}
PLACES = {style.lower(): style for style in EPISODES}
PLACES.update(cuisine="KITCHEN", sec="DESK")


def _place(raw):
    if isinstance(raw, str):
        name = raw.strip().casefold().replace("é", "e")
        if name in PLACES:
            return name
    return ""


def _matching_rows(timeline, scene):
    """Écarter une feuille de scène périmée même si le titre est le même."""
    rows = scene.get("lines")
    if (str(scene.get("id")) != str(timeline["id"]) or not isinstance(rows, list)
            or len(rows) != len(timeline["lines"])):
        return {}
    by_id = {row["i"]: row for row in timeline["lines"]}
    found = {}
    for row in rows:
        if not isinstance(row, dict) or type(row.get("i")) is not int:
            return {}
        i = row["i"]
        if i in found or i not in by_id or any(row.get(k) != by_id[i][k] for k in ("p", "text")):
            return {}
        found[i] = row
    return found


def studio(timeline, marks, scene):
    """Privilégier le mix validé. Scene.json complète les anciennes créations."""
    rows = _matching_rows(timeline, scene)
    place = _place(marks.get("scene")) or (_place(scene.get("scene")) if rows else "")
    place = place or _place(timeline.get("scene"))
    phone = set()
    for row in marks.get("lines", timeline["lines"]):
        if row.get("canal", rows.get(row["i"], {}).get("canal")) == "telephone":
            phone.add(row["p"])
    return place, frozenset(phone)


def resolve(choice, place):
    if choice == "AUTO":
        return PLACES.get(place, "KITCHEN")
    if choice not in LABELS:
        raise ValueError("Décor du plateau inconnu.")
    return choice


# Fenêtres sur le dessin original, exprimées sur un repère vertical 360 × 640.
# Chaque triplet donne le bord gauche, le haut et la largeur. Les principaux
# détails restent du côté libre du regard, à gauche pour Inès, à droite pour Léo.
_CROPS = {
    "CHAMBRE": {"I": (0, 113, 270), "L": (104, 66, 255), "M": (0, 187, 316)},
    "GARE":    {"I": (8, 12, 346), "L": (67, 122, 292), "M": (0, 165, 268)},
    "WAGON":   {"I": (0, 76, 258), "L": (100, 67, 260), "M": (0, 130, 306)},
    "BUREAU":  {"I": (0, 93, 269), "L": (39, 85, 263), "M": (0, 170, 318)},
    "CAFE":    {"I": (9, 15, 310), "L": (54, 69, 265), "M": (0, 118, 337)},
    "JARDIN":  {"I": (0, 0, 323), "L": (88, 70, 267), "M": (0, 146, 360)},
    "HALL":    {"I": (0, 33, 297), "L": (88, 7, 270), "M": (0, 139, 286)},
}


def framing(style, art, count, aspect, telephone=False):
    """Retourner les UV du panneau, débord inclus, sans déformer le dessin."""
    if count == 1:
        # Le plan vertical montre toute la pièce, y compris le sol.
        width = min(360., 640. * aspect)
        left, top = (360. - width) / 2., (640. - width / aspect) / 2.
    elif style == "CHAMBRE" and telephone:
        # Au téléphone, la lune et les toits prennent la place du chevet.
        # Le cadrage suit le canal de la voix, même en cas de changement de rôle.
        left, top, width = (49, 57, 181) if art == "L" else (166, 57, 188)
    else:
        left, top, width = _CROPS[style][art]
    height = width / aspect
    return left / 360., 1. - (top + height) / 640., (left + width) / 360., 1. - top / 640.
