# Checkpoints du module final

Les binaires sont présents dans la préparation locale mais restent ignorés par Git. Aucun poids ni pointeur LFS n’est publié par cette préparation. Le checkpoint final n’a pas encore de canal distant autorisé ; un clonage seul ne suffit pas.

| Chemin relatif au dépôt | Mio | Requis | SHA256 |
|---|---:|---|---|
| `SmartNutriFit_FoodSeg/runs/segment/training_foodseg/runs/foodseg103_finetune_20epochs/weights/best.pt` | 7.08 | oui | `7ff216c3e48f079835749057f79e7c902e3b2d66e10c8512489bac0f646c6d2b` |
| `SmartNutriFit_FoodSeg/models/yolov8_foodseg/yolov8_foodseg103.pt` | 7.14 | oui | `d748fe6fdc83f7c3f650587ec71b42fffabdd614c2fdc5e873363468c243c855` |
| `SmartNutriFit_FoodSeg/models/dish_vit_food101/pytorch_model.bin` | 327.67 | oui | `33d6b7d44c0bb524fbb6f6d3b7d1f7c8d7c703b58882bf2a845355d9411f566d` |
| `FoodCNN-main/best_finetuned_combined_model.pth` | 83.51 | oui | `afd8462c5908778d3d0d0bb96f59d3ea082adce17c35e62e46cd41d8df7d50ad` |
| `SmartNutriFit_FoodSeg/training_foodseg/runs/foodseg103_long_50epochs/weights/best.pt` | 7.09 | secours facultatif | `0a1b46ad73af4836f55ed646265799800742e3f3cba7a746be2967c584ecc96c` |

Le chargeur utilise aussi le YOLO original pour vérifier sa taxonomie. Les configurations ViT et manifestes sont inclus. FoodCNN-main doit rester frère du dossier SmartNutriFit_FoodSeg.

Les sources publiques sont indiquées dans MODEL_MANIFEST.json. fetch_public_models.py télécharge uniquement les fichiers ayant une URL et vérifie taille/SHA avant installation. Il refuse d’écraser un fichier existant différent et ne remplace jamais un checkpoint final manquant par l’ancien. Aucun téléchargement de poids n’a été effectué pendant cette préparation.

ViT : Apache2.0 déclarée ; FoodCNN : MIT. Le checkpoint dérivé YOLO conserve l’incertitude Apache annoncée par la fiche / AGPL indiquée par les métadonnées. Voir THIRD_PARTY_NOTICES.md et clarifier les conditions avant redistribution du dérivé. Aucune autorisation n’est inventée.

LFS installé mais quota et récupération par le collègue non confirmés. Le ViT dépasse100Mio et ne doit pas être ajouté en Git ordinaire. Les URLs publiques évitent de redistribuer une copie des poids des auteurs dans ce dépôt, mais n’établissent pas la disponibilité distante du dérivé final.

Depuis SmartNutriFit_FoodSeg :
```powershell
.\.venv\Scripts\python.exe -B verify_model_files.py
```
