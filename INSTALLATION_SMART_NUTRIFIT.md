# Installer Smart NutriFit depuis GitHub et Hugging Face

Le code est sur la branche Detection_Repas. Les quatre modèles sont sur le dépôt **privé** https://huggingface.co/AmineCh11/SmartNutriFit-Models . Aucun poids ou token n'est stocké dans GitHub. Les téléchargements sont épinglés à un commit et vérifiés par taille et SHA-256, sans remplacement silencieux d'un modèle différent.

## 1. Accès autorisé aux modèles privés
Le compte du propriétaire AmineCh11 a été vérifié. L'accès du collègue reste à organiser : son seul compte Hugging Face, même connecté, ne donne pas accès à ce dépôt personnel privé. Une erreur 404 peut signifier un accès non autorisé, pas une absence du dépôt.

Solution immédiate conservant ce dépôt : le propriétaire crée manuellement un **nouveau token fine-grained dédié**, nommé par exemple smartnutrifit-collegue-read, limité à la lecture des contenus de **AmineCh11/SmartNutriFit-Models uniquement**, sans écriture ni permission d'autres dépôts. Le transmettre au seul collègue par un canal privé sécurisé, jamais dans Git, cette conversation, un script, un journal ou une capture. C'est une clé d'accès limitée et révocable, pas le token Write personnel utilisé pour publier. Révoquer ce token lorsqu'il n'est plus nécessaire. Le collègue le saisit lui-même dans l'invite sécurisée ci-dessous. Aucun token n'a été créé ou transmis automatiquement.

Autre option à organiser ultérieurement : héberger le dépôt au sein d'une organisation et autoriser le compte du collègue en lecture, puis utiliser son propre token. Le partage externe avancé dépend des fonctionnalités de l'organisation. Aucun transfert de dépôt ni changement de visibilité n'est effectué ici.

Références : https://huggingface.co/docs/hub/security-tokens et https://huggingface.co/docs/hub/repositories-settings . Ne pas confondre dépôt privé et modèle public gated.

## 2. Récupérer le code et installer
Windows, Python 3.12, disque disponible pour PyTorch et les modèles (environ 426 Mio pour les poids, davantage avec le cache). Utiliser un chemin court pour éviter les limites Windows.
```powershell
git clone --branch Detection_Repas --single-branch https://github.com/Yazidmsitta/NutriFit-.git C:\dev\NutriFit-
Set-Location C:\dev\NutriFit-\SmartNutriFit_FoodSeg
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python.exe -m pip install -r requirements-runtime.txt
```
Pour CPU, remplacer l'index cu128 par cpu dans la commande PyTorch. Ne pas installer les deux variantes. Un pilote NVIDIA compatible est nécessaire pour CUDA ; pip ne l'installe pas.

## 3. Connexion et téléchargement
Utiliser Python pour éviter le blocage éventuel de hf.exe par Windows. Le token n'est pas passé dans la ligne de commande :
```powershell
.\.venv\Scripts\python.exe -c "from huggingface_hub import login; login(add_to_git_credential=False)"
.\.venv\Scripts\python.exe -B download_models.py
.\.venv\Scripts\python.exe -B verify_model_files.py
```
Le token est conservé dans le cache utilisateur Hugging Face, hors du projet. HF_TOKEN peut aussi être fourni par un gestionnaire de secrets dans l'environnement ; ne jamais l'afficher. Aucun .env n'est chargé automatiquement.

Le téléchargeur utilise MODEL_MANIFEST.json et le commit Hugging Face fixé. Il télécharge également model_licenses_sources/SmartNutriFit_Sources_Licences.zip avec vérification SHA-256 : conserver cette archive de licences et sources avec les modèles. Il installe les quatre modèles à leurs chemins précis, y compris FoodCNN-main qui est frère de SmartNutriFit_FoodSeg. Les fichiers déjà valides sont conservés sans réseau ; les fichiers existants différents sont préservés et signalés. Relancer après interruption réutilise le cache Hugging Face. Les fichiers temporaires incomplets ne sont pas considérés comme des modèles installés.

L'ancien checkpoint YOLO 44 époques est facultatif ; OPTIONAL MISSING n'est pas une erreur. Le YOLO original reste requis par la vérification de taxonomie. `download_models.py --check` vérifie sans réseau. `--cache-dir` permet de choisir un cache distinct. `--root` désigne la racine du dépôt, contenant les deux dossiers frères.

## 4. Lancer l'application
```powershell
.\.venv\Scripts\python.exe -B analyse_nutrition.py --port 8768 --photo-workflow --device cuda:0 --demo-chicken-only --demo-salmon-only
```
Ouvrir http://127.0.0.1:8768/photo . Importer une image et analyser. Pour CPU, utiliser --device cpu. Ne pas démarrer un doublon si le port est occupé. Les modes de démonstration interprètent chicken duck comme poulet et fish comme saumon ; les omettre pour le comportement prudent, ils ne prouvent pas une distinction d'espèces par YOLO.

Le module conserve YOLO, ViT, FoodCNN, Ciqual, les surfaces en pixels, les corrections et ArUco facultatif. Aucun endpoint JSON destiné au frontend commun n'est prétendu. BACKEND et frontEnd ne sont pas modifiés. Les grammes et la répartition par surfaces sont expérimentaux, pas des mesures ; un sous-total incomplet n'est pas un total exact.

## 5. Gemini facultatif
L'analyse photo fonctionne sans Gemini. Pour activer le conseiller dans le même PowerShell avant de lancer le serveur :
```powershell
$secureGeminiKey = Read-Host "Votre clé Gemini" -AsSecureString
$env:GEMINI_API_KEY = [System.Net.NetworkCredential]::new('', $secureGeminiKey).Password
$env:GEMINI_MODEL = 'gemini-flash-latest'
```
Ne pas afficher ces variables, ne pas les committer. Les tests Gemini utilisent des réponses simulées ; aucun appel réel n'est nécessaire à l'installation. La conversation est liée au repas et les corrections actualisent le contexte.

## 6. Corrections et tests
Sur la page des résultats : ouvrir les corrections facultatives, ignorer une fausse détection puis Enregistrer les corrections. Réimporter exactement les mêmes octets, également après redémarrage : le message Corrections enregistrées appliquées doit apparaître. Les corrections sont dans results/manual_detection_corrections ; les anciennes corrections privées ne sont pas livrées.
```powershell
.\.venv\Scripts\python.exe -B -m unittest test_download_models test_chatbot test_detection_corrections test_detection_corrections_persistence test_gemini_startup test_portion_conflicts test_photo_nutrition.WeightTests test_photo_nutrition.ReliabilityTests test_trained_postprocessing test_service_context test_weight_validation
node test_chatbot_browser.cjs
node test_chatbot_markdown.cjs
```
Node est requis seulement pour les tests JavaScript. Le test d'archives privées est ignoré si ses ressources ne sont pas présentes. Aucun entraînement n'est lancé.

## 7. Dépannage et licences
401/403/404 Hugging Face : vérifier le token et son accès explicite à ce dépôt privé. Ne pas partager un token global Write. Réseau/TLS : conserver la vérification HTTPS, vérifier connexion/proxy et relancer ; ne pas désactiver les protections Windows. SHA différent : fichier préservé, vérifier sa provenance avant tout remplacement manuel. ERR_CONNECTION_REFUSED : lancer le serveur, vérifier le port et consulter son terminal. CUDA indisponible : contrôler le pilote ou utiliser CPU.

FoodCNN MIT, ViT Apache-2.0 déclarée ; notices YOLO Apache amont et obligations AGPL applicables conservées, avec autorisation des seules contributions originales couvertes. Lire THIRD_PARTY_NOTICES.md et YOLO_LICENSE_SCOPE.md. Licences et sources correspondantes accompagnent les modèles dans le dépôt privé. Aucun droit n'est attribué aux contributions indépendantes des collègues.
