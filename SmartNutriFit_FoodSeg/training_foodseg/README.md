# training_foodseg

Ouvrir RAPPORT.md pour l’état réel des données et la procédure proposée.

Fichiers créés dans ce dossier

- audit.py inspecte les exports sans les modifier et produit audit.json.
- audit.json conserve les chemins sources, états de revue, classes et erreurs.
- annotations.csv et images.csv donnent les inventaires.
- data.template.yaml conserve exactement les noms du checkpoint à 104 classes.
- provenance.template.json décrit les informations attendues par image du futur dataset. Remplacer tous les champs d’exemple par des données réelles.
- train.py valide un dataset indépendant et peut ensuite mesurer une baseline, faire une époque de test, lancer jusqu’à dix époques et comparer le meilleur poids. Le comportement par défaut valide uniquement les données.

Depuis la racine du projet

```powershell
.\.venv\Scripts\python.exe -B training_foodseg/audit.py
.\.venv\Scripts\python.exe -B training_foodseg/train.py --help
```

Lorsque le dataset aura été constitué, remplacer DATASET par son chemin réel.

```powershell
.\.venv\Scripts\python.exe -B training_foodseg/train.py --data DATASET/data.yaml --run training_foodseg/experiments/essai_01
```

Après validation du dataset et confirmation des ressources nécessaires à l’expérience

```powershell
.\.venv\Scripts\python.exe -B training_foodseg/train.py --data DATASET/data.yaml --run training_foodseg/experiments/essai_01 --train --epochs 10
```

Le dossier d’expérience doit être nouveau. Le meilleur poids sera dans finetune/weights/best.pt. Il sera évalué sur le même split que la baseline. Le modèle de production reste au chemin d’origine et aucune intégration automatique n’est prévue.

Les huit photos actuellement compatibles couvrent 23 classes et 40 régions. La préparation retient leur usage en régression. Une collecte supplémentaire est nécessaire pour mesurer une amélioration généralisable. Aucune époque n’a été exécutée pendant cette mission.
