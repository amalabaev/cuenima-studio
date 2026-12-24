# Inventaire du studio vocal

Relevé initial du 21 décembre 2026 pour une édition Windows 11 x64 du studio, complété par le modèle facultatif de calage anglais. Les [instructions de contrôle](LIRE-MOI.md) expliquent les profils disponibles. Les trois catalogues JSON contiennent les identifiants et empreintes complets. Les volumes ci-dessous sont en octets décimaux.

## Modèles et calage

Les six fiches de modèles aux révisions indiquées déclarent [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0). Les liens pointent sur les arbres des révisions concernées. Les fichiers nécessaires au studio ne représentent pas systématiquement l’intégralité des dépôts.

| Choix | Dépôt Hugging Face et révision | Fichiers | Octets |
| --- | --- | ---: | ---: |
| `qwen` | [Qwen/Qwen3-TTS-12Hz-1.7B-Base](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base/tree/fd4b254389122332181a7c3db7f27e918eec64e3)<br>`fd4b254389122332181a7c3db7f27e918eec64e3` | 12 | 4 544 228 181 |
| `vox` | [openbmb/VoxCPM2](https://huggingface.co/openbmb/VoxCPM2/tree/7936080b41163874f38610f46f438e2c0757f9fd)<br>`7936080b41163874f38610f46f438e2c0757f9fd` | 8 | 4 960 730 311 |
| `ctc` | [jonatasgrosman/wav2vec2-large-xlsr-53-french](https://huggingface.co/jonatasgrosman/wav2vec2-large-xlsr-53-french/tree/7c79e105a6525d38e1e69f640b974b4a679723cc)<br>`7c79e105a6525d38e1e69f640b974b4a679723cc` | 5 | 1 262 183 599 |
| `ctc_en` | [facebook/wav2vec2-base-960h](https://huggingface.co/facebook/wav2vec2-base-960h/tree/22aad52d435eb6dbaf354bdad9b0da84ce7d6156)<br>`22aad52d435eb6dbaf354bdad9b0da84ce7d6156` | 5 | 377 614 378 |
| `regie` | [Qwen/Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B/tree/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e)<br>`70d244cc86ccca08cf5af4e1e306ecf908b1ad5e` | 11 | 4 079 448 540 |
| `design` | [Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3)<br>`5ecdb67327fd37bb2e042aab12ff7391903235d3` | 8 | 3 837 866 575 |

| Choix | Rôle | Sous-dossier à la racine |
| --- | --- | --- |
| `qwen` | Synthèse vocale de référence et contrôle du timbre | `.analyse/qwen-tts/modele` |
| `vox` | Synthèse vocale VoxCPM2 | `.analyse/voix-locales/model` |
| `ctc` | Alignement phonétique du français | `.analyse/film70/calage` |
| `ctc_en` | Alignement facultatif de l’anglais sur processeur | `.analyse/calage-en` |
| `regie` | Consignes de jeu par modèle de langue | `.analyse/jeu-vocal/recherche/regie-qwen3-17` |
| `design` | Création de nouveaux timbres avec le codec du modèle de référence | `.analyse/jeu-vocal/recherche/design-qwen3-17` |

Le [catalogue des modèles](modeles.json) recense chaque nom de fichier, sa taille, son identifiant Git et son SHA-256. L’inventaire a été établi en recoupant les fichiers locaux avec les métadonnées des révisions HF. Pour les fichiers LFS, la taille et le SHA-256 ont été comparés aux valeurs publiées. Pour les autres fichiers, la comparaison a porté sur la taille et l’identifiant de l’objet Git, puis le SHA-256 local a été conservé pour le contrôle. Les 44 fichiers du relevé initial représentent 18 684 457 206 octets. Avec les cinq fichiers facultatifs de `ctc_en`, le catalogue recense 49 fichiers, soit 19 062 071 584 octets. Les deux relevés `source.json` recréés pour `vox` et `ctc` sont comptés séparément.

VoxCPM2 comprend notamment `audiovae.pth` et du code Python de tokenisation. Le calage français utilise `pytorch_model.bin`. Le calage anglais utilise `model.safetensors`, obtenu sur demande auprès de l’éditeur. Les poids des modèles restent hors de la distribution. Avant d’exécuter ces moteurs, vérifier l’intégrité des fichiers et la confiance accordée à leurs éditeurs. Le contrôleur lit les fichiers sous forme d’octets et n’exécute ni le code des dépôts ni la désérialisation des poids.

Le dictionnaire de prononciation [CMUdict](https://github.com/cmusphinx/cmudict/tree/74790861f652b15e4ac49015a90074ad62a27690) et sa [licence d’origine](../calage_blender/cmudict/LICENSE) sont fournis localement dans `calage_blender/cmudict/`. Ces deux fichiers sont comptés à part des téléchargements de modèles. Les [crédits du Studio](../../../CREDITS.md) en précisent la provenance.

## Périmètre Python

Le poste de référence utilise [CPython 3.11.3](https://www.python.org/downloads/release/python-3113/) en 64 bits AMD64 sur Windows 11, build 26300. La valeur `10.0.26300` dans le relevé Python décrit la version du noyau. Le script d’installation cible CPython 3.11 x64 sur Windows. Utiliser une édition 3.11 maintenue compatible avec les mêmes archives quand elle est disponible. Les contrôles affichent la version de référence et acceptent d’autres correctifs 3.11. L’interpréteur et sa [licence PSF](https://docs.python.org/3.11/license.html) sont à obtenir séparément.

- Les 51 bibliothèques communes résident dans `.analyse/voix-locales/env/Lib/site-packages`. Les 8 compléments Qwen résident dans `.analyse/qwen-tts/lib`. Les scripts du studio ajoutent ce dernier répertoire à leur chemin d’import.
- La reconstruction suit l’installation minimale observée, sans installation automatique des dépendances transitives. Les 59 versions servent au chemin d’exécution du projet. Les fonctions additionnelles des bibliothèques d’origine, notamment leurs interfaces de démonstration, peuvent demander d’autres modules.
- Le [catalogue des paquets](paquets.json) contient les entrées `requires` retenues pour cet interpréteur et ce système avec les options par défaut. Les dépendances signalées dans `not_installed` sont listées ci-dessous. Leur absence peut provoquer des alertes de `pip check`. Un contrôle depuis le seul environnement virtuel ignore aussi les modules installés dans le dossier Qwen.
- Les pilotes, Blender, les outils externes et les paquets utilisés uniquement pour la collecte des données, l’entraînement ou les autres étapes du projet ne sont pas inclus.

| Déclaration du paquet | Dépendances absentes des deux chemins |
| --- | --- |
| `accelerate` | `psutil` |
| `humanfriendly` | `pyreadline3` |
| `qwen-tts` | `gradio` |
| `voxcpm` | `torchcodec`, `gradio<7,>=6`, `inflect`, `addict`, `wetext`, `modelscope>=1.22.0`, `datasets<4,>=3`, `simplejson`, `sortedcontainers`, `matplotlib`, `funasr`, `spaces`, `argbind` |

## Composition des bibliothèques

Le relevé de chaque paquet donne sa version, sa licence principale et le volume contrôlé de ses fichiers installés. Les liens mènent à la version sur PyPI ou à l’index officiel [PyTorch CUDA 12.8](https://pytorch.org/get-started/previous-versions/). Les noms et SHA-256 des archives Windows ou universelles sont détaillés dans `paquets.json` et dans les fichiers `requirements-*.txt`.

### Bibliothèques communes

| Paquet | Version | Licence principale | Octets contrôlés |
| --- | --- | --- | ---: |
| [annotated-types](https://pypi.org/project/annotated-types/0.8.0/) | `0.8.0` | MIT | 19 583 |
| [audioread](https://pypi.org/project/audioread/3.1.0/) | `3.1.0` | MIT | 48 150 |
| [certifi](https://pypi.org/project/certifi/2026.11.20/) | `2026.11.20` | MPL-2.0 | 227 844 |
| [cffi](https://pypi.org/project/cffi/2.1.1/) | `2.1.1` | MIT-0 | 559 660 |
| [charset-normalizer](https://pypi.org/project/charset-normalizer/3.5.3/) | `3.5.3` | MIT | 523 838 |
| [cloudpickle](https://pypi.org/project/cloudpickle/3.1.3/) | `3.1.3` | BSD-3-Clause | 60 011 |
| [colorama](https://pypi.org/project/colorama/0.4.6/) | `0.4.6` | BSD-3-Clause | 57 543 |
| [decorator](https://pypi.org/project/decorator/5.3.2/) | `5.3.2` | BSD-2-Clause | 25 554 |
| [einops](https://pypi.org/project/einops/0.8.2/) | `0.8.2` | MIT | 215 213 |
| [filelock](https://pypi.org/project/filelock/4.6.2/) | `4.6.2` | MIT | 639 293 |
| [fsspec](https://pypi.org/project/fsspec/2026.9.0/) | `2026.9.0` | BSD-3-Clause | 793 243 |
| [huggingface-hub](https://pypi.org/project/huggingface-hub/0.36.2/) | `0.36.2` | Apache-2.0 | 2 212 054 |
| [idna](https://pypi.org/project/idna/3.22/) | `3.22` | BSD-3-Clause | 336 191 |
| [jinja2](https://pypi.org/project/jinja2/3.1.6/) | `3.1.6` | BSD-3-Clause | 490 066 |
| [joblib](https://pypi.org/project/joblib/1.6.0/) | `1.6.0` | BSD-3-Clause | 899 691 |
| [lazy-loader](https://pypi.org/project/lazy-loader/0.6/) | `0.6` | BSD-3-Clause | 13 162 |
| [librosa](https://pypi.org/project/librosa/0.11.0/) | `0.11.0` | ISC | 987 130 |
| [llvmlite](https://pypi.org/project/llvmlite/0.50.0/) | `0.50.0` | BSD-2-Clause | 121 504 376 |
| [markupsafe](https://pypi.org/project/markupsafe/3.0.4/) | `3.0.4` | BSD-3-Clause | 30 323 |
| [mpmath](https://pypi.org/project/mpmath/1.3.0/) | `1.3.0` | BSD-3-Clause | 1 932 254 |
| [msgpack](https://pypi.org/project/msgpack/1.2.4/) | `1.2.4` | Apache-2.0 | 175 161 |
| [narwhals](https://pypi.org/project/narwhals/2.31.0/) | `2.31.0` | MIT | 2 116 267 |
| [networkx](https://pypi.org/project/networkx/3.6.1/) | `3.6.1` | BSD-3-Clause | 6 969 744 |
| [numba](https://pypi.org/project/numba/0.68.1/) | `0.68.1` | BSD-2-Clause | 12 149 224 |
| [numpy](https://pypi.org/project/numpy/1.26.4/) | `1.26.4` | BSD-3-Clause | 58 063 126 |
| [packaging](https://pypi.org/project/packaging/26.4/) | `26.4` | Apache-2.0 OR BSD-2-Clause | 515 991 |
| [platformdirs](https://pypi.org/project/platformdirs/4.16.0/) | `4.16.0` | MIT | 183 131 |
| [pooch](https://pypi.org/project/pooch/1.9.0/) | `1.9.0` | BSD-3-Clause | 302 473 |
| [pycparser](https://pypi.org/project/pycparser/3.12/) | `3.12` | BSD-3-Clause | 249 723 |
| [pydantic](https://pypi.org/project/pydantic/2.14.4/) | `2.14.4` | MIT | 1 836 273 |
| [pydantic-core](https://pypi.org/project/pydantic-core/2.50.5/) | `2.50.5` | MIT | 6 008 821 |
| [pyyaml](https://pypi.org/project/pyyaml/6.0.5/) | `6.0.5` | MIT | 483 989 |
| [regex](https://pypi.org/project/regex/2026.12.10/) | `2026.12.10` | Apache-2.0 AND CNRI-Python | 1 175 094 |
| [requests](https://pypi.org/project/requests/2.34.2/) | `2.34.2` | Apache-2.0 | 217 284 |
| [safetensors](https://pypi.org/project/safetensors/0.8.0/) | `0.8.0` | Apache-2.0 | 793 703 |
| [scikit-learn](https://pypi.org/project/scikit-learn/1.9.1/) | `1.9.1` | BSD-3-Clause | 27 082 219 |
| [scipy](https://pypi.org/project/scipy/1.16.3/) | `1.16.3` | BSD-3-Clause | 115 476 348 |
| [sentencepiece](https://pypi.org/project/sentencepiece/0.2.3/) | `0.2.3` | Apache-2.0 | 3 615 264 |
| [soundfile](https://pypi.org/project/soundfile/0.14.0/) | `0.14.0` | BSD-3-Clause | 2 466 882 |
| [soxr](https://pypi.org/project/soxr/1.2.0/) | `1.2.0` | LGPL-2.1-or-later | 1 014 619 |
| [sympy](https://pypi.org/project/sympy/1.14.0/) | `1.14.0` | BSD-3-Clause | 26 613 200 |
| [threadpoolctl](https://pypi.org/project/threadpoolctl/3.8.0/) | `3.8.0` | BSD-3-Clause | 82 267 |
| [tokenizers](https://pypi.org/project/tokenizers/0.22.2/) | `0.22.2` | Apache-2.0 | 7 641 215 |
| [torch](https://download.pytorch.org/whl/cu128/torch/) | `2.7.1+cu128` | BSD-3-Clause | 5 782 575 516 |
| [torchaudio](https://download.pytorch.org/whl/cu128/torchaudio/) | `2.7.1+cu128` | BSD-2-Clause | 22 658 206 |
| [tqdm](https://pypi.org/project/tqdm/4.70.2/) | `4.70.2` | MPL-2.0 AND MIT | 171 432 |
| [transformers](https://pypi.org/project/transformers/4.57.3/) | `4.57.3` | Apache-2.0 | 52 124 031 |
| [typing-extensions](https://pypi.org/project/typing-extensions/4.16.0/) | `4.16.0` | PSF-2.0 | 165 012 |
| [typing-inspection](https://pypi.org/project/typing-inspection/0.4.5/) | `0.4.5` | MIT | 50 751 |
| [urllib3](https://pypi.org/project/urllib3/2.8.1/) | `2.8.1` | MIT | 444 505 |
| [voxcpm](https://pypi.org/project/voxcpm/2.0.3/) | `2.0.3` | Apache-2.0 | 267 184 |

### Compléments Qwen

| Paquet | Version | Licence principale | Octets contrôlés |
| --- | --- | --- | ---: |
| [accelerate](https://pypi.org/project/accelerate/1.12.0/) | `1.12.0` | Apache-2.0 | 1 450 686 |
| [coloredlogs](https://pypi.org/project/coloredlogs/15.0.1/) | `15.0.1` | MIT | 136 268 |
| [flatbuffers](https://pypi.org/project/flatbuffers/26.12.11/) | `26.12.11` | Apache-2.0 | 86 235 |
| [humanfriendly](https://pypi.org/project/humanfriendly/10.1/) | `10.1` | MIT | 286 697 |
| [onnxruntime](https://pypi.org/project/onnxruntime/1.23.2/) | `1.23.2` | MIT | 39 096 263 |
| [protobuf](https://pypi.org/project/protobuf/7.37.1/) | `7.37.1` | BSD-3-Clause | 1 742 751 |
| [qwen-tts](https://pypi.org/project/qwen-tts/0.1.1/) | `0.1.1` | Apache-2.0 | 389 092 |
| [sox](https://pypi.org/project/sox/1.5.0/) | `1.5.0` | BSD-3-Clause | 174 505 |

## Outils de construction

L’environnement de production possède `pip 22.3.1` et `setuptools 65.5.0`. Ils apparaissent dans `paquets.json` avec `bootstrap: true` et sont exclus du décompte et du contrôle des 59 bibliothèques. Pour créer un environnement neuf, le lot [outils.json](outils.json) propose les trois versions ci-dessous. Leurs empreintes ont été relevées dans les métadonnées publiques de PyPI. Ces versions ont été installées et utilisées dans une copie isolée du studio. L’environnement de production est resté intact.

| Paquet | Version | Licence principale | Octets de l’archive |
| --- | --- | --- | ---: |
| [pip](https://pypi.org/project/pip/26.3.1/) | `26.3.1` | MIT | 1 951 159 |
| [setuptools](https://pypi.org/project/setuptools/84.2.1/) | `84.2.1` | MIT | 876 263 |
| [wheel](https://pypi.org/project/wheel/0.48.0/) | `0.48.0` | MIT | 33 320 |

Le groupe [construction](requirements-construction.txt) inclut également `packaging`, compté une seule fois dans les 59 bibliothèques. Les fichiers [moteur](requirements-moteur.txt) et [Qwen](requirements-qwen.txt) complètent les archives précompilées. Le [quatrième groupe](requirements-sox.txt) construit le module Python `sox` depuis ses sources. Au total, les URL correspondent à 3 437 044 753 octets d’archives. Les empreintes des archives viennent des index officiels. Les empreintes des fichiers installés viennent de la machine de référence. Les deux contrôles portent sur des objets différents.

## Méthode et limites du contrôle

Le contrôle complet des paquets couvre 21 749 fichiers totalisant 6 308 626 331 octets. Pour chaque distribution, il trie les chemins relatifs de `RECORD` après exclusion des lanceurs, des caches Python, des fichiers externes au répertoire et des métadonnées de gestion. Il ajoute au SHA-256 global de la distribution, fichier par fichier, le chemin en UTF-8, un octet nul, la taille en chiffres décimaux, un autre octet nul, le SHA-256 hexadécimal du fichier et un saut de ligne LF. Le fichier `METADATA` des archives précompilées est vérifié à part. Pour le module `sox` construit sur place, l’empreinte se limite aux sept modules Python présents dans `sox/*.py`.

Le contrôleur ne recherche pas les modules supplémentaires étrangers à l’inventaire. Il ne vérifie ni la signature de CPython, ni le chemin externe de son installation, ni les paquets d’amorçage, ni l’état des pilotes. Le script contient les SHA-256 de ses trois catalogues après normalisation des fins de ligne CRLF en LF. Il vérifie également que les quatre listes d’installation sont exactement celles que produisent les catalogues de paquets et d’outils. Toute mise à jour volontaire des versions nécessite une nouvelle revue des sources et des empreintes.

## Diffusion du projet

Cet inventaire permet de distribuer le code du projet avec des références de versions et de laisser chaque utilisateur récupérer les composants depuis leurs éditeurs. Les licences indiquées identifient le composant principal de chaque paquet. Les bibliothèques embarquées peuvent ajouter des obligations, y compris dans les archives Windows de traitement du signal et les bibliothèques CUDA de PyTorch. Les pilotes et logiciels NVIDIA ont leurs [propres conditions](https://docs.nvidia.com/cuda/eula/index.html). La pile complète d’exécution de ce poste ne peut donc pas être présentée comme intégralement libre.

Pour une redistribution de composants tiers, examiner chaque fichier LICENSE, NOTICE et avis d’attribution applicable, avec les éventuelles obligations de mise à disposition du code source. Les droits sur les voix de référence, les corpus, les adaptations, le code du studio et les rendus sont à documenter séparément.
