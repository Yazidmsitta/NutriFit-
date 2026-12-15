# Checkpoints Smart NutriFit

Les quatre modèles requis sont disponibles dans le dépôt privé https://huggingface.co/AmineCh11/SmartNutriFit-Models . Ils restent ignorés par GitHub. Après accès autorisé et connexion Python, utiliser download_models.py puis verify_model_files.py. Les chemins et la révision sont épinglés dans MODEL_MANIFEST.json.

| Chemin relatif au dépôt | Mio | Requis | SHA256 |
|---|---:|---|---|
| `SmartNutriFit_FoodSeg/runs/segment/training_foodseg/runs/foodseg103_finetune_20epochs/weights/best.pt` | 7.08 | oui | `7ff216c3e48f079835749057f79e7c902e3b2d66e10c8512489bac0f646c6d2b` |
| `SmartNutriFit_FoodSeg/models/yolov8_foodseg/yolov8_foodseg103.pt` | 7.14 | oui | `d748fe6fdc83f7c3f650587ec71b42fffabdd614c2fdc5e873363468c243c855` |
| `SmartNutriFit_FoodSeg/models/dish_vit_food101/pytorch_model.bin` | 327.67 | oui | `33d6b7d44c0bb524fbb6f6d3b7d1f7c8d7c703b58882bf2a845355d9411f566d` |
| `FoodCNN-main/best_finetuned_combined_model.pth` | 83.51 | oui | `afd8462c5908778d3d0d0bb96f59d3ea082adce17c35e62e46cd41d8df7d50ad` |
| `SmartNutriFit_FoodSeg/training_foodseg/runs/foodseg103_long_50epochs/weights/best.pt` | 7.09 | secours facultatif | `0a1b46ad73af4836f55ed646265799800742e3f3cba7a746be2967c584ecc96c` |

Le YOLO original sert aussi à vérifier la taxonomie. L'ancien YOLO 44 époques est facultatif, non inclus dans cette publication de modèles. Les configurations ViT sont dans GitHub et FoodCNN-main reste frère du module.

Les poids, licences, attributions et sources correspondantes sont hébergés ensemble. Voir YOLO_LICENSE_SCOPE.md et THIRD_PARTY_NOTICES.md. Aucun token dans Git. Le script historique fetch_public_models.py ne récupère que certains poids amont ; pour l'installation complète, utiliser :
```powershell
.\.venv\Scripts\python.exe -B download_models.py
.\.venv\Scripts\python.exe -B verify_model_files.py
```
