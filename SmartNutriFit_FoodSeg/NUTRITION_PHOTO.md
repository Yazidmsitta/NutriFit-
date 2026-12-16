# Analyse nutritionnelle par photo

Démarrer depuis la racine du projet.

```powershell
.\.venv\Scripts\python.exe -B analyse_nutrition.py --port 8768 --photo-workflow --device cuda:0
```

Ouvrir http://127.0.0.1:8768/. Imprimer le repère du lien « Imprimer le repère ArUco » à 100 %, sans ajustement. Mesurer à la règle les deux côtés extérieurs du carré noir. Chacun doit mesurer 50 mm. Garder la marge blanche. Prendre la photo presque à la verticale avec le repère au niveau du plan d’appui des aliments.

Importer le JPEG ou PNG. Les contours illustrent la sortie YOLO. Corriger la classe si nécessaire ou choisir « Ignorer ». Choisir une classe dans la ligne manuelle pour un aliment manquant et saisir son poids. Choisir une fiche Ciqual correspondant à la préparation, puis calculer. Une saisie de poids prime sur l’estimation. La sauvegarde crée un JSON distinct dans le dossier de la photo sous `results/nutrition/photo/`.

## Calibration à partir de pesées

1. Photographier des portions étalées sur un seul plan, avec le repère imprimé et vérifié. Peser séparément chaque portion comestible avec la tare.
2. Séparer les séances entre calibration et validation avant de calculer les coefficients. Réserver toute photo ou série de prises de la même portion à une seule partition. Écarter les contours YOLO incorrects et les portions empilées.
3. Dans l’interface, enregistrer l’analyse pour récupérer la surface, la pesée saisie et l’empreinte de la photo normalisée dans son JSON. Reporter chaque mesure contrôlée dans `portion_calibration.json`, avec `class_id`, `preparation`, `split` (calibration ou validation), `session`, `image_sha256`, `area_cm2`, `weight_g`, `weight_source` (scale), `area_method` (aruco_planar_area_v1) et `evidence` (référence de la fiche de pesée).
4. Le prototype exige au minimum trois mesures issues de deux séances de calibration et deux mesures de validation. Ce seuil technique est un minimum. La médiane des rapports grammes/surface vient uniquement de la calibration. Le bilan par profil contient l’erreur absolue moyenne et le biais sur la validation.
5. Pour activer un profil, ajouter un objet avec `class_id`, `preparation` et `max_mae_g` dans `approved_profiles`. Fixer ce seuil avant de consulter les résultats de validation. Le formulaire n’utilise le profil que si l’erreur mesurée respecte le seuil, si la surface est dans la plage calibrée et si l’utilisateur confirme la géométrie. Le calculateur relit le fichier à chaque demande.
6. Pour une nouvelle pesée de contrôle, renseigner la colonne Balance séparément du poids saisi. Le rapport affiche le nombre d’estimations comparables, leur erreur absolue moyenne et leur biais pour la photo. Une photo référencée en calibration est exclue du contrôle.

Les profils livrés sont vides. La perspective corrige un plan. Une assiette creuse, un aliment haut, un tas ou des morceaux masqués peuvent invalider l’approximation. Pour des morceaux d’une même portion, le calcul utilise l’union des masques avant de mesurer la surface.

## Tests

```powershell
.\.venv\Scripts\python.exe -B -m unittest -v test_photo_nutrition
$env:SMARTNUTRIFIT_GPU_TEST='1'
.\.venv\Scripts\python.exe -B -m unittest -v test_photo_nutrition
```
