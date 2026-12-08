# Smart NutriFit — Démonstration du module nutritionnel

## Démarrage local

Depuis le dossier SmartNutriFit_FoodSeg, ouvrir deux fenêtres PowerShell. Utiliser l’environnement virtuel existant et garder une seule instance par port.

Application principale sur [8768](http://127.0.0.1:8768/photo)

```powershell
.\.venv\Scripts\python.exe -B analyse_nutrition.py --port 8768 --photo-workflow --device cuda:0 --demo-chicken-only --demo-salmon-only
```

Banc de validation sur [8769](http://127.0.0.1:8769/)

```powershell
.\.venv\Scripts\python.exe -B validate_weights.py
```

Les deux options de démonstration supposent que les détections génériques de volaille et de poisson correspondent respectivement au poulet et au saumon. Retirer ces options pour des repas qui ne respectent pas ces hypothèses.

## Démonstration

1. Ouvrir /photo, importer un PNG ou JPEG, puis cliquer sur Analyser.
2. Lire les contours, les grammes estimés et les kcal, protéines, glucides et lipides. Un bilan partiel ou incertain affiche un sous-total. Le test 7 illustre un repas complet, test_pizza.png une pizza en une portion, et plat_broc_chicken.png une analyse incertaine.
3. Pour modifier une classe, une référence ou un poids, ouvrir Corrections facultatives et ArUco, puis cliquer sur Calculer et enregistrer. Les exports sont dans results/nutrition/photo.
4. Sur 8769, sélectionner l’analyse sauvegardée. Saisir des pesées uniquement lorsqu’elles ont été réellement mesurées. Le banc conserve ses propres données.

## Modèles et limites

YOLOv8 FoodSeg à 104 classes fournit les masques. ViT Food-101 fournit la classification du plat, utilisée notamment pour confirmer des pizzas. FoodCNN estime le poids total à partir de la photo entière. La répartition entre portions utilise leurs surfaces visibles en évitant de compter plusieurs fois les pixels communs. Le catalogue Ciqual 2025 fournit les valeurs pour 100 g et l’interface présente les hypothèses de préparation. Le repère ArUco est facultatif.

Les grammes et la nutrition sont des estimations. L’épaisseur, l’occlusion, les portions manquées et les recettes inconnues peuvent fausser le résultat. Un bilan complet signifie que les portions retenues sont calculables sans alerte. Une classe YOLO ou un score élevé ne garantit pas la reconnaissance. Aucun nouveau modèle n’a été entraîné pour cette livraison.

## Tests ciblés

```powershell
$env:SMARTNUTRIFIT_GPU_TEST = '1'
.\.venv\Scripts\python.exe -B -m unittest test_multiscale test_photo_nutrition test_service_context test_weight_validation
```

Le test historique test_ingredient_validation.py requiert le serveur validate_ingredients.py sur 8765. Pour conserver les validations existantes, lancer ce serveur avec --output vers un dossier temporaire, puis exécuter le test depuis un dossier temporaire contenant une copie de results/pipeline_v1 et un dossier results/ingredient_validation.