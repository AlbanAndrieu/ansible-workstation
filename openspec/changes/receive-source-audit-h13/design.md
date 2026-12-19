# Conception — Audit SARIF source-only sur workstation

## Contexte et décision

Contrat Compose canonique et garde de confidentialité préparés ; recettes scanner et export non reçues.

Clones Git jetables de code autorisé, binaire/corpus épinglés ; pas de scan HOME, OS, secrets, carte, ni sudo. Pas de deuxième collecteur.

## Réception et retour arrière

Réutiliser les scripts, contrats et gates natifs. Preuve au SHA exact, UTC, environnement, périmètre et résultat attendu/réel. Aucun apply, activation, changement de droits, rotation de secret, scan connecté ou dépense supplémentaire implicite. Ne pas clôturer sur le seul merge ; conserver NOT_RUN et blocages. Tout changement réel suit le runbook revu, l'autorisation opérateur et le rollback.
