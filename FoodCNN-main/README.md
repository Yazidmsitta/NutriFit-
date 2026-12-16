# Dépendance locale FoodCNN

Code d'inférence utilisé par Smart NutriFit. Licence MIT : voir LICENSE (Ayoub Agouzoul, Georgy Salakhutdinov et Georgii Kuznetsov, 2025). Source : https://github.com/FoodCNN/FoodCNN. Les scripts historiques conservent cette attribution ; certains espaces finaux ont été nettoyés sans changement de l'AST Python.

Le checkpoint best_finetuned_combined_model.pth reste local, exclu de Git et de Git LFS. Installer séparément un exemplaire autorisé et vérifier son SHA-256 selon ../SmartNutriFit_FoodSeg/MODEL_MANIFEST.json. Aucun poids n'est téléchargé automatiquement ni distribué ici.

L'application charge uniquement weight_model via DeepWeightCNN. Elle calcule les nutriments avec Ciqual, sans utiliser les régressions nutritionnelles de FoodCNN. Aucun entraînement nouveau n'a été effectué pour cette publication.
