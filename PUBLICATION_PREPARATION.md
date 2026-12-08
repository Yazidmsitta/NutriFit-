# Publication Smart NutriFit — vérifications avant commit

Publication autorisée par l'utilisateur sur Detection_Repas uniquement, sans force. Le présent rapport consigne les contrôles préalables. Le hash final et la confirmation distante sont fournis après le push.

## Contenu

Module Python SmartNutriFit_FoodSeg/ et dépendance FoodCNN-main/ : code, frontend existant, tests, Ciqual, scripts, configurations et quelques résultats historiques agrégés. BACKEND/ et le README des collaborateurs sont inchangés. Aucun calcul nutritionnel ni modèle modifié. Le profil trained conserve la passe 960 px, conf 0.10, combined-crossclass ; legacy reste disponible.

Les quatre fichiers texte identifiés utilisent désormais des chemins relatifs. Les nettoyages d'espaces sur onze copies de scripts n'ont pas modifié leur AST Python. Le projet original reste intact.

## Checkpoints exclus

| Chemin relatif à la racine du dépôt | Mio | Stockage |
|---|---:|---|
| `SmartNutriFit_FoodSeg/training_foodseg/runs/foodseg103_long_50epochs/weights/best.pt` | 7.09 | Local uniquement |
| `SmartNutriFit_FoodSeg/models/yolov8_foodseg/yolov8_foodseg103.pt` | 7.14 | Local uniquement |
| `SmartNutriFit_FoodSeg/models/dish_vit_food101/pytorch_model.bin` | 327.67 | Local uniquement |
| `FoodCNN-main/best_finetuned_combined_model.pth` | 83.51 | Local uniquement |

Les quatre fichiers physiques sont conservés, soit 425,41 Mio, avec leurs SHA-256 d'origine. Ils sont ignorés et retirés de l'index. Aucun checkpoint ni pointeur LFS n'est publié. Le quota LFS du propriétaire n'étant pas confirmable, aucun transfert LFS n'est requis.

Voir SmartNutriFit_FoodSeg/CHECKPOINTS.md : sources, chemins attendus et installation séparée. MODEL_MANIFEST.json conserve les empreintes et tailles ; verify_model_files.py les vérifie sans télécharger ou désérialiser les poids. Un clonage neuf seul ne suffit pas pour l'inférence.

## Licences

FoodCNN : attribution et texte MIT conservés dans FoodCNN-main/LICENSE. ViT : source/révision conservées et texte Apache-2.0 inclus dans SmartNutriFit_FoodSeg/licenses/APACHE-2.0.txt. Notice et texte de la dépendance Ultralytics également inclus, sans relicencier le backend des collaborateurs.

YOLO FoodSeg103 : la contradiction Apache-2.0 déclarée / AGPL-3.0 dans les checkpoints reste documentée. Aucune autorisation de redistribution de ces poids n'est revendiquée et aucun poids n'est fourni. L'exclusion des poids ne supprime pas les obligations applicables au code Ultralytics. Voir THIRD_PARTY_NOTICES.md.

## Tests et limites

- Suite unittest : 31 tests, 30 réussis, un test CUDA historique non activé dans cette exécution standard.
- Quatre analyses HTTP/CUDA exécutées dans la copie : photo_test2.png, test_pizza.png, test8.png et plat_off.png. Upload, masques, calcul, sauvegarde et égalité poids répartis/FoodCNN vérifiés sur RTX 4060 Laptop.
- Les trois derniers cas restent incertains et comportent des classes parasites : la réussite technique ne prouve pas une précision générale. Le test historique CUDA, exécuté précédemment, passe en legacy mais échoue avec le nouveau modèle sur test8 (six portions au lieu de trois). Cette régression n'est pas masquée.
- Syntaxe Python et PowerShell vérifiée ; git diff --cached --check sans erreur.
- Scan des fichiers ajoutés : aucun secret détecté, aucun chemin personnel, aucun dataset complet, aucune photo personnelle, aucun checkpoint ni pointeur LFS.
- Les paramètres sensibles déjà présents dans le backend distant sont laissés intacts. Leurs auteurs doivent vérifier leur usage et les renouveler si nécessaire ; aucune valeur n'est reproduite ici.

Les environnements, caches, photos, annotations, résultats privés, pesées et journaux sont ignorés. Aucun entraînement ni téléchargement de dataset n'est lancé.

## Message de commit autorisé

```text
feat(nutrition): integrate trained FoodSeg103 and nutrition analysis
```

Cible exclusive : origin/Detection_Repas. Aucun push sur main, aucune publication des poids.
