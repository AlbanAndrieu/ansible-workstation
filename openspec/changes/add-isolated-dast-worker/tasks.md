# Tâches — DAST-02

## 1. Préparation

- [ ] Réconcilier les tâches existantes H13/H04/AISEC/W15 applicables sans rejouer les acquis.
- [ ] Inventorier GPU/VRAM réellement disponibles; qualifier le worker W15, limiter CPU/RAM/GPU et durée; isolation réseau et système, aucun socket Docker principal, aucun montage privé; arrêt et nettoyage vérifiés.
- [ ] Valider les contrats hors ligne et les tests négatifs.

## 2. Réception

- [ ] Vérifier les prérequis inter-dépôts et obtenir l'autorisation opérateur avant toute exécution connectée.
- [ ] Produire les preuves datées et vérifier le rollback.

État runtime : NOT_RUN.

## 3. Contrat de préflight W15 / DAST-02

- [ ] Inventorier via les outils existants le GPU, la VRAM libre, la RAM, le runtime et les versions; ne pas supposer le modèle de carte.
- [x] Coder un reçu de capacité CPU/RAM versionné réutilisant l'inventaire W16, sans identifiants matériels ni accès runtime; état SCAN_NOT_AUTHORIZED. Alias distant pentest : GPU non requis.
- [ ] Produire un résultat JSON versionné avec état, horodatage UTC, SHA, capacité disponible et motifs de refus; aucune clé ni donnée privée.
- [x] Tester hors ligne capacité CPU/RAM inconnue ou insuffisante, paramètres invalides et GPU absent (alias distant), sans autorisation de scan.
- [ ] Tester hors ligne les cas GPU absent, capacité insuffisante, configuration invalide et autorisation absente; aucun lancement de scanner dans ces tests.
- [ ] Vérifier que le worker ne dispose ni du socket Docker hôte, ni de montages privés, ni d'accès aux réseaux non autorisés; échec fermé.
- [ ] Vérifier arrêt, expiration du budget de durée et nettoyage des ressources éphémères sur fixtures locales après autorisation.
- [ ] Réutiliser le préflight AISEC existant et transmettre le contrat à FastAPI; ne pas installer un second orchestrateur.

Réception connectée : NOT_RUN. Aucun changement de configuration Ansible dans ce lot.
