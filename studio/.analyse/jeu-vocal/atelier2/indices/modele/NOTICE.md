# CED-Tiny

Le fichier `ced-tiny.onnx` est une copie inchangée, renommée, du [graphe model.onnx](https://huggingface.co/mispeech/ced-tiny/blob/ace276d29dd0bb3f3517b0fa8cf300738c409019/model.onnx) publié par la Speech Team de Xiaomi MiLM Plus dans [mispeech/ced-tiny](https://huggingface.co/mispeech/ced-tiny/tree/ace276d29dd0bb3f3517b0fa8cf300738c409019). La [fiche du modèle](https://huggingface.co/mispeech/ced-tiny) indique la licence [Apache 2.0](Apache-2.0.txt). Les noms et indices de catégories suivent la [configuration officielle de la même révision](https://huggingface.co/mispeech/ced-tiny/blob/ace276d29dd0bb3f3517b0fa8cf300738c409019/config.json).

- Révision `ace276d29dd0bb3f3517b0fa8cf300738c409019`
- Taille de 6 681 767 octets
- SHA-256 `3890f227660be71886ff48633d11a731993e0206db8a486781412c28a0873435`

Heinrich Dinkel, Yongqing Wang, Zhiyong Yan, Junbo Zhang et Yujun Wang, [CED. Consistent ensemble distillation for audio tagging](https://arxiv.org/abs/2308.11957), 2023. Le modèle a appris à repérer des événements sonores d’AudioSet. Son usage pour des voix synthétiques françaises relève de cette étude indépendante. Les auteurs du modèle n’ont pas validé les règles de décision du projet.

L’application charge directement ce graphe dans ONNX Runtime sur CPU. Aucun code du dépôt n’est importé. Le cadrage temporel, les mesures acoustiques, le regroupement des sorties et les critères d’abstention sont propres au projet. Conserver cette notice et la licence avec le fichier ONNX.
