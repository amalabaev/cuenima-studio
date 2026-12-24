# SPDX-License-Identifier: GPL-3.0-or-later
# Cuenima contributors · 2026-12-22 · License notice added. See NOTICE for changes.
"""Plans portrait. Les acteurs sont entiers, la caméra se déplace entre les plateaux.

Les plans sont créés une fois. Les deux actions de caméra restent modifiables
dans Blender, indépendamment de la pose ou de la synchronisation des lèvres.
"""
from dataclasses import dataclass, asdict
import math
import json

ECART = 400.
OUVERT = {"fatigue", "conversation", "tendre", "professionnel", "retenue"}
INTIME = {"sanglot", "fragile", "decu", "secret", "confidence", "excuse"}
FORT = {"rire", "agacement", "appel", "panique", "peur", "surprise", "enthousiasme"}


@dataclass(frozen=True)
class Plan:
    image: int
    role: str
    taille: str
    numero: int
    duree: int


def gestes(src):
    """Laisser voir l'écoute en avançant le changement d'axe sur une respiration.

    Pas de coupe à chaque acquiescement. Conserver l'interprète d'une phrase
    tant que la suivante n'a pas pris le relais.
    """
    n, fps = src.timeline["frames"], src.fps
    lignes = sorted(src.timeline["lines"], key=lambda t:t["start"])
    coupes = []
    for j, row in enumerate(lignes):
        i, p = row["i"], row["p"]
        a, z = row["start"], row["end"]
        if coupes and (src.details.get(i, {}).get("ecoute") or z-a < .24):
            continue
        g = src.directions[i]
        arrivee = g.last if g.dose else "conversation"
        if not coupes:
            f = 1
        else:
            avant = lignes[j-1]
            pause = a-avant["end"]
            # Vie discrète du partenaire avant sa réponse. Une chute très brève
            # gagne à rester à l'image sur la réaction qu'elle provoque.
            avance = min(.40, .113 + .36 * max(0., pause))
            if arrivee in INTIME:
                avance += .07
            t = max(avant["end"]-.18, a-avance)
            f = max(2, min(n, int(math.floor(t*fps))+1))
            precedent = coupes[-1]
            personne = precedent[1]
            age = (f-precedent[0])/fps
            if personne == p:
                if not (arrivee in FORT and (pause>.45 or age>3.4)):
                    continue
            if age < .72 or (age<1.13 and z-a<.72):
                continue
            if (n-f)/fps<.66:
                continue
            # L'intervention est très courte et l'autre rôle répond aussitôt.
            if z-a < .57 and j+1 < len(lignes) and lignes[j+1]["p"] == personne and lignes[j+1]["start"]-z<.42:
                continue
        if not coupes:
            cadre = "large"
        elif arrivee in INTIME or g.first in INTIME or arrivee in FORT or i == lignes[-1]["i"]:
            cadre = "serre"
        else:
            cadre = "large" if len(coupes)%3==1 or arrivee in OUVERT else "moyen"
        if coupes and coupes[-1][1]==p:
            cadre = "serre" if coupes[-1][2]!="serre" else "large"
        coupes.append((f,p,cadre,i))
    if not coupes:
        coupes = [(1,src.roles[0],"large",0)]
    return [Plan(*q,(coupes[k+1][0] if k+1<len(coupes) else n+1)-q[0]) for k,q in enumerate(coupes)]


def prevoir(src, indications=None):
    if indications is None:
        return gestes(src)
    n=src.timeline["frames"]
    if type(indications) is not list or not 1<=len(indications)<=200:
        raise ValueError("Entre un et deux cents plans sont attendus.")
    plans=[]
    for j, v in enumerate(indications):
        if type(v) is not list or len(v)!=3:
            raise ValueError("Pour un plan, indiquer la première image, le code du rôle et le cadrage.")
        f, p, c = v
        if (type(f) is not int or not 1<=f<=n or (j==0 and f!=1) or (j>0 and f<=plans[-1][0])
                or p not in src.roles or c not in ("large","moyen","serre","fixe")):
            raise ValueError("Découpage invalide au plan "+str(j+1))
        indices = [r["i"] for r in src.timeline["lines"] if r["p"]==p and r["end"] >= (f-1)/src.fps]
        plans.append((f,p,c,indices[0] if indices else 0))
    return [Plan(*q,(plans[k+1][0] if k+1<len(plans) else n+1)-q[0]) for k,q in enumerate(plans)]


def cadrer(art, cadre, u):
    """Cadrer un rôle entier ou assumer un gros plan qui coupe la coiffure."""
    a,b = {"large":(512.,504.), "fixe":(512.,512.), "moyen":(454.,431.), "serre":(383.,349.)}[cadre]
    h = a+(b-a)*u
    # Le fond entier mesure 292 x 516. Garder au moins deux unités de marge.
    limite_x = (512.-h)*9/32
    limite_y = (512.-h)*.5
    cx = 0. if cadre in {"large","fixe"} else {"I":-5., "L":10., "M":-7.}[art]
    cy = {"I":77., "L":80., "M":88.}[art]
    return (min(limite_x, max(-limite_x, cx)), min(limite_y, cy), h)


def points(src, plans, papiers):
    """Six clés ou moins par plan. Les raccords sont francs, sans image intermédiaire."""
    tab=[]
    for p in plans:
        idx,art = papiers[p.role]
        n = p.duree
        amp = min(1., max(0., (n/src.fps-.65)/2.1))
        for dt in sorted({round((n-1)*j/5) for j in range(6)}):
            s = dt/max(1,n-1)
            x,y,h = cadrer(art, p.taille, s*s*(3.-2.*s)*amp)
            tab.append((p.image+dt, dt==n-1, ECART*idx+x, y, h))
    return tab


def poser(builder, scene, src, plans, papiers, scale):
    """Créer des courbes sur la seule caméra du nouveau plateau."""
    import bpy
    camera=scene.camera
    keys=points(src,plans,papiers)
    for owner, axes, nom in ((camera, [("location",0,2),("location",1,3)], "Caméra · déplacements"),
                             (camera.data, [("ortho_scale",0,4)], "Caméra · cadrages")):
        if owner.animation_data:
            raise ValueError("La caméra porte déjà une animation.")
        action=builder.keep(bpy.data.actions,bpy.data.actions.new(nom))
        slot=action.slots.new(id_type=owner.id_type,name=nom)
        bag=action.layers.new("Plans").strips.new(type="KEYFRAME").channelbag(slot,ensure=True)
        for path, index, col in axes:
            fc=bag.fcurves.new(path,index=index)
            fc.keyframe_points.add(len(keys))
            for k, v in zip(fc.keyframe_points, keys):
                k.co=(v[0], scale*v[col])
                k.interpolation="CONSTANT" if v[1] else "LINEAR"
                k.select_control_point=False
            fc.update_autoflags(owner)
            fc.update()
        anim=owner.animation_data_create()
        anim.action=action
        anim.action_slot=slot
    for j,p in enumerate(plans,1):
        scene.timeline_markers.new(f"Plan {j:02d} · {src.names[p.role]} · {p.taille}",frame=p.image)
    scene["Plans"]=json.dumps([asdict(p)for p in plans],ensure_ascii=False)
    scene.frame_set(1)
