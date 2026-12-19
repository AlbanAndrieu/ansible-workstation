# Conception — Secure Boot, NVIDIA et récupération LUKS

## Contexte et décision

TPM2 présent, signatures vérifiées, Secure Boot/MOK non reçus.

Procédure console existante, accès secours et récupération LUKS avant liaison TPM. Aucun changement firmware ou YubiKey sans opérateur.

## Réception et retour arrière

Réutiliser les scripts, contrats et gates natifs. Preuve au SHA exact, UTC, environnement, périmètre et résultat attendu/réel. Aucun apply, activation, changement de droits, rotation de secret, scan connecté ou dépense supplémentaire implicite. Ne pas clôturer sur le seul merge ; conserver NOT_RUN et blocages. Tout changement réel suit le runbook revu, l'autorisation opérateur et le rollback.
