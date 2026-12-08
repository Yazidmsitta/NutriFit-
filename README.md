# NutriFit

Plateforme fitness et nutrition, organisée en **4 parties**, chacune dans son propre dossier.

| Dossier | Rôle | Technologie | Doc |
|---|---|---|---|
| [`FRONTEND/`](FRONTEND/) | Application web : tableau de bord, coach virtuel, analyse de repas, journal, salles, profil | Next.js 14, React, Tailwind | [FRONTEND/README.md](FRONTEND/README.md) |
| [`BACKEND/`](BACKEND/) | API : comptes, connexion JWT, profil, plan nutritionnel, salles de sport | Java 21, Spring Boot, PostgreSQL | [BACKEND/AGENTS.md](BACKEND/AGENTS.md) |
| [`FitMotion/`](FitMotion/) | IA du coach virtuel : reconnaissance automatique de l'exercice, comptage des répétitions, conseils de posture | Python, FastAPI, TensorFlow, MediaPipe | [FitMotion/README.md](FitMotion/README.md) |
| [`DETECTION_REPAS/`](DETECTION_REPAS/) | IA d'analyse de repas : photo → aliments → grammes → calories (table Ciqual) | Python, PyTorch, YOLOv8, ViT | [DETECTION_REPAS/SmartNutriFit_FoodSeg/README.md](DETECTION_REPAS/SmartNutriFit_FoodSeg/README.md) |

Le dossier `FRONTEND/design/` contient les anciennes maquettes (export Google Stitch).

## Points d'attention

- **Modèles de la détection de repas** : ils ne sont pas dans git (environ 450 Mo). Il faut les copier à la main ; voir `DETECTION_REPAS/SmartNutriFit_FoodSeg/CHECKPOINTS.md`.
- **Modèles de FitMotion** : ils sont fournis dans `FitMotion/models/` et `FitMotion/artifacts/`.
- **Secrets** : ne jamais committer de fichier `.env` ; seuls les `.env.example` sont suivis.
