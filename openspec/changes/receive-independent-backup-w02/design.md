# Conception — PRA Restic indépendant

## Contexte et décision

Restauration isolée locale réussie le 22/11 ; copie hors site et récupération indépendante encore en décision.

Restic existant, choix stockage objet par propriétaire ; aucune copie de données ou de clé hors périmètre sans accord.

## Réception et retour arrière

Réutiliser les scripts, contrats et gates natifs. Preuve au SHA exact, UTC, environnement, périmètre et résultat attendu/réel. Aucun apply, activation, changement de droits, rotation de secret, scan connecté ou dépense supplémentaire implicite. Ne pas clôturer sur le seul merge ; conserver NOT_RUN et blocages. Tout changement réel suit le runbook revu, l'autorisation opérateur et le rollback.
