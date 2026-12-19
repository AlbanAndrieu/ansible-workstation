# Conception — Capacité et nettoyage non destructif

## Contexte et décision

Migration stockage et timer réinstallé ; sort des caches gvm/nvm et mesure avant/après restent ouverts.

Réutiliser audits et timer existants ; aucun prune volume, effacement ou suppression de cache sans plan/revue.

## Réception et retour arrière

Réutiliser les scripts, contrats et gates natifs. Preuve au SHA exact, UTC, environnement, périmètre et résultat attendu/réel. Aucun apply, activation, changement de droits, rotation de secret, scan connecté ou dépense supplémentaire implicite. Ne pas clôturer sur le seul merge ; conserver NOT_RUN et blocages. Tout changement réel suit le runbook revu, l'autorisation opérateur et le rollback.
