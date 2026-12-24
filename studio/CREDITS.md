# Crédits et conditions d’utilisation

## Studio local

Les contributeurs de Cuenima diffusent le code original et leurs droits sur les six fichiers NPZ sous Apache 2.0. L’importeur Python pour Blender relève de GPL-3.0-or-later. Les paramètres SUMM-RE sont sous CC BY-SA 4.0. Le profil SIWIS, les matrices locales de lecture et les exemples sonores sont sous CC BY 4.0. Les crédits ci-dessous et les avis propres aux fichiers doivent accompagner les copies. La marque Cuenima reste réservée.

Les dix portraits de départ et les guides expressifs sont des créations de synthèse obtenues avec [Qwen VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3) ou [VoxCPM2](https://huggingface.co/openbmb/VoxCPM2/tree/7936080b41163874f38610f46f438e2c0757f9fd). Certains guides utilisent un portrait synthétique antérieur. Leurs fichiers JSON indiquent le modèle et le lien de parenté, le cas échéant. Les aperçus d’écoute convertissent les dix portraits en PCM 16 bits avec un ajustement de niveau. Aucun enregistrement humain, catalogue personnel ou extrait de production antérieure n’est livré.

## Modèles et adaptations

Le studio utilise [Qwen3-TTS Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base), VoxCPM2, [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B) et [Wav2Vec2 pour le français](https://huggingface.co/jonatasgrosman/wav2vec2-large-xlsr-53-french). Les poids de base restent chez leurs éditeurs. Les révisions, les licences déclarées et les dépendances figurent dans l’[inventaire](.analyse/jeu-vocal/distribution_base/INVENTAIRE.md).

Le seul adaptateur vocal du kit est le point de contrôle de lecture française `voix-fr` à l’étape 72. Les [crédits de lecture](.analyse/jeu-vocal/entrainement/runs/voix-fr/CREDITS.md) détaillent la préparation de SIWIS et CML-TTS, diffusés sous CC BY 4.0. Le kit contient les matrices apprises sous CC BY 4.0. Aucun enregistrement de ces corpus n’y figure.

## Calage des répliques anglaises

Pour animer les bouches, le Studio consulte [CMUdict, le dictionnaire de prononciation de Carnegie Mellon University](https://github.com/cmusphinx/cmudict/tree/74790861f652b15e4ac49015a90074ad62a27690). Copyright (C) 1993-2015 Carnegie Mellon University. All rights reserved. Le fichier `cmudict.dict` et sa [licence](.analyse/jeu-vocal/calage_blender/cmudict/LICENSE) proviennent sans modification de la révision `74790861f652b15e4ac49015a90074ad62a27690`. Conserver la mention de droits, les deux conditions et la clause de non-garantie avec les sources. Pour les distributions binaires, reproduire ces mentions dans la documentation ou les documents fournis.

Le modèle facultatif [facebook/wav2vec2-base-960h](https://huggingface.co/facebook/wav2vec2-base-960h/tree/22aad52d435eb6dbaf354bdad9b0da84ce7d6156) sert à repérer la parole dans l’enregistrement anglais. La fiche du modèle à la révision `22aad52d435eb6dbaf354bdad9b0da84ce7d6156` déclare [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). Seules ses références et ses empreintes figurent au [catalogue](.analyse/jeu-vocal/distribution_base/modeles.json), sous `ctc_en`. Les poids sont téléchargés sur demande.

## Rythme et prosodie

- Les [crédits d’écoute](.analyse/jeu-vocal/ecoute_active/kit/NOTICE.md) concernent les paramètres des suggestions de réaction sous CC BY-SA 4.0.
- Les [crédits du rythme](.analyse/jeu-vocal/timing/models/NOTICE.md) accompagnent les paramètres des délais conversationnels.
- Les [crédits de prosodie](.analyse/jeu-vocal/prosodie/NOTICE.md) distinguent les paramètres dérivés de SUMM-RE sous CC BY-SA 4.0, le profil d’accentuation et le [texte de licence des scripts concernés](.analyse/jeu-vocal/prosodie/LICENSE). Cette copie rassemble uniquement les modules d’inférence et les profils utilisés. Les jeux d’apprentissage et de validation cités dans la notice complète restent exclus.

Ces mentions de licence et d’attribution concernent les fichiers indiqués. Elles ne couvrent pas automatiquement les autres composants du studio. La mention des fournisseurs ne constitue aucune approbation de cette production.

## Jeu dirigé de la deuxième édition

Le fichier `.analyse/jeu-vocal/atelier2/expression/nuances.npz` contient des directions internes calculées localement avec [Qwen VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3). Les contrastes associent les mêmes textes français, les mêmes portraits de fiction et des intentions différentes. Ils s’appliquent temporairement pendant la synthèse avec Qwen Base. Les poids complets de ces deux modèles restent chez leur éditeur. Les scripts de recherche et les enregistrements des expériences sont exclus.

Les réglages de rythme, d’appui et de perception ont été établis sur des voix de fiction. L’archive contient aussi des exemples français de ces trois personnages au format MP3. L’intention indiquée correspond à la demande adressée au synthétiseur. Elle ne constitue pas une annotation par des comédiens. Le suivi des mots et la cadence agissent sur la génération sans fusionner de nouveaux paramètres avec les fichiers de Qwen Base.

Les quinze très courts WAV de `expressions_courtes` sont des gestes sans paroles isolés dans les synthèses Qwen des trois voix de fiction de ce studio. Le gain et le placement se règlent au montage. Ils sont vérifiés par leur propre manifeste. Aucun extrait d’un WAV importé dans l’éditeur ne fait partie de cette banque.

## Préécoute française

Les [origines et crédits de Pocket TTS](.analyse/jeu-vocal/atelier2/esquisse/ORIGINES.md) détaillent les cinq profils, les enregistrements à leur origine et les logiciels. Le complément français et ses paquets privés se préparent séparément. Le moteur de préécoute utilise les profils précalculés du modèle sans clonage.

## Analyses facultatives

Les deux graphes ONNX et la contre-lecture Whisper se préparent séparément du ZIP. Le [guide d’installation des contrôles](.analyse/jeu-vocal/atelier2/outils_ecoute/GUIDE.md) précise les sources et les empreintes de CED-Tiny, WeSpeaker, Whisper Base multilingue converti par Systran et CTranslate2. Les modèles de vérification ne sont pas inclus dans cette archive. La [notice CED-Tiny](.analyse/jeu-vocal/atelier2/indices/modele/NOTICE.md) et la [licence Apache 2.0](.analyse/jeu-vocal/atelier2/indices/modele/Apache-2.0.txt) concernent le détecteur d’événements.

Le second contrôle du timbre peut utiliser [WeSpeaker ResNet34 VoxCeleb](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34/tree/ff1ac5bca8ef11e90662b879aa923979e0bd277b). La fiche de dépôt indique Apache 2.0. La [documentation des poids WeSpeaker](https://wenet-e2e.github.io/wespeaker/pretrained.html) indique [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) pour les modèles entraînés sur VoxCeleb. Vérifier ces conditions avant de redistribuer le graphe. Crédits pour le modèle à l’équipe [WeSpeaker](https://arxiv.org/abs/2210.17016) et pour [VoxCeleb](https://www.robots.ox.ac.uk/~vgg/data/voxceleb/) à Arsha Nagrani, Joon Son Chung, Weidi Xie et Andrew Zisserman. Le module reprend les paramètres de l’[exemple ONNX](https://github.com/wenet-e2e/wespeaker/blob/master/wespeaker/bin/infer_onnx.py) avec des caractéristiques log-mel calculées localement. Aucun extrait VoxCeleb n’est inclus.

## Crédit des exemples

Pour les deux textes d’exemple, les fichiers sonores, les gestes, les données d’écoute et les descriptions fictives associées, utiliser « Cuenima contributors — Cuenima Studio voice examples », le [lien CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) et une description des retouches. Les 15 prises de départ sont des créations de synthèse. Les 42 guides s’appuient sur ces portraits. Les extraits d’écoute et les gestes ont été isolés ou ajustés en niveau. Aucun droit sur une voix humaine ou sur la marque n’est accordé. L’utilisateur doit disposer des droits pour ses propres apports.

Les licences de l’importeur, des scripts qui l’accompagnent et de leur guide figurent dans [la notice des exports](.analyse/jeu-vocal/calage_blender/LICENCES-CUENIMA.txt). Le texte d’Apache 2.0 accompagne aussi [les scripts de prosodie](.analyse/jeu-vocal/prosodie/LICENSE).

## Portraits anglais de Core 0.2

**Cuenima contributors — Cuenima Core listening demo** · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Origines et réglages](https://github.com/amalabaev/cuenima-core/blob/4effb70b05838da51c80f4f5a1585fc27f6e679c/demo/README.md)

Les fichiers `interface/audio/en-*.wav` reprennent cinq prises anglaises synthétiques publiées dans Core, sans modifier leurs échantillons. Ben, June, Leo, Ada et Maya correspondent respectivement à `haircut-a`, `parking-a`, `ringtone-a`, `plan-a` et `wifi-a`. Voix fictives conçues avec Qwen3-TTS VoiceDesign et synthétisées avec Qwen3-TTS 12Hz 1.7B Base. Ces extraits servent à la fois d’aperçus et de références de voix. Les portraits de travail d’origine ne sont pas fournis. Les deux scènes d’exemple adaptent la réplique de Ben avec une réponse originale. Créditer le projet, conserver les liens et signaler toute modification.
