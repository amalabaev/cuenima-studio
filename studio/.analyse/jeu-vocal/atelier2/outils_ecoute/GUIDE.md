# Contrôles d’écoute du studio

Ces trois contrôles facultatifs fonctionnent sur le processeur. Les fichiers audio et les textes restent sur ce poste. La maquette Pocket seule ne télécharge aucun de ces modèles.

| Choix | À quoi sert le contrôle | Volume initial |
| --- | --- | ---: |
| `ced` | CED-Tiny recherche notamment les rires et les chuchotements. | 6,68 Mo |
| `wespeaker` | WeSpeaker compare le timbre d’une prise synthétique à celui des références du rôle. | 26,53 Mo |
| `whisper` | Whisper Base réécoute certains mots incertains des répliques Qwen, sans recevoir le texte attendu. | 171,46 Mo |

Un rire détecté peut sonner forcé. Une différence de timbre peut venir du jeu. Écoute les prises avant de choisir, en particulier les mots signalés et les changements d’émotion.

## Première utilisation

Ferme le studio et termine l’[installation des paquets du kit](../../../../README.md). Utilise le lanceur `py` avec CPython 3.11 x64 sous Windows pour lancer le préparateur. Celui-ci utilise le pip privé du studio pour Whisper. Dans PowerShell, à la racine du kit décompressé, examine le volume puis lance l’installation si tu souhaites les trois contrôles.

~~~powershell
$ecoute = '.analyse\jeu-vocal\atelier2\outils_ecoute\installer.py'
py -3.11 -IBS -X utf8 $ecoute --plan
py -3.11 -IBS -X utf8 $ecoute --installer
py -3.11 -IBS -X utf8 $ecoute --verifier
~~~

Pour les deux graphes seuls, utilise `--installer ced wespeaker`. Pour la seconde transcription seule, utilise `--installer whisper`. Le même choix est disponible après `--plan` ou `--verifier`. Sans argument, la commande fait un inventaire hors connexion. Seule l’option `--installer` autorise les téléchargements.

Au premier lancement, les trois contrôles demandent **204 671 090 octets** de fichiers, hors métadonnées de pip. Prévois 500 Mo libres pour les fichiers temporaires et environ 252 Mo installés. Le socle du studio fournit déjà ONNX Runtime CPU 1.23.2. Le programme contrôle ses dépendances dans le kit et n’installe aucun paquet dans Python système. Les trois contrôles utilisent les mêmes dossiers que les préparateurs individuels. Les fichiers déjà valides sont réutilisés.

Après une coupure, relance la même commande. Les transferts interrompus reprennent au début du fichier manquant. Si un fichier présent a une empreinte incorrecte, la commande s’arrête avant tout téléchargement. Préserve tes scènes et utilise une nouvelle copie du kit pour le diagnostic. Les liens et jonctions ne sont pas acceptés dans les chemins d’installation.

## Origines et contrôles

- [CED-Tiny de Xiaomi MiLM Plus](https://huggingface.co/mispeech/ced-tiny/tree/ace276d29dd0bb3f3517b0fa8cf300738c409019) est conservé sous `indices/modele/ced-tiny.onnx`. La [notice](../indices/modele/NOTICE.md) indique sa révision, son empreinte et la licence.
- [WeSpeaker ResNet34 VoxCeleb](https://huggingface.co/Wespeaker/wespeaker-voxceleb-resnet34/tree/ff1ac5bca8ef11e90662b879aa923979e0bd277b) est conservé sous `timbre_externe/modele/voxceleb_resnet34.onnx`. Le [préparateur WeSpeaker](../timbre_externe/ressources.py) donne l’empreinte. Consulte les [crédits du kit](../../../../CREDITS.md) avant toute redistribution.
- [Whisper Base multilingue converti par Systran](https://huggingface.co/Systran/faster-whisper-base/tree/ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66) occupe `contrelecture/modeles/base`. [CTranslate2 4.9.4](https://pypi.org/project/ctranslate2/4.9.4/) est installé dans `contrelecture/cible`. Sa roue Windows x64 pour CPython 3.11 compte 23 572 255 octets. Le [préparateur Whisper](../contrelecture/installer.py) fixe les empreintes des quatre fichiers, de la roue et du moteur extrait. Voir aussi la [contre-lecture](../contrelecture/README.md).

Le contrôle hors connexion compare les tailles et les empreintes SHA-256 des fichiers attendus, ainsi que les paquets directement nécessaires dans le studio. Il ne lance aucune inférence.
