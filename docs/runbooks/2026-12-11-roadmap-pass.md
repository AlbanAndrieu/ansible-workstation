# Passe de roadmap du 11/12/2026

Items mis de côté par `pass-triage` (moteur commun nabla-openclaw, mode local) : la passe
suivante prend l'item ouvert suivant de [la roadmap](../roadmap-workstation.md). Une ligne
`RUNTIME` attend une opération réelle, une ligne `DÉCISION` un arbitrage du propriétaire.

| item | classe | blocage | réception |
| --- | --- | --- | --- |
| W02 | DÉCISION | Restauration isolée réussie le 22/11 ; reste la copie hors site et une clé de récupération indépendantes de la workstation et de TrueNAS. Le fournisseur (Azure Blob Cool, B2 ou S3) et le budget ne sont pas choisis ; `restic copy` tourne depuis TrueNAS, donc dans nabla-compose, pas dans ce dépôt ([évaluation Restic](../restic-evaluation.md#décisions-à-prendre-par-lopérateur)) | choix du fournisseur et du budget par le propriétaire, puis `restic copy` et `restic check` sur la copie hors site |
| W05 | RUNTIME | Procédure console prête le 26/11 ([sécurité](../security-workstation.md#secure-boot--procédure-préparée-w05)) : enrôlement de la MOK NVIDIA et activation de Secure Boot au firmware, avec redémarrage et mot de passe MOK saisis à la console ; binding TPM/LUKS après étude de la récupération | opérateur à la console, puis `mise run audit-drift` (boot) et GPU fonctionnel |
| W16 | RUNTIME | Préflight et tests hermétiques prêts ; les workers OpenHands tournent sur Talos (nabla-compose H11) : IOMMU/passthrough GPU, device plugin et réseau filtré ne se prouvent qu'en exécution | recette H11/SF-05 côté nabla-compose, puis préflight W16 rejoué |
| W10 | DÉCISION | Inventaire CODED + TESTED le 11/12 (`mise run audit-user-startup`) ; reste à retirer 4 liens d'activation cassés et à trier les 6 autostarts actifs, ce qui touche la session du propriétaire | choix du propriétaire, puis `mise run audit-user-startup` sans avertissement |
| W11 | DÉCISION | Relevé du 11/12 fait, contrôle `cleanup_timer` ajouté ; restent la réinstallation du timer (modification systemd), l'âge des images Docker (`DOCKER_UNUSED_IMAGE_DAYS`) et le sort de `~/.gvm`/`~/.nvm` (15 Go) | `mise run cleanup-timer-install` par le propriétaire, puis `mise run audit-drift` sans WARN `cleanup_timer` |
