# Pipeline local Smart NutriFit v1

## Utiliser une nouvelle photo

Depuis le dossier `SmartNutriFit_FoodSeg/` :

```powershell
.\.venv\Scripts\python.exe -B predict_meal.py --image "images\ma_nouvelle_photo.png" --output "results\mon_nouveau_test" --device cuda:0
```

Le dossier de sortie doit être nouveau : un dossier existant est refusé. Aucun téléchargement automatique de modèle ni installation. Si CUDA n'est pas disponible, l'exécution échoue explicitement ; --device cpu est un choix manuel possible. Les chemins des modèles sont résolus par rapport au projet, sans nécessité de les modifier pour chaque photo.

## Structure réutilisable

- predict_meal.py : interface CLI à une image.
- smartnutrifit/recognition.py : classe RecognitionPipeline, réutilisable depuis une future API.
- models/dish_vit_food101 et models/yolov8_foodseg : modèles locaux existants, SHA256 vérifiés contre les manifestes.
- results/pipeline_v1/test1…test4 : quatre essais réellement exécutés sur RTX 4060.
- results/pipeline_v1/validation.json : synthèse et contrôles des sorties.

Exemple Python pour une future application :

```python
from smartnutrifit.recognition import RecognitionPipeline
pipeline = RecognitionPipeline(device='cuda:0')  # une fois au démarrage
result = pipeline.predict('images/ma_photo.png', 'results/nouvelle_analyse')
```

Réutiliser la même instance pour plusieurs images évite de recharger les modèles. Sérialiser les appels par instance car le prédicteur YOLO est mutable ; ce module ne fournit pas de serveur ni de gestion de concurrence. Le choix d'un répertoire unique par analyse revient à l'appelant. Les sorties conservent le chemin absolu de la photo : filtrer ce champ avant une future réponse publique.

## Sorties

annotated.png contient les noms et masques YOLO, puis un pied d'image séparé avec l'hypothèse de plat ViT. predictions.json (schema_version 1.0) contient :

- image : chemin, empreinte et dimensions.
- execution : périphérique effectif de chacun des modèles, GPU et version PyTorch.
- models : dépôts, révisions figées et empreintes des poids.
- global_dish : proposition ViT, top5, 101 scores, marge et raisons d'incertitude.
- visible_ingredients.instances : ID de région, classe, score YOLO, boîte xyxy, masque PNG, aire en pixels, dimensions, polygone et raisons d'incertitude.
- visible_ingredients.class_names : les 104 classes réellement exposées par YOLO.
- uncertainty : seuils, IDs signalés et limites.
- artifacts : chemins relatifs des images et masques.

Les fichiers mask_XXX.png sont des masques binaires à la taille d'entrée (0/255). Ils sont la référence pour les trous et régions disjointes, les polygones pouvant être simplifiés. Les pixels ne sont jamais convertis en grammes. Les deux modèles ne partagent aucun mécanisme de correction : le plat ne crée ni n'impose d'ingrédient.

## Alertes d'incertitude

Valeurs heuristiques par défaut, non calibrées : score ViT < 0,60 ; écart top1/top2 < 0,15 ; score YOLO < 0,50 ; IoU de masques de même classe > 0,50 pour un doublon possible. Le seuil de détection YOLO reste 0,25 : une région faible est conservée et signalée, pas supprimée. Ces paramètres sont exposés dans predict(), et enregistrés dans chaque JSON. Ils n'ont pas été optimisés sur les quatre photos.

Les masques suspects ne sont pas fusionnés ou supprimés. Absence d'alerte ne veut pas dire bonne réponse : le faux grilled_salmon au test 2 a un score élevé. Les ingrédients manquants ne peuvent pas être déduits de ces seules sorties. manual_review_recommended reste true. Aucun pourcentage de précision générale, aucune nutrition.

## Tests réels et limites

| Photo exacte | Plat ViT | YOLO et erreurs restantes |
|---|---|---|
| repas_test.png.jpg | steak 0,4597, signalé faible | potato/carrot/steak et herbes ; fish/lemon parasites signalés faibles ; steak également faible |
| photo_test2.png | grilled_salmon 0,9950, erreur non signalée par le score | broccoli/rice/chicken duck ; poulet score 0,4974 signalé faible |
| repas_test3.png | huevos_rancheros 0,4357, faible et marge faible | deux masques egg principaux, bread, herbes ; avocado mal classé cucumber ; broccoli parasite et troisième egg faible ; doublon possible signalé |
| repas_test4.png | hamburger 0,9855 | bread/french fries ; fromage, viande et légumes visibles non identifiés séparément |

Les quatre tests réutilisent une instance chargée une fois, comme en application. Les appareils ViT et YOLO sont cuda:0. Les classes et top1 correspondent aux essais GPU précédents. Chaque JSON a été relu ; les masques correspondent aux dimensions et aux aires annoncées ; l'image annotée existe. Une tentative de réutilisation de test1 a été refusée et son JSON est resté identique. Aucun ancien résultat n'a été écrasé.

Les poids ViT ont été chargés sans clé manquante, inattendue ou incompatible ; tête 101 sorties. YOLO expose réellement une tête Segment à 104 sorties. Traitement RGB pour ViT, conversion explicite en BGR pour l'entrée NumPy YOLO. Aucune restriction des classes aux aliments attendus.

Cette intégration rend le fonctionnement réutilisable, mais n'améliore pas automatiquement les poids : l'avocat, certaines petites régions et les plats hors vocabulaire restent des problèmes. Les scores ViT et YOLO ne sont pas directement comparables. Quatre images ne constituent pas une validation indépendante, et aucune IoU de référence n'est disponible. Pas de serveur, poids, calories ou macronutriments ajoutés.
