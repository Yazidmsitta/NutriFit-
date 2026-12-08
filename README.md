# NutriFit

Plateforme fitness et nutrition, organisée en **4 parties**, chacune dans son propre dossier.

| Dossier | Rôle | Technologie | Doc |
|---|---|---|---|
| [`FRONTEND/`](FRONTEND/) | Application web : tableau de bord, coach virtuel, analyse de repas, journal, salles, profil | Next.js 14, React, Tailwind | [FRONTEND/README.md](FRONTEND/README.md) |
| [`BACKEND/`](BACKEND/) | API : comptes, connexion JWT, profil, plan nutritionnel, salles de sport | Java 21, Spring Boot, PostgreSQL | [BACKEND/AGENTS.md](BACKEND/AGENTS.md) |
| [`FitMotion/`](FitMotion/) | IA du coach virtuel : reconnaissance automatique de l'exercice, comptage des répétitions, conseils de posture | Python, FastAPI, TensorFlow, MediaPipe | [FitMotion/README.md](FitMotion/README.md) |
| [`DETECTION_REPAS/`](DETECTION_REPAS/) | IA d'analyse de repas : photo → aliments → grammes → calories (table Ciqual) | Python, PyTorch, YOLOv8, ViT | [DETECTION_REPAS/SmartNutriFit_FoodSeg/README.md](DETECTION_REPAS/SmartNutriFit_FoodSeg/README.md) |

## Lancer le projet en local

Double-cliquez sur **`lancer_nutrifit.bat`** : il ouvre trois fenêtres et le navigateur.

| Service | Adresse | Page du site qui l'utilise |
|---|---|---|
| Site (Next.js) | http://localhost:3000 | toutes |
| Coach virtuel (FitMotion) | http://localhost:8000 | `/coach` |
| Détection de repas | http://localhost:8001 | `/nutrition/analyze` |

Le site parle **directement** aux deux IA, sans passer par le backend Spring. Sans backend, la connexion
utilise les comptes de démonstration et le journal est gardé dans le navigateur.

Première installation (une seule fois, Python 3.11) :

```powershell
cd FitMotion; python -m venv .venv; .venv\Scripts\pip install -r requirements.txt; cd ..
cd DETECTION_REPAS\SmartNutriFit_FoodSeg; python -m venv .venv
.venv\Scripts\pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
.venv\Scripts\pip install -r requirements-runtime.txt -r requirements-api.txt; cd ..\..
cd FRONTEND; npm install
```

Les adresses des IA se règlent dans `FRONTEND/.env.local` (voir `FRONTEND/.env.example`).

Le dossier `FRONTEND/design/` contient les anciennes maquettes (export Google Stitch).

## Points d'attention

- **Modèles de la détection de repas** : ils ne sont pas dans git (environ 450 Mo). Il faut les copier à la main ; voir `DETECTION_REPAS/SmartNutriFit_FoodSeg/CHECKPOINTS.md`.
- **Modèles de FitMotion** : ils sont fournis dans `FitMotion/models/` et `FitMotion/artifacts/`.
- **Secrets** : ne jamais committer de fichier `.env` ; seuls les `.env.example` sont suivis.
