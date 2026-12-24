# Provenance et crédits

## Modèle de départ

L’adaptateur `voix-fr` utilise [VoxCPM2, OpenBMB](https://huggingface.co/openbmb/VoxCPM2), [révision 7936080b](https://huggingface.co/openbmb/VoxCPM2/tree/7936080b41163874f38610f46f438e2c0757f9fd). OpenBMB indique la licence Apache 2.0 pour le modèle d’origine. Le moteur utilisé est [voxcpm 2.0.3](https://pypi.org/project/voxcpm/2.0.3/), issu du [projet VoxCPM](https://github.com/OpenBMB/VoxCPM). L’archive livrée contient uniquement les deux matrices apprises par projection sélectionnée. Le modèle source et les bibliothèques restent séparés.

## Lecture française • Poids inclus

### SIWIS

Junichi Yamagishi, Pierre-Edouard Honnet, Philip Garner et Alexandros Lazaridis, 2017. [The SIWIS French Speech Synthesis Database, 2016](https://doi.org/10.7488/ds/1705). University of Edinburgh, School of Informatics, Centre for Speech Technology Research. Le [fichier d’attribution du dépositaire](https://datashare.ed.ac.uk/server/api/core/bitstreams/d7204860-2dc9-48e6-bb9a-604a3a49d9ce/content) indique [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

La sélection comprend 126 prises du lot d’apprentissage, issues de la [conversion à 24 kHz par Rcarvalo](https://huggingface.co/datasets/Rcarvalo/siwis-fr-24k/tree/c77b462ea80fc874bec2dcde330036f28357683a). Cette conversion fournit des pistes mono à partir des enregistrements à 44,1 kHz. Les 36 variantes d’emphase étudiées ailleurs dans le laboratoire sont exclues de cette LoRA.

### CML-TTS

Frederico S. Oliveira, Edresson Casanova, Arnaldo Cândido Júnior, Anderson S. Soares et Arlindo R. Galvão Filho, 2023. [CML-TTS, A Multilingual Dataset for Speech Synthesis in Low-Resource Languages](https://arxiv.org/abs/2306.10097). Center of Excellence in Artificial Intelligence, Universidade Federal de Goiás. La [fiche OpenSLR 146](https://www.openslr.org/146/) indique [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) et décrit la provenance des livres audio LibriVox et des textes du projet Gutenberg.

La [copie française de ylacombe](https://huggingface.co/datasets/ylacombe/cml-tts/tree/48aedd7a8ea08efc75cae3e81fbefa9720df0812) fournit 175 prises à 24 kHz, dont 126 pour apprendre, 24 pour choisir l’étape et 25 pour le test indépendant.

### Transformations

Le laboratoire a sélectionné des phrases courtes, ajusté les bords, filtré le grave, ajouté des fondus courts et, si nécessaire, des marges silencieuses. Les niveaux ont été harmonisés et les fichiers convertis en WAV PCM 16 bits mono. Les transcriptions ont reçu des ajustements typographiques. L’encodeur les a traitées avec les signaux convertis à 16 kHz. Les 301 entrées, leurs origines et les découpes sont consignées dans le manifeste de travail, exclu de cette archive.

## Réutilisation des matrices

**Cuenima contributors — voix-fr, étape 72** · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Cette autorisation concerne les droits des contributeurs sur les 72 matrices de rang 8 conservées dans `step-00072/lora_weights.safetensors`. Conserver les crédits ci-dessus, les liens vers les sources et la licence, puis indiquer les modifications apportées. Le code d’exécution relève d’Apache 2.0. La licence des matrices ne constitue pas le consentement des interprètes à une imitation ni une recommandation du projet.

Le modèle a appris à lire en français à partir de cinq locuteurs. Deux autres locuteurs ont servi à la sélection de l’étape et quatre aux tests. Les trois ensembles sont disjoints par identifiant de locuteur. Il s’agit d’un réglage général de lecture. Aucun WAV du corpus, modèle de base ou enregistrement de référence humain n’accompagne les matrices.

Référence SIWIS demandée par la conversion à 24 kHz · P.-E. Honnet, A. Lazaridis, P. N. Garner et J. Yamagishi (2017), *The SIWIS French Speech Synthesis Database — Design and recording of a high quality French database for speech synthesis*, Idiap-RR-02-2017.
