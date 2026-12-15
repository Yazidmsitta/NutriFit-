# Modèles, dépendances et notices de licence

## Portée de la publication

Ce dépôt distribue le code d'intégration, les configurations et les résultats agrégés. Il ne distribue aucun checkpoint dans GitHub : les poids, notices et sources sont sur Hugging Face public. Aucun dataset, photo personnelle ou annotation privée n'est publié. Aucun texte ci-dessous n'accorde de droits supplémentaires sur des poids. Le backend des collaborateurs et ses licences ne sont pas modifiés.

## FoodCNN — MIT

Source : https://github.com/FoodCNN/FoodCNN. Auteurs : Ayoub Agouzoul, Georgy Salakhutdinov et Georgii Kuznetsov, 2025. Le texte MIT et les copyrights sont conservés dans ../FoodCNN-main/LICENSE. Conserver ces éléments avec toute copie substantielle. Les scripts historiques ont seulement reçu des nettoyages d'espaces finaux, sans changement de l'AST. Le checkpoint local a la même empreinte de blob Git que le fichier publié par les auteurs ; il n'est pas redistribué ici.

## ViT Food-101 — Apache-2.0 déclarée par la source

Source : https://huggingface.co/nateraw/food/tree/8991abd49ea01ebf502aeda51d4f12a59c603e01. Le manifeste conserve la révision et les empreintes exactes. Le texte complet est inclus dans licenses/APACHE-2.0.txt. Conserver les copyrights, attributions et éventuels NOTICE amont, et signaler toute modification si une copie autorisée est redistribuée. Aucun poids ViT n'est publié ici et aucun droit sur les images Food-101 n'est supposé transféré.

## YOLO FoodSeg103 et Ultralytics — incertitude sur les poids

Source originale : https://huggingface.co/magnusdtd/yolov8-foodseg103/tree/cd5730d1f55638b304a9ec249931301e069d3f88. La fiche annonce Apache-2.0 ; les métadonnées des checkpoints original et entraîné indiquent AGPL-3.0. Les mentions AGPL sont automatiquement inscrites par Ultralytics et ne prouvent pas une double licence au choix. Les notices Apache amont et les obligations AGPL applicables sont conservées. Le titulaire autorise explicitement la remise sous AGPL-3.0 de ses seules contributions originales couvertes avec leurs sources, sans attribuer de licence aux contributions indépendantes des collègues. Voir YOLO_LICENSE_SCOPE.md. Les poids et sources correspondantes sont distribués séparément sur le dépôt public AmineCh11/SmartNutriFit-Models, sans suppression des droits amont.

Le code d'intégration utilise le paquet Ultralytics, sans copier ni distribuer ce paquet ici. Ses conditions AGPL-3.0/Enterprise restent applicables à son utilisation : https://www.ultralytics.com/license. Le texte de licence de la dépendance est conservé dans licenses/ULTRALYTICS-AGPL-3.0.txt. Exclure les poids ne supprime pas ces obligations. L'étendue des obligations au projet combiné doit être examinée selon l'intégration ; ce document ne relicencie pas les contributions des collaborateurs.

## Ciqual et datasets

Anses, Ciqual 2025 V1 : https://doi.org/10.57745/RDMHWY. Conserver les références, unités et conditions de la source. Les données sélectionnées et leurs références sont dans ciqual_nutrition.json. FoodSeg103 et Nutrition5k ne sont pas distribués ; les droits sur les datasets/images doivent être vérifiés séparément avant leur réutilisation ou redistribution.
