# Validation locale des ingrédients

## Ouvrir l'interface

Depuis le dossier `SmartNutriFit_FoodSeg/` :

```powershell
.\.venv\Scripts\python.exe -B validate_ingredients.py
```

Ouvrir http://127.0.0.1:8765 dans le navigateur. Serveur local uniquement ; Ctrl+C dans le terminal pour l'arrêter. Aucun GPU, modèle ou paquet supplémentaire nécessaire. Le serveur est déjà lancé à la fin de cette intervention.

Choisir test1, test2, test3 ou test4, puis « Ouvrir / réinitialiser ». Cette action recharge les prédictions originales et abandonne les décisions non enregistrées de ce repas. Toute décision reste en mémoire jusqu'à l'enregistrement ; fermer le serveur perd les décisions non sauvegardées. L'interface n'importe pas encore un ancien export validé pour le rééditer.

Pour chaque région :

- Confirmer : accepter le nom actuellement enregistré pour cette région. Un nom saisi dans le champ doit être appliqué avec Modifier, pas Confirmer.
- Modifier : saisir le nouveau nom, éventuellement une note, puis cliquer Modifier. Par exemple, au test3, remplacer cucumber par avocado. Le nom original cucumber reste conservé.
- Supprimer : exclure la région de la liste validée, tout en gardant son historique et la prédiction d'origine. Confirmer ou Modifier peut rétablir une région supprimée.
- Ajouter : saisir un aliment absent dans le champ en bas, puis Ajouter sans masque. Aucun score ou masque n'est inventé pour un ajout.

Toutes les régions doivent recevoir une décision avant « Enregistrer la validation ». Chaque clic d'enregistrement crée un nouveau fichier validated_<identifiant>.json sous results/ingredient_validation/testN/. Aucun export existant ni JSON de reconnaissance n'est écrasé. Le chemin sauvegardé s'affiche dans l'interface. Des révisions empêchent une ancienne fenêtre d'appliquer des décisions à une version plus récente ; en cas de conflit, rouvrir le repas (cela réinitialise les décisions).

Le serveur expose les quatre dossiers de results/pipeline_v1 par défaut. Pour un autre lot :

```powershell
.\.venv\Scripts\python.exe -B validate_ingredients.py --predictions-root "results\autre_lot" --output "results\autres_validations" --port 8766
```

Chaque sous-dossier du lot doit contenir predictions.json et annotated.png du pipeline. Interface mono-utilisateur locale, décisions partagées entre fenêtres ; pas d'authentification ou de stockage de session permanent. Ne pas exposer ce serveur à Internet.

## Module pour l'application future

smartnutrifit/validation.py n'a aucune dépendance externe ni serveur intégré. Il fournit :

```python
from smartnutrifit.validation import load_review, apply_action, save_review
review = load_review('results/pipeline_v1/test3/predictions.json')
# Trouver l'ID via review['ingredients'] ; ne pas supposer un ordre fixe.
row = next(x for x in review['ingredients'] if x['original_name'] == 'cucumber')
review = apply_action(review, 'modify', row['id'], name='avocado', note='Correction visuelle')
# Confirmer/modifier/supprimer toutes les autres régions avant sauvegarde.
# path = save_review(review, 'results/mes_validations')
```

Les actions renvoient une copie et ne mutent pas leur entrée. Le JSON contient source_prediction et son SHA256, image, hypothèse de plat originale, ingredients avec original_name/corrected_name/decision, original_prediction complète (score, classe, boîte et segmentation), history horodaté, puis validated_ingredients sans les suppressions. Les régions supprimées restent dans ingredients. Le masque conserve son chemin relatif au dossier du JSON source, indiqué par source_prediction ; segmentation_source précise que la géométrie vient de cette prédiction originale. Aucun masque n'est déplacé ou réécrit. Un ajout manuel a original_name et original_prediction à null et segmentation_source à null. L'export est refusé si le JSON source a changé ou si des régions sont encore pending.

L'état validated signifie « décisions complètes de la session », pas une garantie de justesse ni une validation de la segmentation. Le plat ViT reste non validé ; corriger les ingrédients ne change pas son hypothèse. Les identifiants de région et d'ajout sont distincts des classes des réseaux : un nom corrigé peut être hors vocabulaire. Aucun lien nutritionnel, quantité, score corrigé ou nouvelle classe de modèle n'est inventé.

## Tests réellement exécutés

```powershell
.\.venv\Scripts\python.exe -B test_ingredient_validation.py
```

Ce test d'intégration nécessite le serveur actif au port 8765. Il opère sur les sessions en mémoire : le lancer uniquement hors d'une session de correction en cours. Il crée des exports d'exemple avec une note explicite TEST AUTOMATISE, pas une approbation de l'utilisateur. Aucun résultat de reconnaissance n'est modifié.

Résultats : 4/4 repas testés via HTTP ; blocage de sauvegarde tant qu'une région reste pending ; actions confirmer/supprimer/ajouter testées sur chaque repas ; correction cucumber → avocado testée sur test3 ; ajout sans segmentation et suppression de cet ajout vérifiés ; sorties JSON relues ; ingrédients supprimés absents de validated_ingredients et conservés dans l'historique ; SHA256 de chaque prédiction d'origine inchangé. HTML et image annotée servis correctement. Vérification HTTP réelle, sans prétendre à une interaction graphique dans un navigateur.

Exports de démonstration et récapitulatif : results/ingredient_validation/integration_checks.json. Chaque ligne indique le chemin d'un exemple. Ces exemples incluent des confirmations techniques de noms parfois incorrects : ce ne sont pas des repas approuvés et ils ne doivent pas alimenter de calcul nutritionnel.

## Limites

La correction porte uniquement sur les noms et l'inclusion/exclusion. Si cucumber devient avocado, le masque de concombre original reste identique et peut être incomplet ou faux : son volume ou sa surface ne sont pas validés par cette correction. Un ingrédient ajouté n'a aucune localisation. La vue affiche les annotations originales, et non une image relabellisée après chaque action. Les limites connues de reconnaissance persistent jusqu'à examen humain. Aucun calcul de grammes ou calories n'a été commencé, aucun modèle ni pipeline de reconnaissance modifié, aucune installation.
