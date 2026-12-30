# Revue Digital Defense — Workstation Ubuntu (27 décembre 2026)

Source : [Personal Computers](https://checklist.albandrieu.com/checklist/personal-computers/) (35 contrôles, consultée le 27/12/2026 ; Alicia Sykes, MIT). IDs PC-01…PC-35 locaux, libellés adaptés à Ubuntu, dans l'ordre de la source. Base du dépôt inspectée : `388e1f02ef7f3ea2ed6ea0656b4149c4b9025880`. Analyse du code, des preuves datées et des PR fusionnées #75–78 ; aucun accès à la station ni à TrueNAS. L'état affiché par le navigateur dans la checklist n'est pas une preuve système.

**États de revue** : `REÇU HIST.` = mesure/décision documentée, pas de mesure nouvelle ; `PARTIEL` = code, preuve limitée ou reste ouvert ; `À QUALIFIER` = couverture spécifique non démontrée ; `MANUEL` = pratique/inspection physique, pas d'apply Ansible ; `N/A` = hors Ubuntu. Un paquet listé dans une capture n'est pas une garantie d'installation actuelle. Toutes les recettes runtime nouvelles sont `NOT_RUN`. Aucun pourcentage de conformité runtime n'est déduit de cette matrice.

## Matrice de couverture

| ID | Niveau source | Contrôle adapté | État de revue | Preuve / suite |
| --- | --- | --- | --- | --- |
| PC-01 | Essentiel | Mises à jour de sécurité | REÇU HIST. | [W08/W14](roadmap-workstation.md) : unattended-upgrades et APT/Nexus reçus fin novembre ; vérifier fraîcheur, redémarrage requis, origines signées, Ubuntu/ESM. |
| PC-02 | Essentiel | Chiffrement du stockage | PARTIEL | [NVMe LUKS2 et escrow](runbook-storage-nvme.md), [W05](../openspec/changes/receive-secure-boot-w05/tasks.md) : trois volumes documentés ; cartographier racine, home, données, swap/hibernation, anciens disques et récupération ; ne pas assimiler ESP à un volume chiffré. |
| PC-03 | Essentiel | Sauvegarde chiffrée et récupérable | PARTIEL | [Restic W02](../openspec/changes/receive-independent-backup-w02/tasks.md) : restauration locale reçue, copie hors site codée ; données NFS directes, ZFS et clés indépendantes à vérifier (voir ci-dessous). |
| PC-04 | Essentiel | Supports USB non fiables | À QUALIFIER | CIRCLean absent du code inspecté, sas dédié à qualifier ; ne jamais connecter une clé inconnue à la workstation ou au NAS. USBGuard : PC-23. |
| PC-05 | Essentiel | Verrouillage de la session | REÇU HIST. | [W03](roadmap-workstation.md), [screensaver](../tasks/screensaver.yml) : autologin off, notifications masquées, 33 min acceptées le 05/12 ; ne pas réouvrir ce réglage. Vérifier reprise après veille. |
| PC-06 | Essentiel | Assistants à commande vocale | À QUALIFIER | Cortana/Siri hors Ubuntu ; inventorier équivalents, services d'écoute et accès micro des applications locales, sans ouvrir de données audio. |
| PC-07 | Essentiel | Inventaire et réduction des logiciels | PARTIEL | [capture-packages](../scripts/capture-packages.sh), [W10/W11](roadmap-workstation.md), [clean-up](workstation-cleanup.md) ; classifier APT, Snap, Flatpak, AppImage et binaires hors paquet ; pas de suppression automatique. |
| PC-08 | Essentiel | Autorisations des applications | PARTIEL | [AppArmor et auditd](security-workstation.md), [W01](roadmap-workstation.md) ; revue Flatpak/portails, caméra, micro, localisation, accès HOME/USB et extensions. |
| PC-09 | Essentiel | Limitation de la télémétrie | PARTIEL | [Apport désactivé dans le rôle](../tasks/security.yml) ; revoir Ubuntu, navigateur, IDE et applications, distinguer la télémétrie subie de la supervision homelab voulue. |
| PC-10 | Essentiel | Authentification au déverrouillage | PARTIEL | [Howdy/motion](howdy-cameras.md) : caméra sans IR et risque d'usurpation ; audit effectif des méthodes par service, pas d'apply PAM ; propriétaire nabla-yubikey. |
| PC-11 | Essentiel | Arrêt plutôt que veille lors d'une absence à risque | MANUEL | LUKS ne protège pas les clés déjà en mémoire ; définir notamment la conduite en déplacement et vérifier l'hibernation/swap. |
| PC-12 | Optionnel | Compte local et synchronisation choisie | REÇU HIST. | [authd](authd-entra-id.md), W03/W10 : abandon d'authd le 11/12 ; préserver le compte local ; distinguer SSO web et login OS. |
| PC-13 | Optionnel | Partages et services exposés | PARTIEL | [audit listeners](../scripts/audit-workstation-listeners.py), [W04](roadmap-workstation.md) : NFS client, Apache/Access, Docker, Deskflow ; distinguer écoute, filtrage et accès effectif. |
| PC-14 | Optionnel | Séparation des droits admin | REÇU HIST. | [W13](roadmap-workstation.md) : NOPASSWD: ALL conservé sur décision du 05/12. Inventorier comptes et groupes sans rejouer ce choix ni toucher sudo/PAM. |
| PC-15 | Optionnel | Confidentialité caméra/micro | PARTIEL | [Howdy/motion](howdy-cameras.md) : usages légitimes à conserver ; contrôler permissions et obturateur/périphériques séparés. |
| PC-16 | Optionnel | Filtre visuel en mobilité | MANUEL | À évaluer pour le laptop ; pas de paquet. |
| PC-17 | Optionnel | Protection physique contre le vol | MANUEL | Emplacement fermé et verrouillage physique selon matériel ; pas de déclaration de conformité automatisée. |
| PC-18 | Optionnel | Recharge USB sans données | MANUEL | Chargeur secteur/câble charge seule ; ne pas utiliser la workstation comme borne de charge publique. |
| PC-19 | Optionnel | Adresses Wi-Fi non traçables | PARTIEL | [macchanger](../tasks/services.yml) et [split DNS](homelab-split-dns-recovery.md) : ne pas randomiser Ethernet/SSID de confiance avec réservations DHCP ; préférer NetworkManager par profil Wi-Fi non fiable. État effectif inconnu. |
| PC-20 | Optionnel | Filtrage réseau entrant/sortant | PARTIEL | [W04](../openspec/changes/receive-network-crypto-w04/tasks.md), [harden-network](../playbooks/harden-network.yml) : UFW/DOCKER-USER reçus pour des cas précis ; OpenSnitch en journal seul codé, contrôle global non reçu. |
| PC-21 | Optionnel | Réduction du risque de capture clavier logicielle | PARTIEL | [W01/InputCapture](../scripts/audit-input-capture.py) et AppArmor ; préférer isolation Wayland, contrôle des portails/permissions et FIDO2. Pas de keylogger ni d'outil d'« encryption clavier » non maintenu. |
| PC-22 | Optionnel | Inspection du chemin clavier physique | MANUEL | Inspecter câble, hub, dongles, ports ; ne pas inventorier les frappes. |
| PC-23 | Optionnel | Contrôle des interfaces USB/HID | À QUALIFIER | Aucun rôle USBGuard identifié ; priorité élevée ici ; protéger YubiKey FIDO2/OTP/CCID, clavier, souris, caméras, hubs et escrow ; tests des périphériques composites et rollback local. |
| PC-24 | Optionnel | Antivirus sans collecte intrusive | REÇU HIST. | [ClamAV corrigé le 26/11](security-workstation.md) : socket Unix et EICAR vérifiés ; pas d'AV grand public gratuit à ajouter. |
| PC-25 | Avancé | Détection rootkits et intégrité | REÇU HIST. | [Scans](../playbooks/security-scans.yml), [audit sécurité](security-workstation.md) : rkhunter/chkrootkit, AIDE, Lynis, OpenSCAP, auditd ; faux positifs Rust/Chrome documentés. Ne pas traiter une alerte comme infection ni une absence comme garantie. |
| PC-26 | Avancé | Protection firmware et chargeur | PARTIEL | [W05](../openspec/changes/receive-secure-boot-w05/tasks.md), [audit sécurité](security-workstation.md) : mot de passe admin UEFI, boot externe, GRUB et firmware à qualifier ; procédure de récupération séparée. |
| PC-27 | Avancé | OS maintenu et adapté | REÇU HIST. | Ubuntu 26.04 documenté ; W08 ; ne pas remplacer l'OS. Tails/Qubes éventuellement en usage distinct, sans réinstaller le poste. |
| PC-28 | Avancé | Environnements virtualisés isolés | PARTIEL | [W15](../openspec/changes/complete-isolated-deception-lab/tasks.md) : HP-02 historique PASS et replay HP-03 ; reste cycle de vie, proxy/export ; pas de nouvelle VM permanente. |
| PC-29 | Avancé | Cloisonnement des workloads et données | PARTIEL | W15/W16, [contrat Option A](workstation-ownership-option-a.md), [H13](../openspec/changes/receive-source-audit-h13/tasks.md) : isoler documents douteux des données privées et des workers IA, tests négatifs existants à réutiliser. |
| PC-30 | Avancé | Fonctions Windows superflues | N/A | Windows hors périmètre ; équivalent Ubuntu traité dans PC-07/09/13. |
| PC-31 | Avancé | Vérification du démarrage | PARTIEL | [audit boot v2](../scripts/audit-boot-integrity.py), [W05](../openspec/changes/receive-secure-boot-w05/tasks.md) : dernier relevé 24/12, Secure Boot OFF, NVIDIA signée sur les deux noyaux, MOK non enrôlée. R1/R2 non reçues. |
| PC-32 | Avancé | SSH authentifié et durci | PARTIEL | [W04](../openspec/changes/receive-network-crypto-w04/tasks.md) : serveur arrêté/masqué historiquement, canari KEX hybride testé ; rotation RSA et réception réelle restantes. Changer de port n'est pas une garantie de sécurité. |
| PC-33 | Avancé | Fermeture des ports inutiles | PARTIEL | [W04](roadmap-workstation.md) : WAN sans port ouvert le 29/11 ; contrôle LAN/IPv6 et wildcard à requalifier. |
| PC-34 | Avancé | Contrôle d'accès obligatoire | REÇU HIST. | [AppArmor](security-workstation.md) : noyau activé et profils chargés le 26/11 ; devsec.hardening existant ; vérifier enforce/complain par profil, sans activer en masse. |
| PC-35 | Avancé | Leurres et alertes de compromission | À QUALIFIER | Réutiliser W15/H04 (Suricata, export) ; étude de canary tokens locaux synthétiques, aucun callback externe ni données privées par défaut. |

## Priorités et outils

| Priorité | Outils / intégration | Décision proposée (pas une installation) |
| --- | --- | --- |
| P0, W02 | Restic + systemd-creds + ZFS + Prometheus/Zabbix | Réutiliser le dépôt et les checks existants. Séparer chiffrement client, chiffrement serveur et copie indépendante. Delta NAS ci-dessous. |
| P1, W05 | mokutil, sbverify (sbsigntool), cryptsetup, tpm2-tools, fwupd/LVFS | Vérifier présence et support Ubuntu, audit firmware et chaîne ; ne pas flasher ni enrôler automatiquement. Certains outils déjà présents ou sondés ; valider via inventaire. |
| P1, W17 | USBGuard, usbutils, udisks2/politique automount GNOME | Nouveaux contrôles : inventaire passif, politique candidate explicite, jamais d'activation pendant le provisioning ; restauration de l'accès en console et au boot. |
| P1, W17 | CIRCLean sur Raspberry Pi dédié ; Dangerzone pour la conversion documentaire | CIRCLean : [projet](https://www.circl.lu/projects/CIRCLean/), [code](https://github.com/CIRCL/Circlean). Le README mentionne une image Jessie Lite datée de 2017, et pas de release publiée sur GitHub lors de cette revue : refuser l'image historique telle quelle. Qualifier build supporté, provenance, dépendances corrigées et tests ; à défaut, sas matériel maintenu, hors LAN, avec conversion [Dangerzone](https://docs.dangerzone.rocks/) (pas un filtre USB). |
| P1/P2, W17 | flatpak permission/override, GNOME dconf/gsettings, AppArmor `aa-status`, systemd-analyze security, kernel-hardening-checker | Réutiliser les mécanismes natifs, politiques et scans ; réduire permissions et services par lot, vérifier DevSecOps, Docker rootless, Flatpak, Chrome/Electron, motion et Deskflow. |
| P2, W17 | Wazuh agent, OpenSnitch, auditd, AIDE, Lynis, OpenSCAP, ClamAV, rkhunter, chkrootkit | Déjà déclarés/observés ou facultatifs : [scans](../playbooks/security-scans.yml), [Wazuh](../tasks/security_wazuh_agent.yml), [OpenSnitch](../tasks/network_opensnitch.yml). Qualifier couverture et ingestion existantes, ne pas dupliquer timers/EDR. |
| P2, W17 | Canarytokens/HoneyWire (évaluation), SHA-256, GnuPG/age | Leurres locaux sans secrets réels (H04), conserver alertes centralisées. Pour documents confidentiels : empreinte et original préservé, copie de consultation dérivée ; chiffrement/export de données hors Git. |
| P3, besoin constaté | Cryptomator, VeraCrypt | Étudier seulement un transfert de fichiers vers une cible non couverte par Restic/LUKS ; pas de second moteur de sauvegarde. |

### Boot et récupération : compléter W05, pas un deuxième projet de démarrage

État historique : Secure Boot off, TPM 2.0, signatures shim/GRUB/noyaux et DKMS vérifiées, enrôlement MOK restant ; les volumes LUKS2 et en-têtes d'escrow sont documentés. Garder l'ordre W05 R1 (MOK) → R2 (Secure Boot) → R3 (audit des nouveaux noyaux) ; vérifier GPU, console, YubiKey, recovery LUKS hors machine avant changement. W17 ajoute uniquement l'inventaire firmware/UEFI (administration, ordre et boot externe, Setup Mode/dbx/Lockdown quand observable), GRUB (protection édition sans verrouiller démarrage normal), couverture chiffrement swap/hibernation/espaces résiduels et politique fwupd. La liaison TPM/LUKS, le PIN et les PCR ne sont pas un prérequis automatique ; recovery testé avant toute décision, aucun écrit firmware ni rotation de clé.

### Sauvegarde : W02, delta de couverture TrueNAS

- **Déjà en place selon le dépôt** : [Restic (NFS)](../playbooks/restic-backup.yml), chiffrement des snapshots côté client, clés protégées par systemd-creds, rétention, contrôle et restauration du 22/11. La copie S3 indépendante opt-in a été testée sur S3 local le 24/12 (#75) ; elle n'est pas attestée en production. Le fichier [include](../files/restic/include.txt.j2) couvre /etc et configuration privée, pas le contenu des documents directement montés depuis le NAS.
- **Distinct** : `cpool/backup` possède une stratégie de snapshots/alertes côté [nabla-compose](https://github.com/AlbanAndrieu/nabla-compose/blob/d3087e3d9f75a98210c5013858c16d9b85a359e9/docs/truenas-zfs-snapshot-policy.md). État réel du chiffrement ZFS, des autres datasets de documents et de leurs répliques inconnu. NFS seul ne prouve ni chiffrement des données au repos ni confidentialité du transport. Les snapshots sur le même pool ne constituent pas une copie indépendante.
- **Cible** : inventaire expurgé côté NAS (propriétaire Compose) des propriétés ZFS `encryption`, `encryptionroot`, `keystatus`, héritage, snapshots, réplication, ACL/exports et couverture/rétention par classe de données ; ne jamais exporter `keylocation`, clés ou valeurs secrètes. Si non chiffré : dataset enfant/cible séparé chiffré AES-256-GCM, transfert non destructif et recette de restauration ; conserver la source jusqu'à validation, vérifier gestion des clés et redémarrage. Pas de chiffrement du pool entier. [Documentation TrueNAS](https://www.truenas.com/docs/scale/datasets/encryption/encryption/).
- **Résilience** : Restic client sur le périmètre utile (documents privés via une sauvegarde indépendante côté NAS, ou extension si équivalent absent et sans duplication du NFS), snapshot/réplication sous identité NAS séparée, copie hors site W02 indépendante des identifiants du poste. Définir fenêtre de fraîcheur et test de restauration de chaque classe ; alerte sur un dépôt local/hors site périmé, test de perte totale et clés séparées de Vaultwarden/TrueNAS et du TPM. L'immutabilité/versionnement ou identité sans suppression doit être vérifiée par un test négatif ; un timer qui ne supprime pas n'est pas à lui seul un contrôle anti-rançongiciel.

### Sas USB et documents non fiables

```text
Support inconnu → machine dédiée hors réseau → contrôle/conversion → support de sortie séparé
                                                                          ↓
                                               USBGuard + pas d'automount + scan → consultation
```

La machine dédiée ne possède aucune clé privée, YubiKey, montage TrueNAS, secret, accès réseau administratif, ni identité de production. Elle est reprovisionnable ; limiter formats, taille, récursion et durée de traitement, refuser exécutables/fichiers non convertibles, contrôler aussi le support de sortie. CIRCLean réduit le risque mais ne prouve pas l'innocuité d'un support (firmware/hardware hostile ou compromission du sas) ; Dangerzone convertit certains documents, pas les périphériques USB. Les originaux et leurs empreintes sont conservés sans modification dans un espace probatoire isolé et chiffré, jamais remplacés par des PDF dérivés ; conserver provenance et chaîne de conservation, sans envoyer les documents à un service externe. Ne pas utiliser W15 comme équivalent d'un sas matériel connecté à un support inconnu.

USBGuard sur la workstation : [langage des règles](https://usbguard.github.io/documentation/rule-language.html). Audit sans série, adresse ni empreinte matérielle dans Git ; politique privée à partir d'un inventaire de confiance, pas de génération puis activation aveugle avec un USB suspect branché. Autoriser seulement interfaces nécessaires (y compris périphériques composites YubiKey et hubs nécessaires), conserver clavier de secours non dépendant de la règle et vérifier saisie LUKS/UEFI, redémarrage et hotplug. VID/PID seuls ne certifient pas un appareil, et USBGuard ne protège pas le pré-boot. Pour USB-C/Thunderbolt/DMA, vérifier matériel/IOMMU séparément. Traiter règles/état du service et automount comme changements distincts ; test négatif stockage/HID non autorisé par fixture ou matériel de recette, pas de dispositif d'injection réel. Journaux expurgés réutilisant auditd/Wazuh/Alloy, sans nouvelle collecte de frappes.

## Projection des contrôles dans audit-drift

Le lot W17 1.2 ajoute la projection versionnée des 35 contrôles à
`audit-drift` : voir [contrat et limites](audit-workstation.md#projection-w17-dans-laudit-de-dérive).
Elle ne réévalue pas les preuves historiques de cette matrice. Une observation
partielle reste `NOT_RUN` ou `WARN` ; le contrôle manuel et le hors-périmètre
Windows demeurent distincts. Les résultats actuels de la workstation et du NAS
restent NOT_RUN ; seule la logique a été testée sur des fixtures synthétiques.

**28/12 — W17.2.1–2.2 CODE :** [inventaire des cinq classes et plan de
remédiation](backup-coverage-w17.md), intégré à audit-drift. Contrat expurgé
et plan-only, aucune pièce réelle reçue. Le producteur NAS relève de
Compose ; W02 et W17.2.3 restent ouverts. **29/12 — W17.3.1 CODE :** [audit du démarrage et des volumes](boot-storage-w17.md) ; preuve W05 et recette W17.3.2 non reçues. Prochain delta hors ligne : W17.4.1 USB/automount.

## Suites

Le backlog nouveau unique est [W17 OpenSpec](../openspec/changes/add-personal-computer-hardening-w17/tasks.md). Les réceptions W02, W04, W05, W11, W15, W16 et H13 restent dans leurs propres changements OpenSpec. Priorité P0 de la sauvegarde et P1 de Secure Boot conservées ; les risques déjà acceptés (W03/W13), le GPU unique, le SSD différé et authd abandonné ne sont pas rouverts. Aucun apply, aucune demande d'action immédiate à l'opérateur. Les travaux NAS sont des dépendances à coordonner avec Compose, non une modification de ce dépôt.
