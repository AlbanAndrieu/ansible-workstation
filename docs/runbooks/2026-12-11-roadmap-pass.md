# Passe de roadmap du 11/12/2026

Items mis de côté par `pass-triage` (moteur commun nabla-openclaw, mode local) : la passe
suivante prend l'item ouvert suivant de [la roadmap](../roadmap-workstation.md). Une ligne
`RUNTIME` attend une opération réelle, une ligne `DÉCISION` un arbitrage du propriétaire.

| item | classe | blocage | réception |
| --- | --- | --- | --- |
| W02 | DÉCISION | Restauration isolée réussie le 22/11 ; reste la copie hors site et une clé de récupération indépendantes de la workstation et de TrueNAS. Le fournisseur (Azure Blob Cool, B2 ou S3) et le budget ne sont pas choisis ; `restic copy` tourne depuis TrueNAS, donc dans nabla-compose, pas dans ce dépôt ([évaluation Restic](../restic-evaluation.md#décisions-à-prendre-par-lopérateur)) | choix du fournisseur et du budget par le propriétaire, puis `restic copy` et `restic check` sur la copie hors site |
