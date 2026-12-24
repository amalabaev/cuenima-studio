# Crédits du modèle de rythme en français

Le fichier `rythme-fr.json` contient des paramètres numériques, une liste de catégories linguistiques et des bornes de mesure. Il n’inclut ni son, ni clé de voix, ni transcriptions de réunions.

## Source

Les paramètres ont été ajustés à partir des annotations de [SUMM-RE, version diffusée par LINAGORA](https://huggingface.co/datasets/linagora/SUMM-RE/tree/47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0). Le corpus a été conçu par le Laboratoire Parole et Langage (LPL, Aix-Marseille) et LINAGORA pour le projet ANR-20-CE23-0017. L’équipe du LPL a réalisé les enregistrements et la révision manuelle. La [fiche des données](https://huggingface.co/datasets/linagora/SUMM-RE/blob/47cb4ec3437ef5497b6092b8c6d1e0b5b1d86dc0/README.md) précise les contributions individuelles et les conventions.

Julie Hunter, Hiroyoshi Yamasaki, Océane Granier, Jérôme Louradour, Roxane Bertrand, Kate Thompson et Laurent Prévot (2024). [SUMM-RE: A corpus of French meeting-style conversations](https://aclanthology.org/2024.jeptalnrecital-taln.35/), TALN 2024, p. 508–529.

La fiche crédite également Guokan Shang pour la conception du corpus et Brigitte Bigi et Stéphane Rauzy pour leurs contributions. Océane Granier a assuré l’annotation principale du lot `dev`. Eliane Bailly, Manon Méaume, Lyne Rahabi et Lucille Rico ont assuré celle du lot `test`. Les annotations automatiques de `train` sont décrites par [Yamasaki et al. (2023)](https://hal.science/hal-04404777/document).

## Conditions et adaptations

Le corpus source est diffusé sous [Creative Commons Attribution – Partage dans les mêmes conditions 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/deed.fr) (CC BY-SA 4.0). Le [texte juridique](https://creativecommons.org/licenses/by-sa/4.0/legalcode) précise les conditions. Les poids adaptés sont fournis sous cette même licence. Conserver cette attribution, la mention de licence et l’indication des changements en cas de rediffusion. Les crédits n’impliquent aucune approbation du logiciel ou de ses usages par les auteurs.

Les transformations sont la sélection d’un sous-ensemble de conversations, la normalisation des mots, l’extraction d’écarts temporels, la construction d’indicateurs et l’ajustement de régressions estimant des distributions de délais. Le modèle de rythme est un composant distinct du moteur de synthèse vocale. Ces crédits ne couvrent ni les modèles de voix tiers, ni le code indépendant, ni les œuvres sonores apportées par l’utilisateur.

Les participants n’ont pas servi de modèles de voix. Le résultat décrit des tendances de conversation, avec une incertitude importante pour une phrase donnée.
