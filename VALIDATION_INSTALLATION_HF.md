# Historique : validation initiale de la livraison privée Smart NutriFit

**Historique conservé : le dépôt est désormais public. Les instructions actuelles et tests anonymes figurent dans INSTALLATION_SMART_NUTRIFIT.md et VALIDATION_INSTALLATION_PUBLIQUE.md.**

## Sources de livraison
- GitHub : https://github.com/Yazidmsitta/NutriFit-/tree/Detection_Repas
- Hugging Face privé : https://huggingface.co/AmineCh11/SmartNutriFit-Models
- Révision des modèles épinglée : 3dabc154c3ae55e3370cb5e2670381d9d18464cd
- Quatre checkpoints requis, 446071254 octets ; archive supplémentaire de licences et sources, 3987828 octets. Les empreintes figurent dans MODEL_MANIFEST.json.

## Tests réellement effectués
1. Authentification propriétaire AmineCh11 et visibilité privée vérifiées ; dépôt existant utilisé, aucun nouveau dépôt.
2. Publication des quatre poids, attributions, licences et sources correspondantes. Côté serveur, tailles et SHA-256 LFS des quatre poids et de l'archive vérifiés.
3. Clone réel de Detection_Repas depuis GitHub dans un nouveau dossier. Téléchargement des quatre checkpoints depuis Hugging Face dans un cache neuf ; aucun poids du projet original ou du dossier USB n'est utilisé pour ce test.
4. Installation indépendante : création d'un nouveau venv Python 3.12, installation effective de torch 2.11.0+cu128, torchvision 0.26.0+cu128 et requirements-runtime.txt. Les roues déjà présentes dans le cache pip ont pu être réutilisées ; les paquets ont bien été installés dans le nouvel environnement. pip check : aucun conflit.
5. Analyse réelle CUDA avec YOLO final (SHA 7ff216c3e48f079835749057f79e7c902e3b2d66e10c8512489bac0f646c6d2b), ViT et FoodCNN. Photo existante foodseg_73.png : classes brutes strawberry, bread, soup ; après correction explicite enregistrée, strawberry et bread. FoodCNN 283,98 g, sous-total calculé 478,08423 kcal. Aucune mesure réelle de poids ni métrique de précision ne sont prétendues. Somme des poids répartis conservée.
6. Correction persistante après création d'une nouvelle instance et réimportation des mêmes octets. Image de prévisualisation générée et sauvegarde JSON contrôlée.
7. Serveur HTTP de test isolé, port libre : GET /photo, POST image, GET résultat, GET aperçu YOLO et POST sauvegarde tous HTTP 200. Ressources JS/CSS du chatbot HTTP 200. Serveur de test arrêté ensuite ; applications principales non interrompues.
8. 109 tests Python : 108 réussis, 1 ignoré (archives privées absentes), 0 échec ; dont 9 tests synthétiques du téléchargement. Deux suites JavaScript réussies : conversations/délais et Markdown/XSS. Tests relancés avec l'environnement neuf.
9. Archive de sources/licences téléchargée depuis la révision finale et contrôlée par SHA-256. Deuxième passage : fichiers déjà vérifiés, aucun retéléchargement ; --check fonctionne hors ligne.
10. Aucun appel réel à Gemini. Configuration, contexte nutritionnel, historique, erreurs et délais testés avec réponses simulées. Une clé personnelle valide et son quota restent nécessaires au collègue.

## Accès privé : action restante du propriétaire
Le collègue n'a pas encore reçu d'accès ; son nom de compte n'est pas connu et la vérification avec son identité est impossible à ce stade. Un compte connecté seul ne suffit pas pour un dépôt personnel privé. Pour ce dépôt existant, créer manuellement un token fine-grained distinct limité à sa lecture, sans droit Write ni autre dépôt ; le transmettre par un canal privé sécurisé, jamais dans Git ni la conversation, puis le révoquer à la fin du besoin. Une organisation avec accès membre reste une autre solution à organiser séparément. Aucun token n'est créé ou communiqué automatiquement.

La livraison technique et le téléchargement ont été vérifiés avec le compte propriétaire autorisé ; ne pas prétendre qu'un collègue sans accès peut déjà télécharger.

## Portée et limites
Aucun checkpoint modifié, aucun entraînement, aucune annotation ou photo originale modifiée. Aucun fichier BACKEND/frontEnd changé ni indexé. Les secrets historiques des collaborateurs ne sont pas ajoutés à de nouveaux changements. Les notices des composants sont conservées ; l'autorisation AGPL porte sur les seules contributions originales couvertes. Pas d'API JSON d'intégration au frontend commun nouvellement développée. Les poids et l'allocation surfacique restent expérimentaux ; ces tests prouvent un parcours technique, pas une précision nutritionnelle générale.

Les avertissements Hugging Face sur l'absence de symlinks et hf_xet n'ont pas empêché le téléchargement HTTPS ; aucune protection Windows n'a été désactivée. La première publication a été refusée pour un license_link relatif dans la fiche modèle, corrigé en URL HTTPS complète ; la publication suivante a réussi.
