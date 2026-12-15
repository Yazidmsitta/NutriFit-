# Smart NutriFit — module nutritionnel final

Le code local préparé regroupe YOLOv8n-seg FoodSeg103 final20époques (104indices), ViT Food101, FoodCNN, Ciqual2025, corrections permanentes par image et chatbot Gemini avec Markdown sécurisé.

**Livraison du code uniquement :** les poids restent à récupérer séparément. Le checkpoint final nécessite encore un canal de distribution autorisé ; un clonage sans poids ne permet pas de lancer l’application. Les fichiers BACKEND et frontEnd ne font pas partie de cette livraison.

Guide complet : [INSTALLATION_SMART_NUTRIFIT.md](../INSTALLATION_SMART_NUTRIFIT.md). Modèles : [CHECKPOINTS.md](CHECKPOINTS.md). Conditions : [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Le profil trained pointe vers runs/segment/training_foodseg/runs/foodseg103_finetune_20epochs/weights/best.pt. L’ancien modèle est conservé localement ; --model permet un choix explicite sans modifier les poids. Les classes, FoodCNN, la répartition des grammes et les calculs Ciqual restent ceux du projet original.

Le serveur utilise /photo et fonctionne localement en CUDA ou CPU explicitement choisi. Aucun endpoint d’analyse JSON d’intégration au frontend commun n’est prétendu ; ce raccordement reste à définir avec le collègue.

Les datasets complets, photos personnelles, .venv, caches, clés, résultats privés et registre réel des corrections ne sont pas publiés. Les tests synthétiques sont fournis ; le rejeu de sorties historiques privées est facultatif.
