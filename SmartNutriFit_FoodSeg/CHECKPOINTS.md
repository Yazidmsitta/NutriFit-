# Installer séparément les checkpoints

Aucun poids n'est publié dans Git ou Git LFS. Les binaires locaux existants sont conservés sans modification. Après un clonage neuf, l'inférence nécessite leur installation séparée.

Tous les chemins ci-dessous sont relatifs à la racine du dépôt (le dossier contenant BACKEND/).

| Chemin attendu | Octets | SHA-256 |
|---|---:|---|
| `SmartNutriFit_FoodSeg/training_foodseg/runs/foodseg103_long_50epochs/weights/best.pt` | 7434740 | `0a1b46ad73af4836f55ed646265799800742e3f3cba7a746be2967c584ecc96c` |
| `SmartNutriFit_FoodSeg/models/yolov8_foodseg/yolov8_foodseg103.pt` | 7489863 | `d748fe6fdc83f7c3f650587ec71b42fffabdd614c2fdc5e873363468c243c855` |
| `SmartNutriFit_FoodSeg/models/dish_vit_food101/pytorch_model.bin` | 343584369 | `33d6b7d44c0bb524fbb6f6d3b7d1f7c8d7c703b58882bf2a845355d9411f566d` |
| `FoodCNN-main/best_finetuned_combined_model.pth` | 87568170 | `afd8462c5908778d3d0d0bb96f59d3ea082adce17c35e62e46cd41d8df7d50ad` |

## Provenance et installation

- FoodCNN : obtenir un exemplaire autorisé depuis https://github.com/FoodCNN/FoodCNN et conserver sa licence MIT.
- ViT : récupérer les fichiers de la révision nateraw/food indiquée dans models/dish_vit_food101/manifest.json, en respectant Apache-2.0. Les fichiers de configuration et le manifeste sont déjà inclus.
- YOLO original et entraîné : conserver les exemplaires locaux de confiance, ou demander un accès autorisé. Aucune URL publique pour le modèle entraîné n’est inventée. Clarifier les mentions de licence contradictoires avant toute redistribution.
- Copier manuellement les quatre fichiers aux chemins indiqués, sans les ajouter à Git. Une sauvegarde privée indépendante du dépôt est recommandée. Ne pas modifier les poids pour nettoyer leurs métadonnées.

Depuis SmartNutriFit_FoodSeg/ :

```powershell
.\.venv\Scripts\python.exe -B verify_model_files.py
```

Le vérificateur contrôle présence, taille et SHA-256 ; il ne désérialise pas les checkpoints et ne télécharge rien. Une empreinte prouve l’identité du fichier, pas la précision du modèle ni un droit de redistribution. Après vérification, suivre README.md pour lancer le serveur. Le profil legacy nécessite aussi son ancien checkpoint.
