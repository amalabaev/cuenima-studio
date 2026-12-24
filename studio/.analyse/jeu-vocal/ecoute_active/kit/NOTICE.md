# Crédits et conditions

## Données et paramètres de rythme

Les fichiers `poids.json`, `frequence.json` et `decision.json` proviennent de l’étude des annotations de [SUMM-RE, publié par LINAGORA](https://huggingface.co/datasets/linagora/SUMM-RE/tree/47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0), révision `47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0`. Le Laboratoire Parole et Langage de l’Université d’Aix-Marseille et LINAGORA ont conçu le corpus avec le soutien du projet ANR-20-CE23-0017. Le laboratoire a réalisé les enregistrements et la correction manuelle.

Julie Hunter, Hiroyoshi Yamasaki, Océane Granier, Jérôme Louradour, Roxane Bertrand, Kate Thompson et Laurent Prévot (2024). [SUMM-RE: A corpus of French meeting-style conversations](https://aclanthology.org/2024.jeptalnrecital-taln.35/), TALN, p. 508–529.

La [fiche du corpus](https://huggingface.co/datasets/linagora/SUMM-RE/blob/47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0/README.md) crédite également Guokan Shang, Brigitte Bigi et Stéphane Rauzy. Océane Granier est la principale annotatrice du lot de développement. Eliane Bailly, Manon Méaume, Lyne Rahabi et Lucille Rico sont les principales annotatrices du lot de test.

Le corpus source et les paramètres adaptés sont sous [Creative Commons Attribution – Partage dans les mêmes conditions 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/deed.fr). En cas de partage, conserver la référence des auteurs, la licence CC BY-SA 4.0, le lien vers la source et l’indication des transformations. Les adaptations redistribuées des fichiers concernés relèvent du partage dans les mêmes conditions. Le [texte juridique](https://creativecommons.org/licenses/by-sa/4.0/legalcode) précise ces conditions.

Les adaptations comprennent le regroupement de mots en tours, le repérage de signaux courts, l’ajustement d’une densité d’instants et d’un modèle de fréquence, puis l’application d’un critère de validation. Le modèle de fréquence reste disponible pour reproduction. Le kit emploie le taux de référence constant. Le kit ne contient ni enregistrement, ni transcription de participant, ni modèle de son ou de visage. Les auteurs et établissements ne cautionnent aucun usage du logiciel par cette mention.

## Statut du code

Les scripts de ce dossier relèvent d’[Apache 2.0](../../prosodie/LICENSE). Les crédits et le partage dans les mêmes conditions s’appliquent aux paramètres adaptés de SUMM-RE.

La bibliothèque standard Python suffit au placement. NumPy et SoundFile sont optionnels pour le contrôle audio. L’étude complète utilise également SciPy. Aucun paquet tiers n’est redistribué dans ce dossier. Les droits et conditions des dialogues, enregistrements de synthèse et moteurs vocaux apportés au montage sont hors du périmètre de ces crédits.
