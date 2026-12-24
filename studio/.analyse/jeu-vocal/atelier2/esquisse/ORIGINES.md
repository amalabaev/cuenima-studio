# Voix et logiciel de la préécoute

Ces répliques sont des voix de synthèse. Le moteur français s’exécute sur le processeur avec cinq profils fournis par Kyutai. Il n’accepte ni fichier vocal personnel ni adresse Internet en entrée.

## Modèle

[Kyutai, Pocket TTS sans clonage](https://huggingface.co/kyutai/pocket-tts-without-voice-cloning), [version des fichiers français](https://huggingface.co/kyutai/pocket-tts-without-voice-cloning/tree/0fc18535ef60b43603130f82832a2b6dbbe6b04b/languages/french), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). Les poids et les profils sont conservés sans modification sur disque. Le calcul sur processeur compatible réduit temporairement la précision de certaines couches. Le module adapte la prononciation, les creux et la cadence de la prise synthétique.

## Profils

Les noms sont les repères du [catalogue de Kyutai](https://huggingface.co/kyutai/tts-voices). Chaque profil précalculé appartient à la version française du modèle. Les conditions indiquées ci-dessous concernent les enregistrements à l’origine de ces profils.

| Nom affiché | Identifiant | Source indiquée par Kyutai | Licence de la source |
| --- | --- | --- | --- |
| Estelle | estelle | [Unmute, developpeuse-3](https://huggingface.co/kyutai/tts-voices/blob/main/unmute-prod-website/developpeuse-3.wav) | CC0 |
| Paul | paul | [VCTK, p259](https://huggingface.co/kyutai/tts-voices/blob/main/vctk/p259_023_enhanced.wav) | CC BY 4.0 |
| Caro | caro_davy | [Voice-Zero, Caro Davy](https://huggingface.co/kyutai/tts-voices/blob/main/voice-zero/caro_davy.wav) | CC0 |
| Anna | anna | [VCTK, p228](https://huggingface.co/kyutai/tts-voices/blob/main/vctk/p228_023_enhanced.wav) | CC BY 4.0 |
| Marius | marius | [Unmute Voice Donation, Selfie](https://huggingface.co/kyutai/tts-voices/blob/main/voice-donations/Selfie.wav) | CC0 |

Les enregistrements [VCTK, version 0.92](https://datashare.ed.ac.uk/handle/10283/3443) proviennent de Junichi Yamagishi, Christophe Veaux et Kirsten MacDonald, Centre for Speech Technology Research, Université d’Édimbourg, 2019. Kyutai signale avoir nettoyé les versions portant la mention « enhanced ». Les licences [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr) et [CC0](https://creativecommons.org/publicdomain/zero/1.0/deed.fr) sont consultables en français. Les profils issus de collections réservées au non-commercial ne font pas partie de cette sélection.

## Code tiers

Le studio utilise [Pocket TTS 4.0.1 de Kyutai](https://pypi.org/project/pocket-tts/4.0.1/) et [NumPy 2.2.6](https://pypi.org/project/numpy/2.2.6/). Les notices des paquets locaux sont conservées dans le sous-dossier lib, respectivement dans pocket_tts-4.0.1.dist-info/licenses/LICENSE et numpy-2.2.6.dist-info/LICENSE.txt. L’installation de base du studio fournit PyTorch, SciPy et les bibliothèques Python associées.

Les inflexions entendues varient selon la langue des enregistrements d’origine. L’âge apparent, la couleur et l’accent décrivent une écoute des rendus synthétiques.
