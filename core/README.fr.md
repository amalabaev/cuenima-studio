# Cuenima Core

[English](README.md) · `cuenima-core` · Version `0.2.0.dev4` · Python 3.11 ou supérieur

Choisissez deux intentions de jeu et le mot où la voix doit basculer. Examinez la courbe sur le processeur ou appliquez-la à une génération locale de Qwen3-TTS 12Hz 1.7B Base.

Le paquet fournit 26 nuances, un estimateur de durée par langue (français et anglais expérimental) et un suivi facultatif du mot pendant le décodage. La bibliothèque standard de Python suffit pour la démonstration, les vecteurs et les tests. Le composant ne télécharge aucun modèle et n’ouvre ni serveur ni microphone.

<!-- checkout -->
**[▶ Écouter Core 0.2 en anglais](https://amalabaev.github.io/cuenima-core/?lang=fr#haircut)** · [Montage WAV de 44 s](https://amalabaev.github.io/cuenima-core/cuenima-core-0.2-english.wav) · [Exemples en français](https://amalabaev.github.io/cuenima-core/#fr) · [Prises et réglages](https://github.com/amalabaev/cuenima-core/blob/main/demo/README.md)

« Sacrée coupe. **Attends**, c’est toi qui as fait ça ? » Écoutez [Ben](https://amalabaev.github.io/cuenima-core/?lang=fr#haircut) enchaîner l’ironie et la gêne avec le bouton **Écouter A puis B**. Passez à [Maya](https://amalabaev.github.io/cuenima-core/?lang=fr#wifi) pour entendre deux réactions différentes après un début identique.

Les six paires ont été choisies à l’oreille parmi des essais sur cinq voix de synthèse. Les trois premières comparent Qwen Base et Core. Les deux suivantes confrontent une première prise dirigée au choix automatique. La dernière fait varier l’intensité de la réaction. Pour écouter hors connexion, extrayez le [ZIP de la démo Core](https://github.com/amalabaev/cuenima-core/releases/download/v0.2.0.dev4/cuenima-core-0.2-demo.zip) et ouvrez son fichier `demo/index.html`.

**Nouveautés de la préversion 0.2** · [Comparer les interprétations](#écouter-plusieurs-interprétations) · [Rejouer la fin](#garder-lentrée-et-rejouer-la-réaction) · [Résultats d’écoute](VALIDATION.md) · [Calcul des vecteurs](../research/README.md) · [Licences](../LICENSING.md)
<!-- /checkout -->

## Essai hors connexion

À partir de ce dossier, lancez les commandes suivantes. Sous Windows, `py -3.11` peut remplacer `python`.

```sh
python -B -S -X utf8 -m cuenima_core --pivot Cache
python -B -S -X utf8 -m cuenima_core --language en --pivot Hide
python -B -S -X utf8 -m unittest discover -s tests -v
```

Dans « Chut, elle arrive. Cache le gâteau ! », la voix passe du secret à la peur sur « Cache ». L’estimation donne une réplique de 1,806 s et une bascule à 0,937 s. Au pas 12, les deux coefficients valent environ 0,2444 et 0,6634. La dernière colonne donne la norme du vecteur effectivement calculé pour le bloc 14. Ajoutez `--json` pour obtenir les 184 paires de coefficients.

Pour installer le paquet, ouvrez un environnement Python muni de pip et lancez depuis le dossier de `pyproject.toml` la commande suivante.

```sh
python -m pip --disable-pip-version-check install --no-index --no-deps --no-build-isolation .
```

La construction PEP 517 utilise uniquement des fichiers locaux et la bibliothèque standard. Pour obtenir une roue réinstallable, utilisez `python -m pip --disable-pip-version-check wheel --no-index --no-deps --no-build-isolation .`. Le studio et les modèles restent indépendants du paquet.

## Répliques en anglais · version de développement

```python
from cuenima_core import Plan, ENGLISH_DIRECTIONS

line = Plan("Shh, she's coming. Hide the cake!", "secret", "fear",
            language="en", pivot="Hide", intensity=60)
print(line.qwen_language, line.duration_s, line.switch_s)
print(sorted(ENGLISH_DIRECTIONS))
```

Le français reste la langue par défaut. Pour l’anglais, précisez `language="en"` et utilisez de préférence une référence en anglais avec sa transcription. La commande accepte `--language en` ou `--language fr`. L’API accepte aussi les noms `English` et `French`. Une autre valeur déclenche une erreur.

Les 26 noms anglais reprennent les clés des intentions françaises. L’estimation anglaise tient compte des syllabes, des mots courts, des contractions, des nombres et des pauses. Un mot comme « can » ne sélectionne pas « can’t ». La consigne fixe un repère approximatif. Les directions anglaises proviennent de consignes et de débuts de répliques en anglais. L’intention neutre ne modifie rien. Parmi les 25 autres, l’ironie et la gêne utilisent chacune plusieurs consignes. Le suivi du mot conserve son étalonnage initial.

Le fragment exporté par `to_studio()` conserve le champ `language` pour l’anglais. Lisez-le avec Core 0.2 ou ultérieur. Les anciens lecteurs qui ignorent ce champ risquent de produire une voix française.

### Comparer les deux jeux de directions

`language="en"` sélectionne la langue, le rythme et les nouvelles directions anglaises. Ajoutez `bank="fr"` pour conserver les anciennes directions sur le même texte anglais. Depuis les sources, lancez cet exemple dans votre environnement Qwen, avec un portrait anglophone autorisé.

```python
import torch
from examples.compare import compare_banks

test = Plan("You're still recording, aren't you?", "dry_irony", "embarrassment",
            pivot="aren't", intensity=63, language="en")
avant, apres = compare_banks(api, prompt, test, reset_seed=torch.manual_seed,
                             seed=42, live=True)
```

Ces deux prises sont dirigées en anglais. La fonction `compare` permet de comparer le résultat avec une prise sans intervention. Pour essayer les anciennes directions hors connexion, ajoutez `--language en --bank fr`. L’API refuse les directions anglaises sur une réplique française. Les [essais](VALIDATION.md) précisent les limites observées.

Pour une ironie plus appuyée, essayez `Plan("Wow, you're a real genius.", "dry_irony", language="en", bank="en-dry", intensity=72)`. Cette option expérimentale remplace uniquement la direction d’ironie. Écoutez les deux versions, car les pauses peuvent s’allonger et le timbre changer.

### Surveiller le timbre

Si le personnage change de voix dès le premier mot, essayez `en-wry`. Cette variante expérimentale adoucit le premier pas du décodeur et filtre une partie des variations liées aux descriptions de voix. Écoutez séparément la ressemblance avec le personnage et le mordant de la réplique. Le ton peut s’adoucir ou le timbre changer malgré le filtre. Le réglage anglais par défaut reste `en`.

```python
from cuenima_core import Plan

replique = Plan("Lovely. Another password reset.", "dry_irony",
                intensity=72, language="en", bank="en-wry")
```

Depuis les sources, utilisez `examples.compare.compare_irony(api, prompt, replique, reset_seed=torch.manual_seed, seed=26)` dans votre environnement Qwen. Les deux prises utilisent le même texte, la même voix, la même intensité et la même graine. La première utilise `en`, la seconde `en-wry`. Ajoutez `live=True` pour une transition. Pour examiner le plan sans synthèse, lancez `python -m cuenima_core --language en --bank en-wry --text "Lovely." --start dry_irony --end dry_irony`.

Depuis les sources, `examples.compare.suggest_irony_bank(scores)` propose un réglage de départ pour un personnage. Utilisez au moins trois phrases. Chaque ligne contient quatre similarités cosinus fournies par votre propre encodeur vocal, dans l’ordre `(en_vs_portrait, en_vs_neutre, wry_vs_portrait, wry_vs_neutre)`. Gardez la même graine pour chaque paire et son témoin neutre. Cette règle expérimentale préfère `en-wry` si l’écart moyen est positif et si une majorité stricte de paires progressent. Elle ne peut évaluer le jeu ni détecter un bruit parasite. Vérifiez surtout le premier mot et les sons qui le précèdent.

### Faire porter l’ironie sur un mot anglais

```python
from cuenima_core import Plan

replique = Plan("Sure, I love group chats. Oh, you started it.",
                "dry_irony", "embarrassment", language="en", bank="en-wry",
                accent="love", pivot="Oh", intensity=70)
```

L’effet démarre doucement, augmente brièvement autour du mot choisi puis retombe. Le mot doit apparaître une seule fois et se trouver dans le passage ironique initial. Son emplacement est estimé avant la synthèse. Seul le pivot peut suivre la progression réelle du décodeur. L’accent peut agir sur la durée, la hauteur ou la respiration et manquer la syllabe visée. Sans `accent`, la courbe reste inchangée.

Depuis les sources, `examples.compare.compare_prosody(api, prompt, replique, reset_seed=torch.manual_seed, seed=68, live=True)` permet d’écouter le même réglage sans puis avec accent. Pour inspecter la courbe sur le processeur, utilisez `python -m cuenima_core --language en --bank en-wry --text "Lovely." --start dry_irony --end dry_irony --accent Lovely`.

Après synthèse, repérez une pause avec `review_gaps(samples, sr, minimum_s=0.12)` puis écoutez-la. Si elle s’étend de 0,99 à 2,02 s, la fonction `retime_pause(samples, sr, at_s=1.5, duration_s=0.42)` de `cuenima_core` renvoie une nouvelle liste mono avec une pause de 420 ms. Elle recherche une zone de faible énergie, conserve au moins 40 ms à chaque bord et applique deux fondus de 10 ms à l’intérieur. Vérifiez les respirations et le bruit de fond. Les échantillons d’origine restent intacts. Décalez les repères suivants de la variation de durée ou refaites l’alignement sur la prise finale.

## Préparer une direction

```python
from cuenima_core import PALETTE, Plan

cue = Plan("Chut, elle arrive. Cache le gâteau !",
           "secret", "peur", pivot="Cache", intensity=60)
print(cue.duration_s, cue.switch_s)
print(cue.gains[12])
delta = cue.vector(layer=14, step=12)
assert len(delta) == 2048
assert Plan.from_studio(cue.to_studio()) == cue
print(PALETTE["peur"])
```

- Pour garder la même intention, utilisez par exemple `Plan("On y va ?", "complice")`. `PALETTE` associe chaque clé à son intitulé français. `conversation` désigne le jeu neutre.
- `intensity` va de 0 à 100 et vaut 68 par défaut. Zéro désactive le contrôle. Les coefficients peuvent dépasser 1. Ils agissent sur les états internes et ne règlent pas le volume du son.
- `pivot` accepte un mot ou un groupe de mots unique. La recherche tolère les différences de casse, d’accents et d’apostrophes. Pour placer la bascule à 65 % de la durée estimée, utilisez `center=65` à la place de `pivot`. Sans repère, deux intentions basculent à mi-parcours. La réplique peut contenir jusqu’à 165 caractères.
- `Plan.from_studio(ligne)` lit les champs `text` et `expression` d’une réplique du studio. Pour conserver l’intervenant et le reste du dialogue, appliquez `ligne.update(cue.to_studio())`. La distribution et le décor restent en dehors du calcul.
- La courbe avance de 12,5 pas par seconde. Elle amorce la transition avant le repère et atténue progressivement les interventions. La banque distingue le premier pas des suivants aux blocs 8, 11, 14, 17 et 20, numérotés à partir de zéro. `vector` fournit une copie indépendante de 2 048 valeurs flottantes sur 32 bits.

## Intégration avec un modèle Qwen déjà chargé

La fonction `generate` appelle une fois le moteur. Ses paramètres figurent dans `cuenima_core/_render.py`. Préparez votre instance locale `Qwen3TTSModel` et une voix que vous êtes autorisé à utiliser. Exécutez l’exemple dans le contexte d’inférence de votre application. Le suivi en direct demande une référence audio avec transcription, en mode ICL et sans diffusion en continu.

```python
from cuenima_core import generate

# L’application fournit api, samples, sample_rate et transcript.
prompt = api.create_voice_clone_prompt(
    ref_audio=(samples, sample_rate), ref_text=transcript, x_vector_only_mode=False
)[0]
(waveforms, sr), trace = generate(api, prompt, cue, live=True)
print(trace.mode, trace.reason, trace.passage_s)
```

Pour une intégration directe, importez `steer` depuis `cuenima_core` puis encadrez un seul appel du moteur par `with steer(api, cue) as trace:`. Passez au moteur `text=[cue.spoken_text]`, `language=[cue.qwen_language]`, `voice_clone_prompt=[prompt]` et `non_streaming_mode=True`. Le suivi ajoute à `steer` les arguments `follow=prompt` et `rotary=apply_multimodal_rotary_pos_emb`, comme dans `cuenima_core/_render.py`.

Le suivi observe seize têtes d’attention du bloc 3. `trace.mode` vaut `tracking` pour le suivi, `timed` pour l’estimation et `inactive` en l’absence de contrôle. Si un prérequis manque avant le décodage, la courbe estimée reste disponible et `trace.reason` explique le repli. Sans franchissement observé, `trace.passage_s` vaut `None`. Une incompatibilité détectée pendant la génération provoque une erreur et le retrait des interventions temporaires.

## Écouter plusieurs interprétations

Choisissez une réplique courte en anglais qui commence par une remarque ironique. Indiquez le mot à appuyer puis, si la situation s’y prête, celui où la gêne doit apparaître. Réservez une instance locale de Qwen 1.7B Base et son générateur aléatoire pendant toute l’opération. Le moteur bloque les appels concurrents à Core sur ce décodeur. L’application reste responsable des autres accès au modèle et au générateur aléatoire du processus. Utilisez `api` et l’élément `prompt` de l’exemple précédent. Cette option demande NumPy, PyTorch et l’encodeur de voix du modèle hôte. La préparation du texte reste autonome.

```python
from cuenima_core import Plan, RetakeError, audition, retake
import torch

cue = Plan("Nice parking. Wait, is that your car?",
           "dry_irony", "embarrassment", language="en",
           bank="en-wry", accent="parking", pivot="Wait", intensity=70)
with torch.inference_mode():
    session = audition(api, prompt, cue, reset_seed=torch.manual_seed, seed=42)

print(session.report()["selected"], session.warnings)
if session.selected is not None:
    original = session.selected.take
    samples, sr = original.samples, original.sample_rate
    print(original.name, sr, session.selected.warnings)
```

Un essai complet enregistre successivement un témoin neutre et six interprétations. Prévoyez ce temps de calcul avant le montage. La première prise dirigée suit votre plan. Les suivantes modifient la graine aléatoire, le jeu de directions, l’accent ou l’intensité. Examinez les variantes avec `readings(cue, seed=42)` avant de lancer le rendu. Avec `takes=2` à `takes=6`, vous obtenez les premières prises de la liste en plus du témoin. L’option `takes="compact"` produit cinq enregistrements au total. Elle garde la prise accentuée et la prise standard sur les deux graines, avec une intensité standard réduite sur la seconde graine. Elle omet les deux lectures `en-wry` sans accent. Le résultat peut changer. Gardez les six variantes pour les répliques délicates.

Pour une réplique très courte comme « I can hardly wait », écoutez également `session.control.samples`. Le contexte peut donner un sens ironique au témoin neutre. Cette prise reste hors classement. Le [test des répliques courtes](VALIDATION.md) montre un avantage limité pour le tri automatique.

Le tri s’appuie sur un petit modèle de préférence appris sur des voix anglaises de synthèse. Il compare aussi le timbre au portrait et au témoin, vérifie des extraits courts et examine le rythme. Les enregistrements restent intacts. Confrontez `session.selected` à `session.alternate` et écoutez les passages signalés par `check_at_s`. Les deux recommandations peuvent valoir `None`. Toutes les prises dirigées restent accessibles dans `session.ranked`, y compris celles écartées. Les scores ne sont comparables qu’au sein de la même réplique. Vérifiez les mots et le changement de ton à l’oreille. La meilleure pointe d’ironie peut déboucher sur une excuse peu crédible.

Utilisez `on_take=callback` pour sauvegarder chaque prise après le retrait des interventions sur le modèle. Conservez les tableaux audio intacts. `session.report()` regroupe les graines, scores et avertissements sans le texte, les échantillons ni les vecteurs de voix. Pour réexaminer une sélection sans nouvelle synthèse, passez les objets `Take` de la même voix et de la même réplique à `rank_takes(api, prompt, control, takes)` dans le même contexte d’inférence.

Si votre application dispose d’un second encodeur de voix, l’exemple `examples.compare.suggest_voice_alternative(session, scores)` peut suggérer une autre prise à écouter. Fournissez un dictionnaire associant chaque nom de prise admissible aux deux similarités cosinus externes `(portrait, neutre)` calculées avec ce second encodeur. Les seuils expérimentaux dépendent de l’encodeur. La sélection principale reste intacte.

### Garder l’entrée et rejouer la réaction

Après écoute, choisissez une réplique suivie en direct avec une pause nette près du mot de bascule. Gardez le même modèle, la référence, les réglages et la prise d’origine.

```python
if session.selected is not None:
    with torch.inference_mode():
        try:
            alt = retake(api, prompt, original, reset_seed=torch.manual_seed, seed=213)
        except RetakeError as error:
            print(error)
        else:
            print(alt.preserved_s, alt.continuation_seed)
            alternative = alt.take.samples
```

Pour écouter la fin seule après une reprise réussie, posez `cut = alt.preserved_samples + alt.fade_samples` et comparez `original.samples[cut:]` à `alt.take.samples[cut:]`. La partie commune peut masquer un changement de timbre dans la mesure de la phrase entière. Vérifiez ensuite la transition dans son contexte.

Pour contrôler séparément la seconde intention, essayez `retake(api, prompt, original, reset_seed=torch.manual_seed, reaction_intensity=90)` dans le même contexte d’inférence. En omettant `seed`, vous conservez la suite de tirages du début de la réplique. Vous pouvez aussi combiner les deux réglages. Repartez de la prise initiale à chaque nouvel essai.

Dans un `Plan` anglais qui passe de l’ironie à la gêne sur un mot, `reaction_intensity` permet de fixer la dose finale entre 0 et 100. La première moitié de la transition reste inchangée. L’intensité évolue ensuite progressivement vers la cible. Même à zéro, une part de l’intention subsiste pendant la transition. À forte dose, le débit, les mots ou le timbre peuvent changer. L’interface en ligne de commande accepte `--reaction-intensity`. Le champ JSON `dose_fin` figure dans l’expression uniquement quand le réglage est demandé.

La reprise rejoue toute la phrase. Si vous fournissez une seconde graine, elle intervient dans la pause. Elle contrôle la ressemblance du début et raccorde la nouvelle fin par un fondu de 30 ms dans un creux sonore commun. Avant toute modification de volume ou exportation, les `alt.preserved_samples` premiers échantillons sont identiques à ceux de la prise initiale. En cas de `RetakeError`, conservez l’original. Un contrôle supplémentaire refuse les variations extrêmes de durée de parole après le raccord. Il mesure l’énergie sonore et ne garantit pas l’exactitude des mots. Réécoutez la fin pour détecter un changement de timbre ou un mot manquant. Gardez les deux graines, le plan et l’audio d’origine. Recalez les mouvements de bouche après le raccord.

## Comparer deux prises

Depuis les sources, réutilisez la même voix et réinitialisez le générateur avant chaque prise. Cet exemple suppose que le modèle, le portrait et la consigne ci-dessus sont prêts dans votre application.

```python
import torch
from examples.compare import compare

with torch.inference_mode():
    first, second = compare(api, prompt, cue, reset_seed=torch.manual_seed, seed=42)
(wav_a, sr_a), trace_a = first
(wav_b, sr_b), trace_b = second
print(trace_a.mode, trace_b.mode)
```

Pour repérer les reprises de son après une pause, importez `review_gaps` depuis `cuenima_core` et examinez `review_gaps(wav_b[0], sr_b)`. Chaque paire indique le début et la fin d’une plage calme d’au moins 0,8 seconde suivie d’un son. Une pause peut être volontaire. L’outil laisse le signal intact.

Surveillez les changements de timbre et les mots avalés. À graine égale, les tirages peuvent diverger. Cette fonction modifie l’état du générateur aléatoire. Réservez le modèle pour les deux appels.

Les [essais sur le modèle réel](VALIDATION.md) incluent des paires françaises et anglaises. La suite automatique reste autonome.

## Limites et origines

Réservez le moteur à cet appel jusqu’à la sortie du contexte. Les interventions affectent tout autre appel simultané au même décodeur. Utilisez une réplique par appel, le cache du décodeur, un seul jeton par pas après le préfixe et au maximum 184 pas. L’architecture attendue comprend 28 blocs de largeur 2 048. La sortie d’un bloc doit être un tuple commençant par son état caché. L’intégration suit l’interface `qwen-tts` 0.1.1 du studio. Les autres variantes, graphes compilés et architectures restent à vérifier.

Le suivi estime le passage sur le mot. Seule la réécoute permet de juger sa prononciation. Les échanges avec le processeur à chaque pas peuvent ralentir une génération accélérée. De faibles différences d’arrondi avec le studio sont possibles. La conduite propre aux portraits, le double contexte, le traitement audio et le calage final restent hors de ce composant. Les essais hors connexion utilisent les données réelles pour le calcul et des états simulés pour le décodeur. Ils ne mesurent pas la qualité d’une synthèse réelle.

La [notice d’attribution](cuenima_core/NOTICE.md) indique les origines des directions, le code de durée Apache-2.0 et les coefficients de durée CC BY-SA 4.0. Ces mentions s’appliquent aux seuls composants indiqués.

## Licences

Le [code et les vecteurs](LICENSE) sont sous Apache 2.0. Le [profil de durée français](LICENSES/CC-BY-SA-4.0.txt) est sous CC BY-SA 4.0. Conserve les [crédits](NOTICE). Les médias de démonstration du dépôt Git sont sous CC BY 4.0.
