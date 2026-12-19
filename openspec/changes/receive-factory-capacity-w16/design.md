# Conception — Capacité et isolement des workers Talos

## Contexte et décision

Préflight W16 codé ; IOMMU/passthrough, capacité GPU et reprise non reçues.

Ubuntu/libvirt côté Workstation, Helm/VM côté Compose, OpenClaw admission ; W15 distinct, aucun scheduler autonome.

## Réception et retour arrière

Réutiliser les scripts, contrats et gates natifs. Preuve au SHA exact, UTC, environnement, périmètre et résultat attendu/réel. Aucun apply, activation, changement de droits, rotation de secret, scan connecté ou dépense supplémentaire implicite. Ne pas clôturer sur le seul merge ; conserver NOT_RUN et blocages. Tout changement réel suit le runbook revu, l'autorisation opérateur et le rollback.
