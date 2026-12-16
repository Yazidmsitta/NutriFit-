# Validation de l'installation publique sans token

## Configuration inchangée des modèles
Dépôt public : https://huggingface.co/AmineCh11/SmartNutriFit-Models . Révision fixée 3dabc154c3ae55e3370cb5e2670381d9d18464cd. Les quatre chemins, tailles, SHA-256 et la référence de l'archive de sources restent inchangés ; seul le statut privé et les descriptions d'accès sont actualisés dans le manifeste.

## Correction
Pour la livraison publique, download_models.py passe explicitement token=False et ne consulte pas get_token. Aucun compte, login ou token nécessaire. Le mode privé explicite reste isolé pour compatibilité. Les fichiers existants valides ne sont pas retéléchargés ; les fichiers différents sont préservés. Vérifications taille/SHA, révision fixe, contrôle des chemins et installation atomique conservés.

Windows : cache court ~/.snf/hf par défaut, et conversion des chemins de cache et destination en chemins étendus Windows. Le test réel utilise un cache volontairement profond dépassant la limite traditionnelle des chemins. Aucune protection Windows ni option système désactivée.

## Vérifications réelles
- Nouveau clone GitHub de Detection_Repas, nouveau venv Python 3.12 et installation réelle des dépendances, avec réutilisation éventuelle des roues du cache pip. pip check : aucun conflit.
- Environnement de test sans HF_TOKEN ni HUGGING_FACE_HUB_TOKEN, HF_HOME et HF_TOKEN_PATH isolés et vides ; get_token() retourne None.
- Téléchargement réel des quatre checkpoints et de l'archive de licences/sources depuis Hugging Face public avec un cache neuf et volontairement long. Aucun poids provenant du projet original ou de l'USB.
- Les quatre SHA-256 sont conformes. verify_model_files.py retourne 0 ; l'absence de l'ancien checkpoint 44 époques est facultative et non bloquante. --check confirme aussi l'archive.
- Tests de non-régression : 112 tests, 111 réussis, 1 ignoré (archives privées absentes), 0 échec ; dont 12 tests du téléchargeur couvrant l'absence de lecture/transmission du token, les empreintes, la conservation des fichiers, les chemins et les erreurs réseau. Deux suites JavaScript réussies.
- Analyse CUDA réelle dans le nouvel environnement : YOLO final, ViT et FoodCNN chargés depuis les seuls fichiers téléchargés anonymement. Répartition du poids conservée, sauvegarde et correction persistante après réimportation vérifiées. Cette photo existante ne constitue pas une validation indépendante de précision.
- Aucun entraînement, aucun changement de poids, aucun appel réel Gemini. La clé personnelle Gemini reste facultative et distincte de l'accès Hugging Face.

Les avertissements de cache sans symlinks et d'absence de hf_xet sont non bloquants : téléchargement HTTPS normal réussi. Les modèles restent expérimentaux ; ces vérifications ne constituent pas une mesure de précision nutritionnelle.

## Portée
Aucun fichier BACKEND/frontEnd changé ou indexé, aucun secret ajouté. Publication exclusivement sur Detection_Repas, sans force push, sans PR et sans changement de main. Les constats de l'ancienne livraison privée sont identifiés comme historiques dans VALIDATION_INSTALLATION_HF.md ; les instructions actuelles sont dans INSTALLATION_SMART_NUTRIFIT.md.
