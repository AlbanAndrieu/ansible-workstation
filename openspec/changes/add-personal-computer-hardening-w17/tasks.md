# Tâches — W17 : revue et durcissement Ubuntu

## 1. Préparation et revue (hors ligne)

- [x] 1.1 [CODE] Réconcilier les dernières PR #75–78, cartographier les 35 contrôles PC-01…PC-35 avec état, preuve, limites, et référencer les lots Wxx déjà reçus dans la [matrice](../../../docs/personal-computers-security-review.md). Base `388e1f02ef7f3ea2ed6ea0656b4149c4b9025880`, 27/12/2026, audit documentaire uniquement.
- [x] 1.2 [CODE] Relier les contrôles observables aux inventaires existants et à audit-drift : schéma versionné, statuts normalisés, preuves historiques séparées, tests de sortie absente, permissions insuffisantes, timeout, paquet présent mais service inactif, et absence de données privées. Les contrôles manuels et N/A restent distincts ; pas de second moteur. Projection versionnée et inventaire corrigé ; contrats sur fixtures PASS, runtime NOT_RUN.

## 2. P0 — delta de sécurité des sauvegardes (dépendance W02 et Compose)

- [x] 2.1 [CODE] Formaliser inventaire expurgé des classes de données et de leur couverture effective : Restic local, données NFS directes, ZFS backup, copies, ACL/réplication, fréquence et restauration. Coordonnateur NAS : nabla-compose ; réutiliser sa stratégie ZFS et alertes. Fixtures avec dataset chiffré, non chiffré, verrouillé, inconnu, snapshot sans copie indépendante, couverture lacunaire et copie sans restauration. [Contrat W17](../../../docs/backup-coverage-w17.md) : projection des cinq classes, fixtures PASS et aucune preuve réelle reçue.
- [x] 2.2 [CODE] Préparer un plan non destructif pour tout écart confirmé : dataset séparé chiffré, migration vérifiée par restauration, conservation source avant réception et politique de clés indépendantes, protection de la copie contre suppression via poste, alerte de fraîcheur par classe. Vérifier NFS/transport, quota et temps de rétablissement ; ne pas refaire W02/S3 ni modifier Compose dans ce lot. Plan-only par écart, portes quota/transport/RTO et conservation source documentées ; recette réelle NOT_RUN.
- [ ] 2.3 [RUNTIME] Recevoir la preuve du chiffrement réel et de la récupération de chaque classe de données (réplication indépendante, test de suppression refusée, perte simultanée poste/NAS, accès aux clés séparé de Vaultwarden/TPM) en coordination avec [W02](../receive-independent-backup-w02/tasks.md) et Compose. NOT_RUN, aucune migration ou copie réelle en mode distant.

## 3. P1 — delta boot/stockage (dépendance W05)

- [x] 3.1 [CODE] Étendre l'audit existant aux signaux accessibles en lecture seule : firmware/LVFS, Secure Boot/Setup Mode et lockdown/dbx, protection GRUB/boot externe (inconnu si inaccessible), topologie de chiffrement root/home/data/swap/hibernation. Évaluer mokutil, sbsigntool, cryptsetup, tpm2-tools, fwupd déjà inventorié ; pas d'install redondante. Tests de couverture et d'erreurs sans lecture de clés, partitions réelles ou identifiants. [Contrat W17.3.1](../../../docs/boot-storage-w17.md) : signaux passifs et limites, fixtures PASS ; GRUB/boot externe/LVFS non qualifiés, recette NOT_RUN.
- [ ] 3.2 [RUNTIME] Recette complémentaire firmware et récupération, après les portes [W05 R1–R3](../receive-secure-boot-w05/tasks.md) : preuve console, LUKS et GPU, entrée UEFI de secours, mises à jour signées supportées, contrôle boot externe/édition GRUB et dépendances TPM/PCR. Aucune écriture ni liaison TPM implicite. NOT_RUN.

## 4. P1 — périphériques et documents

- [ ] 4.1 [CODE] Inventorier USBGuard/usbutils, interfaces USB/HID/composites, automount GNOME/udisks et Thunderbolt/DMA, signal seulement sans empreintes/numéros de série. Concevoir allowlist privée et profils installation/activation séparés ; toutes mutations opt-in, pas d'activation pendant APT ni import du rôle global.
- [ ] 4.2 [CODE] Qualifier CIRCLean (provenance/licence, version maintenue, image reproductible, dépendances corrigées, ressources, mise à jour et isolation), rejeter l'image Jessie historique ; si aucune image maintenue n'est validable, documenter sas matériel hors LAN et conversion maintenue Dangerzone, sans repli sur la workstation. Éprouver fixtures de formats admis, rejet, taille/récursion/timeout, conservation des originaux et dérivés, aucune donnée réelle.
- [ ] 4.3 [CODE] Écrire plan/profil Ansible optionnel USBGuard et automount, procédure de secours locale, test d'idempotence et restauration ; fixtures périphériques connus/inconnus, clavier, hubs, YubiKey composite, disque d'escrow et double approbation ; jamais activer une politique générée automatiquement ni partager les règles privées.
- [ ] 4.4 [RUNTIME] Recette isolée du sas et du contrôle USB avec matériels de confiance et témoins non autorisés, clavier de secours, YubiKey/PAM inchangés, boot LUKS, hotplug, rollback et journal expurgé ; NOT_RUN. Aucun partage avec l'environnement W15, workers, réseau admin ou données privées.

## 5. P2 — réduction de surface et détection

- [ ] 5.1 [CODE] Revoir logiciel/permissions APT, Snap, Flatpak, AppImage et services/autostart, accès caméra/micro/portails, télémétrie, contrôle AppArmor, confinement et MAC Wi-Fi par profil. Réutiliser W01/W03/W04/W10/W11/W13 ; tests de non-régression (Deskflow, motion, Docker, Talos, GNOME), conserver NOPASSWD et délai GNOME acceptés. Préparer seulement les changements justifiés.
- [ ] 5.2 [CODE] Vérifier couverture et ingestion des outils existants (Wazuh, auditd/AIDE, OpenSnitch, Lynis, OpenSCAP, ClamAV/rkhunter/chkrootkit), qualifier leurres synthétiques locaux avec W15/H04, sans nouveau cron/daemon ni callback externe ou collecte privée. Contrôles physiques : documentation, pas d'apply.
- [ ] 5.3 [RUNTIME] Recevoir profils optionnels selon besoins et mesurer ressources/latence, pertinence alertes et rollback. Aucun changement de confidentialité ou service implicite ; NOT_RUN.

## 6. Qualité et réception

- [ ] 6.1 [CODE] Valider contrats natifs, OpenSpec strict, liens et traçabilité, fixtures/rapports expurgés ; PR Draft au SHA exact, sans contournement CI. Documenter les contrôles indisponibles.
- [ ] 6.2 [RUNTIME] Recevoir la matrice runtime par preuve datée et traiter les exceptions explicitement. Les gates W02/W05/W04/W15/W16/H13 ne sont pas rejouées ni clôturées par W17. Archiver uniquement après réception revue.

La roadmap reste l'index. Aucun apply ou accès workstation/TrueNAS effectué pour la revue initiale.
