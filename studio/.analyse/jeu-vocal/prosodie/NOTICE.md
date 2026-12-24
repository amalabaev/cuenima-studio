# Crédits et licences de la prosodie française

Le dossier sépare le code d’analyse et les données d’apprentissage. Les crédits ci-dessous suivent leurs fichiers en cas de copie. Aucun enregistrement de référence, timbre de locuteur, modèle de voix ou texte de réunion n’est inclus dans le kit.

## Code

Les scripts indépendants du kit portent la mention Apache-2.0 et s’accompagnent du [texte de licence](LICENSE). Les paquets externes Python, NumPy, SciPy, SoundFile et libsndfile conservent leurs conditions respectives. Le kit ne contient ni leurs fichiers binaires, ni un moteur de synthèse.

## Conversations françaises de SUMM-RE

Les fichiers `poids_debit.json`, `poids_rythme.json`, `profil_appuis.json`, `rejeu/parametres.json` et `rejeu/paires.npz` ont été adaptés à partir de [SUMM-RE, version publiée par LINAGORA](https://huggingface.co/datasets/linagora/SUMM-RE/tree/47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0). Les données d’origine et les fichiers adaptés sont sous [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.fr). Conserver les crédits, la mention de licence et l’indication des changements. Les adaptations redistribuées de ces fichiers relèvent du partage dans les mêmes conditions.

Le Laboratoire Parole et Langage de l’Université d’Aix-Marseille et LINAGORA ont conçu ce corpus dans le cadre du projet ANR-20-CE23-0017. La [fiche du corpus](https://huggingface.co/datasets/linagora/SUMM-RE/blob/47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0/README.md) décrit les contributions et les limites. Les participants ont pris part à des conversations simulant des réunions. La fiche crédite aussi Guokan Shang, Brigitte Bigi et Stéphane Rauzy et attribue les annotations manuelles à Océane Granier pour le lot de développement, à Eliane Bailly, Manon Méaume, Lyne Rahabi et Lucille Rico pour le test.

- Julie Hunter, Hiroyoshi Yamasaki, Océane Granier, Jérôme Louradour, Roxane Bertrand, Kate Thompson et Laurent Prévot (2024). [SUMM-RE: A corpus of French meeting-style conversations](https://aclanthology.org/2024.jeptalnrecital-taln.35/), TALN 2024, p. 508–529.
- Hiroyoshi Yamasaki, Jérôme Louradour, Julie Hunter et Laurent Prévot (2023). [Transcribing and aligning conversational speech: A hybrid pipeline applied to French conversations](https://hal.science/hal-04404777/document), ASRU 2023.

Les transformations comprennent la sélection de pistes et de segments, la réduction de fréquence d’échantillonnage, l’analyse temporelle et mélodique, le calcul de percentiles d’énergie et la régression de durées sur les annotations. Le classement exploite également des écarts de descripteurs observés sur des prises synthétiques du projet, générées localement par VoxCPM2. Des variantes artificiellement perturbées servent de comparaisons. Les jeux de contrôle incluent aussi des prises synthétiques Qwen3-TTS. Les matrices de rejeu mélangent l’ordre des observations et ne contiennent ni signal audio, ni nom de fichier de prise, ni identifiant de personne, ni transcription. Aucun entraînement sur l’identité des participants n’a eu lieu.

## Accentuation en français dans SIWIS

`profil_focus.json` provient de [The SIWIS French Speech Synthesis Database](https://doi.org/10.7488/ds/1705). Junichi Yamagishi, Pierre-Edouard Honnet, Philip Garner et Alexandros Lazaridis (2017), University of Edinburgh, School of Informatics, Centre for Speech Technology Research. La [notice du dépôt](https://datashare.ed.ac.uk/handle/10283/2353) et le [texte de sa licence](https://datashare.ed.ac.uk/server/api/core/bitstreams/d7204860-2dc9-48e6-bb9a-604a3a49d9ce/content) identifient la licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). Le profil adapté est fourni sous cette même licence.

Les extraits ont été obtenus via la [copie à 24 kHz de Rcarvalo](https://huggingface.co/datasets/Rcarvalo/siwis-fr-24k/tree/c77b462ea80fc874bec2dcde330036f28357683a). Après alignement temporel des mots, 36 couples de phrases à lecture neutre et appuyée ont servi à estimer les écarts de niveau et de durée. Le profil retient une variation médiane, une pente de régression et une courbe lissée. Une seule lectrice a fourni ces paires. Un appui de personnage, notamment chuchoté, peut différer.

## Contrôle hors corpus

Les chiffres de contrôle sur lecture française utilisent 24 extraits de [CML-TTS, OpenSLR 146](https://www.openslr.org/146/), préparés par le Center of Excellence in Artificial Intelligence de l’Universidade Federal de Goiás à partir de lectures LibriVox. La [copie de travail à 24 kHz](https://huggingface.co/datasets/ylacombe/cml-tts/tree/48aedd7a8ea08efc75cae3e81fbefa9720df0812) et la source indiquent [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr). Ces extraits ont uniquement servi à des mesures de contrôle. Aucun coefficient du kit n’est ajusté sur CML-TTS.

## Portée

Les mentions de source ne constituent aucune approbation de ce projet par les équipes citées. Les licences des fichiers du kit ne confèrent aucun droit sur les voix, textes ou modèles tiers que l’utilisateur choisit d’employer. Les droits éventuels des personnes et les conditions des moteurs de synthèse restent à examiner séparément avant une publication.

Référence de la conversion SIWIS · P.-E. Honnet, A. Lazaridis, P. N. Garner et J. Yamagishi (2017), *The SIWIS French Speech Synthesis Database — Design and recording of a high quality French database for speech synthesis*, Idiap-RR-02-2017.
