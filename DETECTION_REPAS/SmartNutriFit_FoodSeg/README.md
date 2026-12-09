# Smart NutriFit — module local d’analyse nutritionnelle

Ce dossier Python est ajouté à côté de BACKEND, sans modifier le backend Spring ni son API. Il expose l'interface locale existante sur /photo. Aucune intégration HTTP au backend Java n'est prétendue.

## Modèles

- YOLOv8n-seg FoodSeg103 entraîné : training_foodseg/runs/foodseg103_long_50epochs/weights/best.pt, 104 classes (background inclus). Une passe à 960 px, conf=0.10, combined-crossclass (Mask IoU>0.80 ou IoS>0.90 entre mêmes classes ; sauce couverte >95 % par un egg conservé de meilleur score).
- Ancien YOLO : models/yolov8_foodseg/yolov8_foodseg103.pt, conservé pour le profil legacy.
- ViT Food-101 : models/dish_vit_food101/, classification du plat et confirmation pizza.
- FoodCNN : ../FoodCNN-main/, poids global estimé puis réparti par surfaces de masques, sans double compte des pixels communs.
- Ciqual 2025 : ciqual_nutrition.json, références, unités pour 100 g et hypothèses conservées.

Les quatre checkpoints ne sont pas publiés, ni comme binaires Git ni comme pointeurs LFS. Ils doivent être installés séparément aux chemins décrits dans CHECKPOINTS.md, puis contrôlés avec verify_model_files.py et MODEL_MANIFEST.json. Un clonage seul ne suffit pas pour lancer l'inférence. Ne charger que des checkpoints de confiance.

## Environnement Windows / Python 3.12

Réutiliser un environnement compatible avec CUDA. La préparation a été testée avec torch 2.11.0+cu128 et torchvision 0.26.0+cu128. Pour créer un environnement séparé si nécessaire :

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python.exe -m pip install -r requirements-runtime.txt
```

Les outils de préparation FoodSeg utilisent aussi pyarrow ; cela n'est pas nécessaire pour l'inférence et n'est pas installé par requirements-runtime.txt. Aucun dataset n'est inclus.

## Démarrage

Avant le premier lancement, installer les poids autorisés et exécuter `python verify_model_files.py` (aucun téléchargement automatique).

Depuis ce dossier :

```powershell
.\start_nutrition.ps1 -DemoChickenOnly -DemoSalmonOnly
```

Ouvrir http://127.0.0.1:8768/photo, choisir un PNG/JPEG puis Analyser mon repas. Les modes de démonstration supposent respectivement que chicken duck signifie poulet et fish signifie saumon ; omettre ces options si les photos ne respectent pas ces hypothèses. Il ne s'agit pas d'une capacité du modèle à distinguer ces espèces.

Le lanceur utilise examples/manual_portions.json pour initialiser le calcul manuel sans publier de validations privées. Cet exemple n'est pas une annotation validée. Pour réutiliser une vraie validation locale avec le lancement Python direct, fournir --validation CHEMIN_DU_JSON.

Banc d'essai indépendant :

```powershell
.\.venv\Scripts\python.exe -B validate_weights.py
```

Adresse : http://127.0.0.1:8769/. Les analyses et pesées restent dans results/, ignoré par Git. Ne pas démarrer un doublon si le port est occupé.

Ancien modèle : relancer start_nutrition.ps1 avec -Recognition legacy. Aucun checkpoint n'est écrasé.

## Utilisation avec le site NutriFit (API JSON)

Le site NutriFit (page `/nutrition/analyze`) n'utilise pas les pages HTML ci-dessus : il appelle l'API JSON
`smartnutrifit/api.py`, qui reprend exactement la même chaîne (segmentation → reconnaissance → grammes →
Ciqual → corrections). Elle est lancée automatiquement par `npm run dev` à la racine du dépôt, ou à la main :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-runtime.txt -r requirements-api.txt
$env:SMARTNUTRIFIT_DEVICE="cpu"   # ou cuda:0 avec une carte NVIDIA
.\.venv\Scripts\python.exe -m uvicorn smartnutrifit.api:app --host 127.0.0.1 --port 8001
```

| Route | Rôle |
|---|---|
| `GET /api/health` | État du service et poids manquants |
| `GET /api/catalog` | Aliments Ciqual et classes reconnues |
| `POST /api/analyses` | Analyse d'une photo (champ `image`, JPEG/PNG) |
| `POST /api/analyses/{id}/recalculate` | Recalcul après corrections (aliment, référence Ciqual, grammes, ajouts) |
| `GET /api/analyses/{id}/preview` | Image avec les aliments détectés |
| `POST /api/manual` | Calcul manuel sans photo |
| `GET /api/marker` | Marqueur ArUco à imprimer |

Avec Python 3.11, `numpy` 2.4.x est utilisé (2.5.x exige Python 3.12). Sans `FoodCNN-main`, les grammes sont
saisis à la main ou estimés avec le marqueur ArUco.

## Tests

```powershell
.\.venv\Scripts\python.exe -B -m unittest test_trained_postprocessing test_multiscale test_photo_nutrition test_service_context test_weight_validation
```

SMARTNUTRIFIT_GPU_TEST=1 active le test HTTP/CUDA historique qui exige des photos locales non publiées. Il passe en legacy mais échoue actuellement avec le nouveau modèle (test8 contient six portions au lieu de trois). Ne pas interpréter les tests de calcul réussis comme une validation de reconnaissance.

## Fonctionnalités et limites

Frontend existant, contours, surfaces en pixels, FoodCNN, cartes nutritionnelles, hypothèses Ciqual, avertissements, corrections facultatives et ArUco conservés. Les grammes sont des estimations expérimentales, pas des mesures. Un bilan calculable n'atteste pas que la reconnaissance soit correcte. Plusieurs photos montrent encore des classes parasites. Aucun entraînement n'est lancé par le serveur ou les tests.

training_artifacts/ contient des résultats historiques authentiques, distincts des tests d'intégration. Les datasets, photos de repas, validations privées, exports, caches et environnements sont exclus. ConvNeXt/SegFormer et leurs poids expérimentaux ne sont pas nécessaires à ce pipeline et ne sont pas inclus. Voir THIRD_PARTY_NOTICES.md avant redistribution.
