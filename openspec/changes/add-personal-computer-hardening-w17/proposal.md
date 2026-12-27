# Proposition — W17 : durcissement de la workstation selon Digital Defense

## Why

Le poste Ubuntu dispose déjà de protections substantielles, mais les 35 contrôles de la [checklist Personal Computers](https://checklist.albandrieu.com/checklist/personal-computers/) ne sont pas tous reliés à des preuves, tâches ou décisions. Les sauvegardes du NAS, le firmware et les supports USB justifient un delta ciblé. Le poste héberge aussi des outils DevSecOps/IA et des données confidentielles : conserver les usages légitimes et la récupération.

## What Changes

- Réconcilier la [roadmap](../../../docs/roadmap-workstation.md) et la [matrice PC-01 à PC-35](../../../docs/personal-computers-security-review.md) ; distinguer historique, code, partiel, inconnu, manuel et hors périmètre.
- Ajouter uniquement les contrôles absents : USBGuard/automount, sas CIRCLean maintenu ou équivalent matériel avec conversion documentaire, revue firmware/chiffrement des volumes, couverture NAS, confidentialité applicative et leurres ; réutiliser inventaire, audit-drift, devsec, Wazuh et scanners existants.
- W02 reste le chantier P0 de récupération Restic ; W05 reste P1 pour Secure Boot, NVIDIA et TPM/LUKS. W17 ajoute les deltas de couverture, pas une seconde implémentation W02/W04/W05/W15/W16. W03/W13 gardent les décisions de risque déjà acceptées.
- Définir les profils de paquets candidats, provenance, coût CPU/RAM/disque, non-régression et rollback ; aucune activation implicite ni installation sur l'hôte distant.

## Capabilities

### New Capabilities

- `personal-computer-hardening` : couverture traçable des contrôles de la checklist, diagnostic de lacunes et migration de protections spécifiques, sans duplication des lots existants.

### Modified Capabilities

Aucune modification de service ou de spec canonique reçue. Réceptions référencées : `receive-independent-backup-w02`, `receive-network-crypto-w04`, `receive-secure-boot-w05`, `complete-isolated-deception-lab`.

## Impact

Priorité W17 P1 (audit des 35 contrôles et delta USB/boot), avec delta de sauvegarde P0 coordonné avec W02 ; options privacy/leurres P2. L'ordre des autres Wxx reste inchangé. Le NAS et son chiffrement/ACL/réplication relèvent de nabla-compose ; YubiKey/PAM de nabla-yubikey ; aucun changement de secrets, de firmware, de politique USB/OS ou de données dans cette livraison. Recettes runtime NOT_RUN ; préparation hors ligne possible.
