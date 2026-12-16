# Installer Smart NutriFit depuis GitHub et Hugging Face

Le code est sur la branche Detection_Repas. Les quatre modèles sont sur le dépôt **public** https://huggingface.co/AmineCh11/SmartNutriFit-Models . Aucun poids ou token n'est stocké dans GitHub. Les téléchargements sont épinglés à un commit et vérifiés par taille et SHA-256, sans remplacement silencieux d'un modèle différent.

## 1. Modèles publics, sans compte ni token
Les quatre checkpoints et leurs licences/sources sont publics : https://huggingface.co/AmineCh11/SmartNutriFit-Models . Aucun compte Hugging Face, login, invitation ou token n'est nécessaire. Le téléchargeur passe explicitement token=False et ne lit ni n'envoie les identifiants éventuellement présents sur le PC. Ne pas créer ni partager de token pour cette installation.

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

## 3. Télécharger et vérifier sans authentification
Depuis SmartNutriFit_FoodSeg :
```powershell
.\.venv\Scripts\python.exe -B download_models.py
.\.venv\Scripts\python.exe -B verify_model_files.py
```
Aucune commande de connexion Hugging Face et aucune variable HF_TOKEN ne sont nécessaires. Le script utilise MODEL_MANIFEST.json, une révision fixe et les SHA-256 attendus. Il récupère les quatre poids et model_licenses_sources/SmartNutriFit_Sources_Licences.zip ; conserver cette archive de licences/sources avec les modèles.

Les chemins exacts YOLO et ViT sont dans le module ; FoodCNN-main reste son dossier frère. Les fichiers déjà valides sont conservés sans réseau. Un fichier existant différent est préservé et signalé ; aucun remplacement silencieux. Relancer après interruption réutilise le cache. Les fichiers incomplets ne sont pas considérés comme installés.

Windows : cache court par défaut dans ~/.snf/hf et utilisation des chemins étendus Windows pour les dossiers profonds du Hub, sans activer le mode développeur ni désactiver une protection. Pour choisir un cache court :
```powershell
.\.venv\Scripts\python.exe -B download_models.py --cache-dir C:\dev\snf-cache
```
`--root` désigne la racine contenant les deux dossiers frères, `--check` vérifie hors ligne. L'ancien YOLO 44 époques est facultatif : OPTIONAL MISSING n'est pas une erreur. Le YOLO original reste requis pour la vérification de taxonomie.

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
401/403/404 Hugging Face : vérifier l’URL, la révision et la visibilité publique du dépôt ainsi que le réseau ; cette installation ne demande pas de token. Réseau/TLS : conserver la vérification HTTPS, vérifier connexion/proxy et relancer ; ne pas désactiver les protections Windows. SHA différent : fichier préservé, vérifier sa provenance avant tout remplacement manuel. ERR_CONNECTION_REFUSED : lancer le serveur, vérifier le port et consulter son terminal. CUDA indisponible : contrôler le pilote ou utiliser CPU.

FoodCNN MIT, ViT Apache-2.0 déclarée ; notices YOLO Apache amont et obligations AGPL applicables conservées, avec autorisation des seules contributions originales couvertes. Lire THIRD_PARTY_NOTICES.md et YOLO_LICENSE_SCOPE.md. Licences et sources correspondantes accompagnent les modèles dans le dépôt public. Aucun droit n'est attribué aux contributions indépendantes des collègues.
