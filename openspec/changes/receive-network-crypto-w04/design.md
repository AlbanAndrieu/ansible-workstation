# Conception — Exposition réseau et crypto SSH/PQC

## Contexte et décision

WAN scan reçu, miroir VXLAN déployé, refus second LAN/R7000 non reçus et OpenSnitch en journal seulement. Politiques SSH candidates codées.

Aucune mutation routeur, firewall, SSH masqué, PAM ou OpenSSL globale ; tests autorisés, maintien secours et FIDO2.

## Réception et retour arrière

Réutiliser les scripts, contrats et gates natifs. Preuve au SHA exact, UTC, environnement, périmètre et résultat attendu/réel. Aucun apply, activation, changement de droits, rotation de secret, scan connecté ou dépense supplémentaire implicite. Ne pas clôturer sur le seul merge ; conserver NOT_RUN et blocages. Tout changement réel suit le runbook revu, l'autorisation opérateur et le rollback.
