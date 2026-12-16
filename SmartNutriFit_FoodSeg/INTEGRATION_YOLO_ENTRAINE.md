# Intégration YOLO FoodSeg103 entraîné — 8 décembre 2026

## Résultat technique et réserves

Le checkpoint entraîné est actif par défaut. Intégration fonctionnelle, sans validation d'une amélioration générale de la reconnaissance. Le frontend, les routes, les références Ciqual, FoodCNN et les formules nutritionnelles sont inchangés. La seule modification de photo_nutrition.py désactive l'exclusion automatique des anciens doublons pour les nouvelles prédictions filtrées ; les diagnostics restent présents. Les anciennes analyses ne sont pas réécrites.

## Fichiers

- Créé : smartnutrifit/postprocessing.py (logique extraite sans changement des trois modes).
- Modifié : training_foodseg/test_postprocessing.py (importe le filtre partagé).
- Modifié : smartnutrifit/recognition.py (profils trained/legacy, intégrité, taxonomie, une passe, traces et aperçu filtré).
- Modifié : smartnutrifit/photo_nutrition.py (pas de seconde exclusion automatique pour combined-crossclass).
- Créé : config/foodseg_trained.json (chemin, SHA-256, 104 noms et indices vérifiés).
- Créé : test_trained_postprocessing.py (six tests synthétiques).
- Créé : training_foodseg/verify_trained_integration.py (comparaison reproductible et parcours HTTP, nouveaux dossiers uniquement).
- Sauvegardes : backups/trained_integration_20261208_164626/ (trois fichiers préexistants modifiés).

## Modèle et configuration

Checkpoint : training_foodseg/runs/foodseg103_long_50epochs/weights/best.pt

SHA-256 : 0a1b46ad73af4836f55ed646265799800742e3f3cba7a746be2967c584ecc96c

Taxonomie identique au modèle original : 104 classes, indices 0 à 103 ; 0 est background. Ce n'est pas le manifeste d'annotation à 105 classes incluant quinoa.

Une seule passe YOLO à imgsz=960, conf=0.10, retina_masks=True, cuda:0. Aucun appel YOLO complémentaire pour les alternatives ou le multirésolution. ViT et la confirmation pizza existante restent indépendants de cette passe.

Filtrage combined-crossclass : même classe, Mask IoU strictement >0.80 OU IoS strictement >0.90, meilleure confiance conservée ; puis uniquement sauce couverte strictement à plus de 95 % par un egg conservé de score supérieur. Les autres conflits interclasses restent diagnostiqués, pas automatiquement supprimés. Les identifiants bruts, scores, surfaces, polygones, retained_ids et raisons des suppressions figurent dans prediction/predictions.json, visible_ingredients.postprocessing. Les composites pizza conservent leurs source_detection_ids.

## Vérifications

- Syntaxe des cinq modules/tests initiaux et du script de vérification : OK.
- Suite unittest test_trained_postprocessing test_multiscale test_photo_nutrition test_service_context test_weight_validation : 31 tests exécutés, 30 réussis, 1 test CUDA ignoré initialement car activation explicite requise.
- Test CUDA historique ensuite activé avec SMARTNUTRIFIT_GPU_TEST=1 : mode legacy réussi ; mode trained échoué (test8 : 6 lignes au lieu des 3 attendues). Le test n'a pas été réécrit pour masquer cette régression.
- 300 comparaisons synthétiques du filtre partagé contre le script sauvegardé : égalité exacte.
- Trois images demandées : égalité exacte application/script des classes, scores (tolérance 1e-7), surfaces en pixels, IDs retenus et justifications. Ces images sont dans images/train : elles ne constituent pas une validation indépendante.
- 23 analyses HTTP réelles : trois images demandées et les 20 fichiers du dossier images. Upload, calcul, sauvegarde et aperçu PNG : OK. YOLO, ViT et FoodCNN exécutés sur NVIDIA GeForce RTX 4060 Laptop GPU, cuda:0.
- Somme des poids alloués égale au poids FoodCNN au centigramme pour les 23 analyses. Masques des portions non vides ; valeurs Ciqual vérifiées contre grams * per_100g / 100. La répartition des pixels communs conserve la formule existante.
- Correction facultative testée : reclassement d'une portion en kiwi, 100 g saisis, 60.9 kcal, source user_entered, sauvegarde réussie.
- Le SHA-256 du checkpoint entraîné est inchangé après les tests.
- Diff du frontend intégré dans photo_nutrition.py : aucun changement HTML/CSS/formulaires ; seuls trois lignes Python sont ajoutées avant les diagnostics des doublons.

| Image | Avant filtre | Après filtre | Parité exacte | FoodCNN g | État nutritionnel |
|---|---:|---:|---|---:|---|
| foodseg_845.png | 4 | 4 | Oui | 703.08 | complete |
| foodseg_3810.png | 7 | 5 | Oui | 668.13 | uncertain |
| foodseg_2232.png | 12 | 10 | Oui | 803.32 | uncertain |

## Résultats de reconnaissance et nutrition

Les calories ci-dessous sont les sous-totaux réellement calculés par les références existantes, pas des vérités nutritionnelles mesurées. complete signifie que les fiches/poids sont calculables selon les contrôles existants, pas que toutes les classes sont correctes. Les poids n'ont pas de référence balance. Aucun pourcentage de précision n'est revendiqué.

| Photo | Portions après filtrage et logique applicative existante | FoodCNN g | Statut | Sous-total kcal |
|---|---|---:|---|---:|
| foodseg_845.png | green beans, pasta, sausage, tomato | 703.08 | complete | 1293.6045 |
| foodseg_3810.png | noodles, rape, chicken, steak, pork | 668.13 | uncertain | 596.6299 |
| foodseg_2232.png | green beans, lemon, wine, pork, french fries, steak, sauce, egg, ice cream | 803.32 | uncertain | 232.17346 |
| allo2.png | strawberry, cilantro mint, mango, lemon | 475.38 | uncertain | 103.57308 |
| cap44.png | tomato, potato, salmon, lettuce, cilantro mint, bread | 589.22 | partial | 677.07412 |
| cap_33.png | potato, tomato, cilantro mint, lettuce, salmon, cucumber | 527.34 | partial | 583.25552 |
| cap_gym22.png | broccoli, corn, chicken, pork | 397.55 | uncertain | 282.018 |
| gym_plate.png | carrot, salmon, noodles, broccoli | 499.49 | complete | 713.23849 |
| nouv_plat.png | French beans, potato, salmon | 402.9 | complete | 474.9719 |
| photo_test2.png | broccoli, rice, chicken | 595.37 | complete | 647.1116 |
| pizzzzaaaa.png | chicken, pizza | 358.97 | complete | 694.9098 |
| plat_broc_chicken.png | broccoli, chicken, salmon | 373.57 | uncertain | 372.6076 |
| plat_gym.png | corn, cauliflower, pork, steak, chicken | 448.81 | uncertain | 332.17045 |
| plat_off.png | shrimp, wine, cilantro mint, french fries, pasta | 478.25 | uncertain | 386.35227 |
| repas_test.png.jpg | potato, cilantro mint, carrot, pineapple, steak | 947.03 | partial | 699.74874 |
| repas_test3.png | cilantro mint, egg, bread, avocado | 582.76 | partial | 1023.7508 |
| repas_test4.png | french fries, bread, sauce, lemon, banana | 407.33 | uncertain | 176.3892 |
| repas_test5.png | lemon, carrot, broccoli, cilantro mint, rice, chicken, sauce, garlic, spring onion, pasta | 522.55 | uncertain | 437.95657 |
| repas_test6.png | tomato, steak, rice, lettuce, avocado, snow peas, cilantro mint | 746.81 | uncertain | 688.63045 |
| test7.png | corn, cauliflower, sausage, bread | 346.57 | uncertain | 401.57404 |
| test8.png | strawberry, blueberry, cucumber, cilantro mint, kiwi, juice | 365.27 | uncertain | 135.65711 |
| test_pizza.png | pizza, sausage, fried meat, walnut | 292.91 | uncertain | 624.3264 |
| xx.png | tomato, pizza | 268.09 | complete | 501.95184 |

## Anomalies observées

- foodseg_845 : couverture exploitable des pâtes et de la saucisse, petite détection tomato à 0.248 ; la classe green beans couvre des petits pois visuellement. Pas de métrique de justesse calculée.
- foodseg_3810 : plusieurs classes concurrentes sur la viande (chicken duck, steak, pork). Le filtre demandé ne les supprime pas.
- foodseg_2232 : classes wine et ice cream parasites ; sauce reste présente car la règle spécifique exige son inclusion dans un egg conservé de score supérieur.
- test8 : kiwi récupéré, mais cucumber, cilantro mint et juice conservés en plus de strawberry et blueberry ; régression du test historique.
- plat_off : shrimp et pasta conservés, mais wine, cilantro mint et french fries parasites.
- plat_broc_chicken : broccoli et chicken conservés, mais un fish parasite devient salmon selon le mode de démonstration existant. Cette hypothèse n'est pas une distinction apprise par le modèle.
- Certaines pizzas gardent des détections supplémentaires : pizzzzaaaa contient chicken + pizza ; test_pizza garde notamment sausage. Les règles pizza existantes sont conservées, pas élargies artificiellement.
- cap_gym22 n'a plus le même résultat que la version historique ; le nouveau profil ne réapplique volontairement pas les anciennes exclusions interclasses.

Ces régressions proviennent des nouvelles détections et de la configuration demandée. Aucun remplacement arbitraire de classe, changement de poids, de fiche ou de recette n'a été ajouté. Le mode legacy est recommandé si la priorité est de retrouver les résultats historiques ; ne pas affirmer que ce checkpoint améliore toutes les photos.

## Lancement et retour arrière

Depuis PowerShell :

```powershell
Set-Location './SmartNutriFit_FoodSeg'
$env:SMARTNUTRIFIT_RECOGNITION = 'trained'
.\.venv\Scripts\python.exe analyse_nutrition.py --port 8768 --photo-workflow --device cuda:0 --demo-chicken-only --demo-salmon-only
```

Ne pas lancer une seconde instance si le port 8768 écoute déjà. L'application démarrée pendant l'intégration reste active.

Ouvrir http://127.0.0.1:8768/photo, sélectionner une image, puis Analyser mon repas. Exemple déjà calculé sur le serveur actif : http://127.0.0.1:8768/photo/869f1ce7de364368ab76de29a7e7070f

Retour à l'ancien modèle : arrêter uniquement le serveur 8768 concerné, remplacer la variable d'environnement par 'legacy', puis relancer exactement la même commande. Aucun poids à recopier ou à écraser. L'ancien modèle reste models/yolov8_foodseg/yolov8_foodseg103.pt. Les options et le comportement multirésolution historiques sont préservés pour ce profil.

Test CLI d'une photo (nouveau dossier obligatoire) :

```powershell
$env:SMARTNUTRIFIT_RECOGNITION = 'trained'
.\.venv\Scripts\python.exe predict_meal.py --image .\images\photo_test2.png --output .\results\verification_nouveau_modele_01 --device cuda:0
```

Reproduction de la vérification complète (crée un nouveau dossier UUID) :

```powershell
.\.venv\Scripts\python.exe training_foodseg/verify_trained_integration.py
```

Résultats détaillés : results/trained_integration/7174a964daa34055b32c883a223bae1f/integration.json et sous-dossiers (avant/après, masques et analyses JSON).

Aucun entraînement lancé ; checkpoints, dataset et annotations validées non modifiés. Aucun appel à une API externe. Le port 8769 n'a pas été redémarré ni modifié.
