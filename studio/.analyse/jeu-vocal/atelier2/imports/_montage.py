"""Enrichir un montage sans soumettre les personnes enregistrées au classement des voix."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import math
from pathlib import Path

from ._depot import MAX_AJOUTS, MAX_OPTIONS, identifiant, lignes, lire_json, lire_wav, local
from ._wav import SR


def _fiche(racine, branche, lot, cle):
    return lire_json(local(local(local(racine, branche), lot), cle + '.json'))


def _option(ligne, nom, prise, q, m):
    """Se limiter aux indices de lecture et de signal. Aucun timbre de référence."""
    from prosodie.debit_fr import estimer

    numero = ligne['i']
    if 'mesures' not in m:
        raise ValueError(f'Réplique {numero} sans parole mesurable. Essayer une prise plus nette.')
    duree, cer = m['duree'], q['cer']
    fin = round(q['end'] * SR)
    if (not 0 <= round(q['start'] * SR) < fin <= prise['import_audio']['echantillons']
            or not math.isfinite(duree) or duree <= 0 or not math.isfinite(cer) or cer < 0):
        raise ValueError(f'Calage incorrect pour la réplique {numero}. Refaire les mesures.')
    pauses = sum(b - a for a, b in q['pauses'] if b - a >= .15)
    if not 0 <= pauses < duree:
        raise ValueError(f'Pauses incohérentes pour la réplique {numero}. Refaire les mesures.')
    debit = estimer(ligne['text'], duree, pauses)
    alertes = list(prise['import_audio']['alertes'])
    motifs = {}
    if not q['marks']:
        motifs['calage impossible'] = 60
    if not q['heard'].strip():
        motifs['mot non reconnu'] = 20
    elif cer > (.5 if sum(c.isalpha() for c in ligne['text']) <= 5 else .25):
        motifs['écart au texte'] = round(min(95., 70 * cer), 3)
    if m['head'] > .08:
        motifs['début brusque'] = 4
    if m['tail'] > .056:
        motifs['fin brusque'] = 7
    alertes.extend(motifs)
    return dict(name=nom, modele='import', var=prise['variant'], ref='', continuite={},
                duree=duree, pitch=m['pitch'], fin=m['end'], ton=ligne['direction']['ton'],
                cer=cer, entendu=q['heard'], debit_fr=debit, signaux=m['alerte'],
                revoir=alertes, motifs=motifs, cout=round(sum(motifs.values()), 3),
                couleur=None, entrainement={})


def _charger(racine, scene, rows, lot):
    identifiant(lot)
    base = local(local(racine, 'takes'), lot)
    if not base.is_dir():
        raise ValueError('Lot d’import absent. Préparer les prises avant le montage.')
    fichiers = sorted(p.name for p in base.iterdir())
    if not fichiers or len(fichiers) > 2 * MAX_AJOUTS:
        raise ValueError('Lot d’import vide ou trop volumineux.')
    cles = [identifiant(nom[:-4]) for nom in fichiers if nom.endswith('.wav')]
    if set(fichiers) != {cle + ext for cle in cles for ext in ('.json', '.wav')}:
        raise ValueError('Lot d’import incomplet. Vérifier les prises et leurs fiches.')
    for cle in cles:
        prise = lire_json(local(base, cle + '.json'))
        ligne = rows.get(str(prise.get('line')))
        if (not ligne or prise.get('model') != 'import' or prise.get('scene') != scene
                or prise.get('id') != cle or prise.get('p') != ligne['p']
                or prise.get('original') != ligne['text'] or prise.get('text') != ligne['text']):
            raise ValueError('Le WAV correspond à une autre scène, une autre voix ou un autre texte.')
        numero = ligne['i']
        son = lire_wav(base, cle, prise['import_audio'])
        try:
            q = _fiche(racine, 'qualite', lot, cle)
            m = _fiche(racine, 'performance', lot, cle)
        except ValueError as exc:
            raise ValueError(f'Calage ou mesures manquants pour la réplique {numero}.') from exc
        # Signatures utilisées par aligner.py et mesurer.py, sans recharger les modèles.
        sig = sha256(son)
        sig.update(ligne['text'].encode('utf8'))
        if q.get('text') != ligne['text'] or q.get('sig') != sig.hexdigest():
            raise ValueError(f'Le calage de la réplique {numero} est à refaire.')
        sig.update(b'-p3')
        if m.get('sig') != sig.hexdigest():
            raise ValueError(f'Les mesures de la réplique {numero} sont à refaire.')
        try:
            yield ligne, _option(ligne, lot + '/' + cle, prise, q, m)
        except (KeyError, TypeError, OverflowError) as exc:
            raise ValueError(f'Analyse incomplète pour la réplique {numero}.') from exc


def _calage(racine, choix):
    noms = choix['name'].split('/')
    if len(noms) != 2:
        raise ValueError('Nom de prise incorrect.')
    return _fiche(racine, 'qualite', *map(identifiant, noms))


def _appui(racine, ligne):
    """Laisser le WAV jouable si le mot demandé n’a pas de repère fiable."""
    if 'accent_suspendu' in ligne:
        ligne.setdefault('accent', ligne.pop('accent_suspendu'))
    choix = ligne['choix']
    if not ligne.get('accent') or choix.get('modele') != 'import':
        return
    from prosodie.appui_fr import localiser

    q = _calage(racine, choix)
    try:
        localiser(q, ligne['accent'])
    except ValueError:
        ligne['accent_suspendu'] = ligne.pop('accent')
        alerte = 'Appui ignoré. Le mot demandé est mal calé dans ce WAV.'
        # La relecture JSON d’une sélection peut dissocier choix et option.
        for option in [choix, *ligne['options']]:
            if option['name'] == choix['name'] and alerte not in option['revoir']:
                option['revoir'].append(alerte)


def _paires(racine, sequence, changements):
    """Une prise séparée délie le raccord. Resélectionner la paire restitue son souffle."""
    from continuite import partenaires

    indices = partenaires(sequence)
    for i, j in indices.items():
        if i > j or {i, j}.isdisjoint(changements):
            continue
        avant, apres = sequence[i - 1], sequence[j - 1]
        apres.pop('continu', None)
        a, b = (item['choix'].get('continuite') or {} for item in (avant, apres))
        groupe = a.get('groupe')
        if not groupe or a.get('partie') != 1 or b.get('partie') != 2 or groupe != b.get('groupe'):
            continue

        q1, q2 = _calage(racine, avant['choix']), _calage(racine, apres['choix'])
        pause = round(max(.085, min(2.2, q1['d'] - q1['end'] + q2['start'])), 4)
        apres['continu'] = dict(origine=groupe, pause=pause, precedente=i)


def selectionner(racine: Path, plan: dict, lots: list[str], *,
                 sel: dict | None = None, choix: dict[str, str] | None = None) -> dict:
    """Ajouter les variantes en fin de liste sans changer le choix courant.

    Sans sélection de départ, chaque ligne requiert une prise. Le premier WAV
    de chaque ligne est choisi par défaut. Les choix explicites sont prioritaires.
    """
    racine = Path(racine).resolve()
    origine = lignes(plan)
    nouveau = deepcopy(plan if sel is None else sel)
    rows = lignes(nouveau)
    if (nouveau['id'] != plan['id'] or rows.keys() != origine.keys()
            or any(row[k] != origine[n][k] for n, row in rows.items() for k in ('text', 'p'))):
        raise ValueError('La sélection ne correspond plus à cette scène.')
    if not isinstance(lots, (list, tuple)) or any(not isinstance(lot, str) for lot in lots):
        raise ValueError('Liste de lots de prises attendue.')
    if choix is None:
        choix = {}
    if not isinstance(choix, dict) or not choix.keys() <= rows.keys():
        raise ValueError('Vérifier les numéros des répliques à modifier.')
    if sel is None:
        for row in rows.values():
            row['options'] = []
            row.pop('choix', None)
            row.pop('continu', None)
    for lot in dict.fromkeys(lots):
        for row, proposition in _charger(racine, plan['id'], rows, lot):
            if not any(x['name'] == proposition['name'] for x in row['options']):
                row['options'].append(proposition)

    changements = set()
    for numero, row in rows.items():
        options = row['options']
        if not options:
            raise ValueError(f'Il manque une prise pour la réplique {numero}.')
        if len(options) > MAX_OPTIONS:
            raise ValueError(f'La réplique {numero} dépasse {MAX_OPTIONS} prises.')
        avant = row.get('choix', {}).get('name')
        nom = choix.get(numero, options[0]['name'] if sel is None else avant)
        prise = next((o for o in options if o['name'] == nom), None)
        if prise is None:
            raise ValueError(f'Prise absente de la réplique {numero}. Recharger la sélection.')
        if avant != nom:
            changements.add(row['i'])
            row['choix'] = prise
        _appui(racine, row)
    _paires(racine, nouveau['lines'], changements)
    return nouveau


def reglages(sel: dict, settings: dict) -> dict:
    """Préserver les pauses, le phrasé et les respirations des interprètes."""
    resultat = deepcopy(settings)
    options = resultat.get(sel['id'], resultat)
    for row in sel['lines']:
        if row['choix'].get('modele') != 'import':
            continue
        params = options.setdefault(str(row['i']), {})
        params.setdefault('appuis', 0.)
        params.setdefault('garder_pauses', True)
        if params.get('respiration') == {'intensite': .8}:
            params.pop('respiration')
    return resultat
