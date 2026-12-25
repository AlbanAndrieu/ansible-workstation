# Conception — Capacité et isolement des workers Talos

## Contexte et décision

Préflight W16 codé ; IOMMU/passthrough, capacité GPU et reprise non reçues.

Ubuntu/libvirt côté Workstation, Helm/VM côté Compose, OpenClaw admission ; W15 distinct, aucun scheduler autonome.

## Réception et retour arrière

Réutiliser les scripts, contrats et gates natifs. Preuve au SHA exact, UTC, environnement, périmètre et résultat attendu/réel. Aucun apply, activation, changement de droits, rotation de secret, scan connecté ou dépense supplémentaire implicite. Ne pas clôturer sur le seul merge ; conserver NOT_RUN et blocages. Tout changement réel suit le runbook revu, l'autorisation opérateur et le rollback.

## Déclinaison PT-01/R2 — contrat consommateur

W16 reçoit l'exécution OpenHands CPU et la séparation des ressources hôte pour PT-01/R2 ; W12 et la parité locale déjà reçue le 11/12 restent historiques, pas de second moteur. Le worker CPU Talos existant consomme les modèles via LiteLLM ; aucun passthrough GPU, agrandissement VM ni nouvelle VM/cron implicite (inventaire W16 du 24/12). Exposer les faits de capacité/isolement uniquement, garder `mise run test-offline` et `mise run quality` côté projet, `mise run check-worker-isolation` pour la réception autorisée ; mode hors ligne hermétique sans sudo/SSH. Aucune commande hôte, USB/YubiKey, gpg-agent, socket Docker, accès HOME, réseau admin, secret ou apply dans les passes. Manque de capacité, accès ou isolement = NOT_RUN/BLOCKED sans modèle de secours ; conserver Ollama sur l'hôte et l'unique scheduler H11/OpenClaw.

Le [contrat canonique](https://github.com/AlbanAndrieu/nabla-openclaw/blob/master/openspec/changes/complete-factory-pass-triage/design.md) définit les files maintenance/livraison, les routes et reçus. Parité sur fixtures avant intégration du protocole ; les tâches dépendantes restent en attente jusqu'au contrat commun revu. Sans accès, aucun SSH, aucune demande à l'opérateur et aucune fermeture de recette. Ne retirer les chemins natifs qu'après preuve PT-01.
