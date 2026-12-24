"""Actualiser un montage sans exposer un demi-rendu.

Le journal contient la demande complète et, le temps de la publication, la
liste des fichiers préparés. Le renommage de l'archive dans Versions est le
point de validation. Avant ce renommage, toute reprise restaure les originaux.
Après lui, seule la confirmation de fin reste à faire. Les prises ne changent
ni d'identité ni d'ordre lors d'une retouche de montage.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import time
import wave

X = Path(__file__).resolve().parents[1]
OUT = X.parents[1] / 'output' / 'Jeu-vocal' / 'Creations'
_FORMAT = 1


def _verifier(ok, message):
    if not ok:
        raise ValueError(message)


def _journal(n):
    _verifier(isinstance(n, str) and re.fullmatch(r's\d{6}_\d{6}_[a-f0-9]{4}', n),
              'Identifiant de montage invalide.')
    return X / 'studio' / (n + '-revision.json')


def en_attente(n):
    return _journal(n).is_file()


def _lire(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def _remplacer(src, dest):
    # Sous Windows un lecteur de métadonnées peut garder le fichier ouvert.
    for essai in range(6):
        try:
            src.replace(dest)
            return
        except PermissionError:
            if essai == 5:
                raise
            time.sleep(.065)


def _ecrire(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    contenu = json.dumps(d, ensure_ascii=False, allow_nan=False, indent=2)
    temporaire = p.with_name(p.name + '.' + secrets.token_hex(6) + '.part')
    try:
        with temporaire.open('x', encoding='utf8') as f:
            f.write(contenu)
            f.flush()
            os.fsync(f.fileno())
        _remplacer(temporaire, p)
    finally:
        temporaire.unlink(missing_ok=True)


@contextlib.contextmanager
def _exclusif(n):
    """Un redémarrage du serveur ne doit pas restaurer un calcul encore actif."""
    chemin = _journal(n).with_suffix('.lock')
    with chemin.open('a+b') as f:
        try:
            if os.name == 'nt':
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError('Montage occupé dans une autre session. Attendre sa fin.') from exc
        yield  # la fermeture du descripteur libère aussi le verrou en cas d'arrêt


def _version(n):
    # Même définition que celle utilisée par le comparateur, plus l'état privé.
    h = hashlib.sha256()
    for nom in ('Choix.json', 'Scene.json', 'Reperes.json'):
        h.update((OUT/n/nom).read_bytes())
    publique = h.hexdigest()[:24]
    for p in (OUT/n/'Distribution.json', X/'studio'/(n+'-projet.json'),
              X/'selection'/n/(n+'.json')):
        h.update(p.read_bytes())
    return publique, h.hexdigest()


def _sources(n, choix):
    rapport = _lire(OUT/n/'Distribution.json')
    sel = _lire(X/'selection'/n/(n+'.json'))
    cfg = _lire(X/'studio'/(n+'-projet.json'))
    scene = cfg['scene']
    nb = len(scene['lines'])
    _verifier(rapport['id'] == sel['id'] == scene['id'] == n and
              len(rapport['lines']) == len(sel['lines']) == nb and
              isinstance(choix, dict) and set(choix) == {str(i+1) for i in range(nb)},
              'Le montage a changé. Rouvrir les prises.')
    for i, (ligne, r, s) in enumerate(zip(scene['lines'], rapport['lines'], sel['lines']), 1):
        _verifier(ligne['i'] == r['i'] == s['i'] == i and
                  all(ligne[k] == r[k] == s[k] for k in ('p', 'text')),
                  f'Réplique {i} incohérente. Vérifier le montage précédent.')
        if cfg.get('preset') == 'core':
            from core_studio import verify_choices
            verify_choices(s['options'])
        cles = [t['name'] for t in s['options']]
        _verifier(cles == [t['key'] for t in r['options']] and
                  len(cles) == len(set(cles)) and choix[str(i)] in cles and
                  all(t.get('file') == f'{i:02d}-{j:02d}.wav' for j, t in enumerate(r['options'], 1)),
                  f'Choix incorrect ou ordre des prises modifié à la réplique {i}. Rouvrir le montage.')
    return cfg, sel


def demander(doc):
    """Valider sans toucher au montage ni écraser une demande en cas de refus."""
    from atelier import normaliser
    n = doc.get('id')
    journal = _journal(n)
    with _exclusif(n):
        _reprendre(n)
        version, base = _version(n)
        _verifier(doc.get('version') in (None, version), 'Ce montage a changé. Rouvrir ses prises.')
        _verifier(not doc.get('imports'), 'Enregistrer les nouveaux WAV dans une copie.')
        choix = doc.get('picks')
        cfg, _ = _sources(n, choix)
        scene = cfg['scene']
        changements = doc.get('changes', {})
        _verifier(isinstance(changements, dict) and changements.keys() <= choix.keys(),
                  'Numéro de réplique incorrect.')
        for k, ajust in changements.items():
            ligne = scene['lines'][int(k)-1]
            _verifier(isinstance(ajust, dict) and ajust.keys() <= {'gap', 'gain', 'jeu_air'},
                      f'Réglage incorrect à la réplique {k}.')
            for param, valeur in ajust.items():
                if valeur is None:
                    ligne.pop(param, None)
                else:
                    _verifier(param != 'gap' or (k != '1' and not ligne.get('ecoute')),
                              f'Départ fixe à la réplique {k}.')
                    ligne[param] = valeur
        demande = dict(format=_FORMAT, id=n, phase='demande', base=base,
                       scene=normaliser(scene, n), picks=choix)
        _ecrire(journal, demande)
    return n


class _Lot:
    """Trois espaces privés et uniquement les fichiers que le calcul a produits."""
    def __init__(self, n, demande):
        self.n = n
        self.stamp = demande['stamp']
        _verifier(re.fullmatch(r'\d{6}-\d{6}-\d{6}-[a-f0-9]{12}', self.stamp),
                  'Référence de montage temporaire incorrecte.')
        self.tag = n + '_r' + self.stamp[-12:]
        self.d = X/'studio'/'revisions'/self.tag
        self.sortie = self.d/'montage'
        self.audio = X/'audio'/self.tag/n
        self.selection = X/'selection'/self.tag/(n+'.json')
        self.projet = self.d/'projet.json'
        self.archive = OUT/n/'Versions'/self.stamp
        self.avant = self.d/'avant'
        self.racines = (self.d, self.audio.parent, self.selection.parent)

    def ouvrir(self):
        crees = []
        try:
            for d in self.racines:
                d.mkdir(parents=True, exist_ok=False)
                crees.append(d)
            self.sortie.mkdir()
        except BaseException:
            for d in reversed(crees):
                with contextlib.suppress(OSError):
                    d.rmdir()
            raise

    def fermer(self):
        # Aucun nettoyage récursif dans output ni dans un projet permanent.
        for p in self.racines:
            if (p.is_dir() and p.name == self.tag and not p.is_symlink()
                    and p.resolve() == p and p.parent in (X/'audio', X/'selection', X/'studio'/'revisions')):
                shutil.rmtree(p, ignore_errors=True)

    def chemins(self, nom):
        famille, relatif = nom.split('/', 1)
        racines = {
            'montage': (self.sortie, OUT/self.n, self.avant),
            'audio': (self.audio, X/'audio'/self.n/self.n, self.d/'ancien-audio'),
            'selection': (self.selection.parent, X/'selection'/self.n, self.d/'ancienne-selection'),
        }
        if nom == 'studio/projet.json':
            return self.projet, X/'studio'/(self.n+'-projet.json'), self.d/'ancien-projet.json'
        path = Path(relatif)
        _verifier(famille in racines and not path.anchor and '..' not in path.parts and
                  path.parts and path.parts[0].casefold() != 'versions', 'Fichier de montage incorrect.')
        return tuple(r / path for r in racines[famille])

    def fichiers(self):
        for famille, dossier in [('montage', self.sortie), ('audio', self.audio)]:
            for f in sorted(dossier.rglob('*')):
                if f.is_file():
                    yield famille + '/' + f.relative_to(dossier).as_posix()
        yield 'selection/' + self.selection.name
        yield 'studio/projet.json'


def _calculer(lot, demande):
    from atelier import controle, etat, livrer, options
    from atelier2 import imports
    from atelier2.seances import ecoute
    from continuite import recaler
    from mixage import mix
    n = lot.n
    choix = demande['picks']
    cfg, sel = _sources(n, choix)
    cfg['scene'] = scene = demande['scene']
    # Garder le classement validé, même après plusieurs copies ou changements
    # de moteur. Ne jamais refaire la sélection automatique ni une synthèse.
    for ligne, ecrite in zip(sel['lines'], scene['lines']):
        ligne.pop('continu', None)
        ligne.pop('accent_suspendu', None)
        for cle in ('gain', 'gap', 'ecoute', 'accent', 'jeu_air'):
            if cle in ecrite:
                ligne[cle] = ecrite[cle]
            else:
                ligne.pop(cle, None)
    sel = imports.selectionner(X, sel, [], sel=sel, choix=choix)
    recaler(sel['lines'])
    _ecrire(lot.selection, sel)
    _ecrire(lot.projet, cfg)
    _ecrire(lot.sortie/'Choix.json', choix)
    _ecrire(lot.sortie/'Scene.json', scene)
    controle(n)
    etat(n, 42, 'Montage des prises retenues')
    mix(lot.tag, [n], settings=imports.reglages(sel, options(sel)), keep=False)
    controle(n)
    etat(n, 76, 'Préparation des pistes et des repères')
    livrer(lot.audio, lot.sortie, sel, True, prises_existantes=OUT/n/'Prises')
    tl = _lire(lot.sortie/'Reperes.json')
    ecoute(n, sel, tl, dossier=lot.sortie)
    # Le cache de travail sera lui aussi déplacé. Ses chemins restent locaux.
    timeline = _lire(lot.audio/'timeline.json')
    for ligne in timeline['lines']:
        if ligne.get('dry'):
            rel = Path(ligne['dry']).relative_to(lot.audio)
            ligne['dry'] = str(X/'audio'/n/n/rel)
    _ecrire(lot.audio/'timeline.json', timeline)


def _valider(lot, demande):
    n = lot.n
    sortie = lot.sortie
    choix = demande['picks']
    tl = _lire(sortie/'Reperes.json')
    rapport = _lire(sortie/'Distribution.json')
    ecoute = _lire(sortie/'Ecoute.json')
    sel = _lire(lot.selection)
    _verifier(_lire(lot.projet)['scene'] == _lire(sortie/'Scene.json') == demande['scene']
              and _lire(sortie/'Choix.json') == choix and
              tl['id'] == rapport['id'] == sel['id'] == ecoute['id'] == n and
              len(tl['lines']) == len(rapport['lines']) == len(sel['lines']) == len(choix)
              and 0 < tl['duration'] == rapport['duration'], 'Montage temporaire incohérent.')
    for i, (t, r, s) in enumerate(zip(tl['lines'], rapport['lines'], sel['lines']), 1):
        cle = choix[str(i)]
        _verifier(t['i'] == r['i'] == s['i'] == i and t['prise'] == s['choix']['name'] == cle
                  and ecoute['lignes'][str(i)]['actuelle'] == cle
                  and [p['key'] for p in r['options'] if p['pick']] == [cle]
                  and [p['key'] for p in r['options']] == [p['name'] for p in s['options']],
                  f'La réplique {i} ne correspond pas à la prise demandée.')
        for j, option in enumerate(r['options'], 1):
            fichier = f'{i:02d}-{j:02d}.wav'
            _verifier(option['file'] == fichier and any((d/'Prises'/fichier).is_file()
                      for d in (sortie, OUT/n)), f'Fichier de prise absent à la réplique {i}.')
    for nom in ('Mix.wav', 'Voix.wav'):
        with wave.open(str(sortie/nom), 'rb') as f:
            _verifier(f.getframerate() == 48000 and f.getnchannels() == 2 and f.getnframes() > 0
                      and abs(f.getnframes()-tl['duration']*f.getframerate()) <= 1,
                      'Format ou durée de piste incohérents · '+nom)
            f.setpos(f.getnframes()-1)
            _verifier(len(f.readframes(1)) == f.getsampwidth()*f.getnchannels(),
                      'Fichier audio incomplet · '+nom)
    pistes = list((sortie/'Pistes').glob('*.wav'))
    _verifier(len(pistes) == len({l['p'] for l in sel['lines']}) and
              all(p.stat().st_size > 44 for p in pistes), 'Piste de rôle manquante ou incomplète.')
    for nom in ('Dialogue.srt', 'Bouches/timeline.json',
                'Bouches/timeline-30.json', 'Bouches/Partenaire.json'):
        _verifier((sortie/nom).is_file() and (sortie/nom).stat().st_size,
                  'Fichier de montage incomplet · '+nom)
    return tl['duration']


def _signature(p):
    s = p.stat()
    return [s.st_ino, s.st_size, s.st_mtime_ns]


def _sauvegarder(lot, demande):
    """Tous les originaux existent encore si la préparation de l'archive échoue."""
    _verifier(_version(lot.n)[1] == demande['base'],
              'Une autre version a été enregistrée. Rouvrir le montage.')
    lot.archive.parent.mkdir(exist_ok=True)
    _verifier(not lot.archive.exists(), 'Ce nom de version est déjà utilisé.')
    inventaire = {}
    for nom in lot.fichiers():
        src, dest, copie = lot.chemins(nom)
        _verifier(dest.resolve() == dest and not dest.is_symlink() and
                  (not dest.exists() or dest.is_file()), 'Fichier de destination indisponible · '+nom)
        dest.parent.mkdir(parents=True, exist_ok=True)
        original = None
        if dest.is_file():
            original = _signature(dest)
            copie.parent.mkdir(parents=True, exist_ok=True)
            try:
                # Une fois l'original remplacé, l'archive est l'unique lien
                # vers son contenu. Repli pour un disque sans liens physiques.
                os.link(dest, copie)
            except OSError:
                shutil.copy2(dest, copie)
        inventaire[nom] = [original, _signature(src)]
    demande.update(phase='publication', fichiers=inventaire)
    _ecrire(_journal(lot.n), demande)


def _publier(lot, demande):
    from atelier import controle
    for nom, (original, _) in demande['fichiers'].items():
        controle(lot.n)
        src, dest, _ = lot.chemins(nom)
        _verifier((_signature(dest) if dest.exists() else None) == original,
                  'Le fichier a changé pendant le montage · '+nom)
        _remplacer(src, dest)
    controle(lot.n)
    lot.avant.rename(lot.archive)


def _restaurer_fichier(lot, nom, original, nouveau):
    src, dest, copie = lot.chemins(nom)
    if src.exists():  # fichier à publier encore en attente
        return
    if original is not None and not copie.exists():  # restauration déjà effectuée
        # Le repli copy2 peut changer l'identifiant de fichier.
        _verifier(dest.is_file() and _signature(dest)[1:] == original[1:],
                  'Vérifier le fichier restauré avant de reprendre · '+nom)
        return
    _verifier(dest.is_file() and _signature(dest) == nouveau,
              'Fichier modifié en dehors du studio. Les deux versions sont conservées · '+nom)
    # Ne jamais supprimer une destination. Sa présence temporaire dans
    # le lot permet également de reprendre une restauration interrompue.
    if original is None:
        _remplacer(dest, src)
    else:
        _remplacer(copie, dest)


def _restaurer(lot, demande):
    conflit = None
    for nom, (original, nouveau) in reversed(list(demande['fichiers'].items())):
        try:
            _restaurer_fichier(lot, nom, original, nouveau)
        except (ValueError, OSError) as exc:
            # Un seul fichier occupé ne doit pas bloquer le retour des autres.
            if conflit is None:
                conflit = exc
    if conflit is not None:
        raise conflit  # Conserver le journal et les copies pour la prochaine reprise.


def _reprendre(n):
    """Avec le verrou. Retourne la demande intacte ou None si le rendu est validé."""
    journal = _journal(n)
    if not journal.is_file():
        return None
    d = _lire(journal)
    _verifier(d.get('id') == n and d.get('format') == _FORMAT and
              d.get('phase') in ('demande', 'calcul', 'publication'), 'Journal de montage incorrect.')
    if d['phase'] == 'demande':
        return d
    lot = _Lot(n, d)
    if d['phase'] == 'publication':
        if lot.archive.is_dir() and not lot.avant.exists():
            from atelier import etat
            duree = ('%.2f' % d['duree']).replace('.', ',')
            etat(n, 100, f'Mix prêt · {duree} s · version précédente dans Versions', fin=True)
            journal.unlink()
            lot.fermer()
            return None
        _restaurer(lot, d)
    d = {k: d[k] for k in ('format', 'id', 'base', 'scene', 'picks')}
    d['phase'] = 'demande'
    _ecrire(journal, d)
    lot.fermer()
    return d


def recuperer(n):
    """Hors du travail actif, restaurer les fichiers avant toute consultation."""
    if not en_attente(n):
        return False
    with _exclusif(n):
        return _reprendre(n) is not None


def executer(n):
    """Un calcul de remontage ne doit jamais solliciter les moteurs de voix."""
    from atelier import controle, etat
    with _exclusif(n):
        d = _reprendre(n)
        if d is None:
            return
        _verifier(_version(n)[1] == d['base'],
                  'Le montage précédent a changé. Rouvrir les prises avant de relancer.')
        d.update(phase='calcul', stamp=dt.datetime.now().strftime('%y%m%d-%H%M%S-%f-')+secrets.token_hex(6))
        lot = _Lot(n, d)
        lot.ouvrir()
        try:
            _ecrire(_journal(n), d)
        except BaseException:
            lot.fermer()
            raise
        try:
            etat(n, 5, 'Reprise exacte des prises et des réglages')
            controle(n)
            _calculer(lot, d)
            controle(n)
            d['duree'] = _valider(lot, d)
            etat(n, 95, 'Vérification de la version précédente')
            _sauvegarder(lot, d)
            _publier(lot, d)
        finally:
            _reprendre(n)
