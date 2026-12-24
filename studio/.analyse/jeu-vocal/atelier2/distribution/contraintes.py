"""États autorisés pour une réplique ou deux moitiés issues d'un même souffle."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import product


@dataclass(slots=True)
class Bloc:
    lignes: tuple
    etats: list  # Le premier état est toujours le montage courant.


def _repere(ligne, prise):
    """Même horloge à 48 kHz que le raccourcissement standard de mixage.prepare."""
    q, l = prise.q, ligne.source
    sr = 48000
    coupes = []
    if not (prise.importee or l.get("garder_pauses")):
        cap = {"posé": .365, "coulé": .29, "hésitant": .475, "vif": .19}[l["direction"]["rythme"]]
        if "…" in l["text"]:
            cap += .08
        for a, b in q["pauses"]:
            i, j = round(a * sr), round(b * sr)
            if j - i >= round((cap + .085) * sr):
                n = j - i - round(cap * sr)
                coupes.append((round((i + j) / 2) - n // 2, n))

    def horloge(t):
        f = round(t * sr)
        return f - sum(min(f - a, n) for a, n in coupes if f >= a)

    def temps(t):
        return round((horloge(t) - horloge(q["start"])) / sr, 6)

    return dict(i=l["i"], p=l["p"], start=0., end=temps(q["end"]),
                choix={"cer": prise.cer},
                words=[[w, temps(a), temps(b)] for w, a, b in q["words"]],
                pauses=[[temps(a), temps(b)] for a, b in q["pauses"]])


def _compatible(l, r, voisin):
    if not l.dependante:
        return True
    if not voisin:
        return False
    # Réutiliser la règle de placement du studio si elle existe. En cas de
    # mesures manquantes, ne pas conseiller un changement risquant de déplacer
    # une réaction. Les deux lignes restent consultables dans la liste complète.
    try:
        from signe_ecoute import caler
        if l.source.get("ecoute"):
            avant, apres, reglage = _repere(voisin, voisin.actuelle), _repere(l, r), l.source["ecoute"]
        else:
            avant, apres, reglage = _repere(l, r), _repere(voisin, voisin.actuelle), voisin.source["ecoute"]
        at, _ = caler(avant, apres, reglage)
        return at is not None
    except (ImportError, AttributeError, KeyError, IndexError, TypeError, ValueError):
        return False


def _autorisations(l, voisin):
    yield l.actuelle
    if l.bloquee:
        return
    vus = {l.actuelle.signature} if l.actuelle.signature else set()
    for r in l.prises:
        if r is l.actuelle or r.incompatible or r.speciale or r.signature in vus:
            continue
        if not _compatible(l, r, voisin):
            continue
        if r.signature:
            vus.add(r.signature)
        yield r


def _solidaire(etat):
    if not any(r.partie for r in etat):
        return True
    if len(etat) != 2:
        return False
    a, b = etat
    return a.partie == 1 and b.partie == 2 and a.groupe == b.groupe and a.ref == b.ref


def blocs(lignes):
    correspondance, voisins = {}, {}
    for j, l in enumerate(lignes):
        if l.source.get("ecoute") and j:
            voisins[l], voisins[lignes[j-1]] = lignes[j-1], l
        if l.source.get("lier"):
            k = j - 1
            if k >= 0 and lignes[k].source.get("ecoute"):
                k -= 1
            if k >= 0 and lignes[k].role == l.role and lignes[k] not in correspondance:
                correspondance[lignes[k]], correspondance[l] = l, lignes[k]
    vus = set()
    for l in lignes:
        if l in vus:
            continue
        groupe = (l, correspondance[l]) if l in correspondance else (l,)
        vus.update(groupe)
        actuel = tuple(y.actuelle for y in groupe)
        etats = [actuel]
        # Un lien délibérément défait à la main ne doit pas être reconstruit
        # par un conseil portant sur la moitié restante.
        if _solidaire(actuel):
            possibles = [_autorisations(y, voisins.get(y)) for y in groupe]
            etats.extend(e for e in product(*possibles) if e != actuel and _solidaire(e))
        yield Bloc(groupe, etats)


def changements(bloc, etat):
    return {l.i: r.nom for l, r in zip(bloc.lignes, etat) if r is not l.actuelle}


def remplacements(bloc, position):
    """Un seul raccord possible par prise présentée. Éviter les changements annexes."""
    actuel = bloc.etats[0]
    par_prise = {}
    for e in bloc.etats[1:]:
        if e[position] is actuel[position]:
            continue
        cout = (sum(a is not b for a, b in zip(actuel, e)), sum(r.risque for r in e))
        avant = par_prise.get(e[position])
        if avant is None or cout < avant[0]:
            par_prise[e[position]] = (cout, e)
    return {r: v[1] for r, v in par_prise.items()}
