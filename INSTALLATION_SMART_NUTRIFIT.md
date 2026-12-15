# Installation du module Smart NutriFit

**Livraison du code et des configurations uniquement.** Les checkpoints sont exclus : le modèle final n’a pas encore de source distante de récupération autorisée. Un clonage seul ne permet donc pas de lancer toute l’application. Les fichiers des collaborateurs ne sont pas modifiés.

## 1. Organisation et prérequis
Le module Python se trouve dans SmartNutriFit_FoodSeg/, FoodCNN-main/ est son dossier frère. BACKEND/ appartient au projet collaboratif et n’est pas modifié par cette préparation. Le module expose une interface locale /photo ; aucune API JSON d’analyse destinée au frontend commun n’est prétendue. L’intégration au frontend commun reste un travail distinct.

Windows11, Python3.12, stockage disponible pour les modèles (~426Mio requis, plus packages PyTorch) et, pour CUDA, pilote NVIDIA compatible. CPU reste utilisable explicitement mais plus lent. Aucune installation ou aucun entraînement n’est lancé automatiquement.

Utiliser un chemin court, par exemple C:\dev\NutriFit-, pour éviter la limite Windows des chemins longs, notamment dans history/<hash> des corrections. Le premier contrôle dans un dossier très imbriqué a rencontré cette limite ; aucun contournement de sécurité Windows n’a été appliqué.

Pour récupérer le code publié :
```powershell
git clone --branch Detection_Repas --single-branch https://github.com/Yazidmsitta/NutriFit-.git
Set-Location "NutriFit-\SmartNutriFit_FoodSeg"
py -3.12 -m venv .venv
```

## 2. Dépendances
CUDA128, configuration testée sur RTX4060 :
```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python.exe -m pip install -r requirements-runtime.txt
```
Alternative CPU, à la place de la première commande :
```powershell
.\.venv\Scripts\python.exe -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cpu
```
Ne pas installer les deux variantes dans le même environnement. Vérifier CUDA sans prétendre qu’un pilote absent est corrigé par pip :
```powershell
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__); print(torch.cuda.is_available())"
```
Les versions des dépendances sont celles de l’environnement source testé. Une installation réseau neuve n’a pas été effectuée lors de cette préparation ; sa disponibilité sur le PC cible doit être confirmée. Les outils de conversion de datasets peuvent demander des dépendances supplémentaires non nécessaires au serveur.

## 3. Modèles indispensables
Les chemins et SHA exacts sont dans MODEL_MANIFEST.json et CHECKPOINTS.md. Les checkpoints sont ignorés par Git et ne sont pas publiés avec cette préparation.

Requis : YOLO final20époques, YOLO FoodSeg original (utilisé par le chargeur pour vérifier sa taxonomie), ViT Food101 et FoodCNN. L’ancien YOLO44époques est un secours facultatif.

Les trois poids d’origine disposent de sources publiées par leurs auteurs ; l’outil vérifie les octets et SHA avant de les installer :
```powershell
.\.venv\Scripts\python.exe -B fetch_public_models.py
```
**Cette commande ne peut pas récupérer le checkpoint final entraîné localement.** Son absence reste une erreur bloquante. Ne pas le remplacer silencieusement par un autre modèle. Sa distribution distante reste à organiser après clarification des conditions de redistribution. En attendant, un transfert local autorisé doit le placer exactement dans :
`runs/segment/training_foodseg/runs/foodseg103_finetune_20epochs/weights/best.pt`.

Le script peut lister les fichiers sans télécharger : `python fetch_public_models.py --list`. Vérification finale :
```powershell
.\.venv\Scripts\python.exe -B verify_model_files.py
```
Un pointeur LFS ou fichier incomplet ne passe pas la vérification. GitHub bloque les fichiers Git ordinaires de plus de100Mio ; le ViT fait327,67Mio. LFS est installé mais son quota/récupération par le collègue n’a pas été confirmé. Aucun poids ou pointeur LFS n’a été indexé. Sources/licences et incertitudes : THIRD_PARTY_NOTICES.md.

## 4. Gemini, facultatif pour l’analyse photo
La clé reste dans l’environnement du PowerShell lançant le serveur. Aucun .env réel n’est livré et .env.example n’est pas chargé automatiquement.
```powershell
$secureGeminiKey = Read-Host "Clé Gemini" -AsSecureString
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', $secureGeminiKey).Password
$env:GEMINI_MODEL = 'gemini-flash-latest'
```
Ne jamais afficher cette variable, l’ajouter à Git ou la coller dans une capture. Le serveur lit le modèle configuré, conserve la validation HTTPS, les délais10/90s et120s côté navigateur, les sessions et le rendu Markdown limité. Sans clé, l’analyse nutritionnelle reste disponible ; le conseiller signale une configuration manquante.

## 5. Lancer le module
Depuis SmartNutriFit_FoodSeg/ :
```powershell
.\.venv\Scripts\python.exe -B analyse_nutrition.py --port 8768 --photo-workflow --device cuda:0 --demo-chicken-only --demo-salmon-only --model "runs/segment/training_foodseg/runs/foodseg103_finetune_20epochs/weights/best.pt"
```
Pour CPU, remplacer --device cuda:0 par --device cpu. Pour un autre port, modifier8768. Ne pas créer deux serveurs sur le même port. Le lanceur alternatif `start_nutrition.ps1 -Device cpu` ou `-Device cuda:0` utilise le même backend. `start_gemini_chat.py` reste disponible ; sa configuration Gemini doit être présente et son option --restart n’arrête que ce projet après contrôle du port.

Les modes de démonstration supposent poulet pour chicken duck et saumon pour fish. Les omettre pour conserver le comportement prudent. Ils ne distinguent pas les espèces grâce au modèle.

Ouvrir http://127.0.0.1:8768/photo . Importer un JPEG/PNG, lancer l’analyse, vérifier les contours, les surfaces en pixels, poids estimés, valeurs Ciqual et avertissements. FoodCNN prédit un total estimatif ; sa répartition par surface n’est pas une mesure réelle. Bilan complet signifie calculable, pas précision prouvée.

## 6. Corrections permanentes
Importer une photo, cocher une fausse détection dans « Corrections facultatives et ArUco », puis cliquer sur Enregistrer les corrections. Réimporter les mêmes octets, puis recommencer après Ctrl+C et redémarrage. Le message Corrections enregistrées appliquées doit apparaître. Les contours, portions, nutrition et contexte chatbot doivent exclure la détection ; le fichier predictions.json initial demeure inchangé.

Stockage créé à la demande : results/manual_detection_corrections/<sha256>.json, avec historique. Correspondance classe/masque/boîte/surface/centroïde et abstention si ambiguë. Une autre photo ne reçoit pas ces corrections. Les corrections réelles du poste d’origine sont conservées localement et exclues du Git public. Leur transfert privé, si souhaité, est facultatif ; le module peut démarrer avec un registre vide.

## 7. Tests
Sans modèles ni API réelle, après installation des dépendances :
```powershell
.\.venv\Scripts\python.exe -B -m unittest test_chatbot test_detection_corrections test_detection_corrections_persistence test_photo_nutrition.WeightTests test_photo_nutrition.ReliabilityTests test_trained_postprocessing test_service_context test_weight_validation
node test_chatbot_browser.cjs
node test_chatbot_markdown.cjs
```
Node est uniquement requis pour les tests frontend, pas pour le serveur. Le rejeu d’une vraie photo archivée est facultatif et explicitement ignoré si ses ressources locales non publiées sont absentes. Les tests synthétiques de disque/nouveau workflow et de géométrie restent actifs. Le test historique d’intégration CUDA est distinct et dépend de ressources locales ; une réussite unitaire ne garantit pas sa réussite.

Test réel du chatbot : après une analyse, demander l’explication du repas, puis poser plusieurs questions. Vérifier que les valeurs suivent les corrections. Les tests automatisés utilisent un fournisseur simulé et ne valident pas votre clé Google.

## 8. Dépannage
- Connexion refusée : vérifier le terminal et le port, relancer sans doublon.
- Modèle absent : installer le bon fichier et vérifier taille/SHA, pas un fichier de même nom arbitraire.
- Fiche Ciqual manquante : bilan incomplet explicite ; ne pas inventer de référence.
- CUDA indisponible : vérifier le pilote ou choisir explicitement cpu.
- Bouton absent : vérifier le journal persistent-corrections-v2 et actualiser les assets ; réimporter une photo si l’ancienne analyse n’a pas de hash d’import.
- Correction non reconnue : identité du fichier, masque et classe peuvent avoir changé ; vérifier avant de confirmer à nouveau.
- Gemini : variables dans le même terminal, modèle accessible, erreurs HTTP/quota/TLS distinctes ; ne jamais désactiver la vérification HTTPS.
- Redémarrage : les conversations ne sont pas persistées durablement par défaut, les exclusions YOLO le sont.

## 9. Blocages avant publication
Les valeurs sensibles déjà suivies dans BACKEND doivent être traitées avec leurs auteurs : rotation/révocation si utilisées, variables d’environnement, revue de l’historique. Retirer une valeur du dernier fichier ne l’efface pas des commits précédents. Aucun historique partagé ne doit être réécrit automatiquement et aucun push forcé n’est autorisé.

Le checkpoint final doit aussi avoir un canal de récupération et des conditions de redistribution clarifiées. Tant que ces deux points ne sont pas traités, cette préparation locale ne constitue pas une livraison GitHub complète.
