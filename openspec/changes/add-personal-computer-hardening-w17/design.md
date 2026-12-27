# Conception — W17 : secure-by-default, sans deuxième moteur

## Contexte et frontières

La [revue du 27/12](../../../docs/personal-computers-security-review.md) examine la source au SHA `388e1f02ef7f3ea2ed6ea0656b4149c4b9025880` et les preuves historiques. Ne pas prendre ses statuts pour de nouvelles observations. [Option A](../../../docs/workstation-ownership-option-a.md), AGENTS.md et priorités restent normatifs.

| Domaine | Autorité / réutilisation |
| --- | --- |
| OS et audit | ansible-workstation : `policies/home-desktop.yml`, `audit-workstation-inventory.py`, `audit-boot-integrity.py`, `audit-workstation-drift.py`, `harden-os.yml`, `security-scans.yml`; ne pas élargir les collectes existantes hors allowlist. |
| Boot et LUKS | W05 : MOK puis Secure Boot, validation GPU/sauvegarde, rollback. W17 : état firmware, GRUB et couverture du stockage ; aucune écriture UEFI/TPM par défaut. |
| Sauvegarde | W02 : repository Restic existant, copie indépendante S3, test de restauration et alertes ; W17 : écart de couverture des données directement NAS et chiffrement ZFS. Gestion datasets/ACL/replication/alertes côté nabla-compose. |
| USB et documents | Nouveau profil OS USBGuard/automount ; sas physique CIRCLean hors réseau, hors poste ; outil CDR maintenu (Dangerzone) si besoin. Aucun accès aux données de travail/IA. |
| Identités et secrets | nabla-yubikey : PAM/clé/escrow ; dotfiles : environnement utilisateur ; secrets et documents hors Git et runs agents. |
| Monitoring | Réutiliser Wazuh, Alloy, auditd, Prometheus/Zabbix, H04/CTEM ; limiter cardinalité/volume, pas de nouveau scheduler. |

## Flux et rapport

```text
Checklist et IDs stables → inventaires existants → preuves expurgées → audit-drift
                                  ↓                                ↓
                       contrôle inconnu/écart                  rapport privé
                                  ↓
                  profil candidat / recette / rollback → apply opt-in / réception
```

La matrice est un index de revue, pas une checklist runtime. Le futur rapport minimal porte `schema`, `observed_at` UTC, `revision` exacte, `control_id`, `source`, `status` (PASS/WARN/FAIL/NOT_RUN/N_A), `reason` borné et `historical_evidence` séparée. Une commande inaccessible, sortie vide, timeout ou erreur de permission est NOT_RUN, jamais PASS. Conserver les états historiques dans la roadmap ; ne publier ni identifiant USB, UUID, serial, adresse, chemin privé, règle complète USBGuard ni secret. Réutiliser les collecteurs et `audit_common`/`audit_file`, ajouter une sonde bornée uniquement lorsqu'aucun contrôle existant n'en porte la preuve ; ne pas créer un second agrégateur ou moteur pass-triage.

## Politique de déploiement

1. Inventaire de paquets et état effectif avant ajout : distinguer disponible, installé, configuré, actif et reçu. APT signé/Nexus existant, versions supportées, téléchargements vérifiés, pas de script distant exécuté arbitrairement. CIRCLean : refus de l'image préconstruite historique Jessie ; qualification d'une image maintenue/reproductible par tests avant pilote. Si indisponible, état BLOQUÉ, documenter sas dédié maintenu plutôt que replier sur le poste.
2. USB : inventaire passif, règle candidate privée revue, distincte de l'activation d'USBGuard et de la politique automount ; ne jamais whitelister aveuglément les périphériques déjà connectés. Préparer accès de secours indépendant, éprouver YubiKey composite, clavier/souris/hub/caméras/escrow et fonctionnement avant/après reboot. Refuser storage/HID inconnu sur fixtures. Le pré-boot et DMA sont hors garantie d'USBGuard.
3. Boot : W05 R1/R2/R3 garde ses critères ; W17 contrôle firmware supporté, Secure Boot/Setup Mode, dbx/lockdown si accessibles, boot externe, GRUB et carte de couverture LUKS/swap/hibernation ; ne jamais lancer flash, écriture disque, enrôlement ou changer PCR/PAM automatiquement. Décisions et essais de récupération d'abord.
4. NAS : inventorier classes de données (dépôt Restic, documents NFS, autres copies), propriétés de chiffrement/réplication, ACL et accès effectif. Si delta confirmé, préparer dataset dédié chiffré sans effacer l'ancien, vérifier compatibilité montée NFS et snapshots, hash de restauration, reprise avec clés indépendantes, vérification du transport et test d'immuabilité/absence de droit de suppression. Ne pas dupliquer tout le dataset NFS sur la station faute de preuve. W02 conserve les tâches de réception S3 et offsite.
5. Applications : comparer permissions effectives, télémétrie, MAC Wi-Fi par profil et état des services ; exemptions explicites pour caméra motion, Deskflow, conteneurs/VM, SSO web, superviseurs voulus. Pas de changement des décisions W03/W13, pas de modification PAM/SSH/YubiKey par ce lot.
6. Documents : flux hors ligne et machines distinctes, tests synthétiques bénins, formats/temps/volume bornés ; originales conservées intègres et isolées avec SHA-256, dérivés identifiés, aucune suppression/écrasement ni upload automatique. Le sas ne rend pas un périphérique ou fichier intrinsèquement sûr. Aucune capture de frappes.

## Recette et rollback

Chaque ajout aura fixtures hermétiques, tests de refus et idempotence; vérifier coût (CPU/RAM/disque, démarrage) et réutilisation de la télémétrie. Tests d'intégration physique et NAS seulement avec accès autorisé, preuve de reprise, plan expurgé et confirmations explicites prévues par AGENTS.md. Aucun apply implicite, et pas de demande locale à l'opérateur depuis un agent distant. Ne pas archiver sur la seule fusion : chaque tâche exige sa preuve propre. Les décisions manuelles ne sont pas des playbooks. Les profils non reçus ne modifient pas `workstation.yml`.
