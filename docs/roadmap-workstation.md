# Roadmap ansible-workstation — Ubuntu secure-by-default

> **Réconciliation du 27/12/2026 (revue source, runtime NOT_RUN) :** [W17 — Digital Defense / Personal Computers](personal-computers-security-review.md) couvre les 35 contrôles et leurs écarts ; [OpenSpec](../openspec/changes/add-personal-computer-hardening-w17/tasks.md). Les PR #75–78 sont fusionnées : W02 (copie S3 codée/testée localement), W04 (crypto SSH), W05 (audit de tous les noyaux), W11 (correctif nettoyage), W15/HP-03 (replay Suricata), W16 (isolement et PT-01/R2), H13 (corpus SARIF), sans prétendre à leur déploiement. Les actions restantes sont indexées ci-dessous ; la passe du 11/12 et les tableaux datés restent historiques.

> **Migration OpenSpec 19/12 :** [index des chantiers et tâches restantes](../openspec/README.md#correspondance-des-chantiers-restants--19-décembre-2026). Les identifiants, priorités et preuves ci-dessous restent la référence de sélection et de réception ; le backlog détaillé des lots migrés est dans les changements OpenSpec liés. Les listes datées sont conservées comme historique de décision et ne doivent pas être rejouées. Aucun changement de priorité ni activation implicite.

> Réconciliation mise à jour le 2026-12-11 (soir) : W10, authd, NFS/Zabbix et questions 11-12 clos ; 5 items ouverts, tous en attente du propriétaire (RUNTIME ou DÉCISION) dans le [runbook de passe](runbooks/2026-12-11-roadmap-pass.md) ; W03, W12, W13 et 10 livraisons historiques clos ; aucun item réalisable à la fin de cette passe locale ; reprise W15 sur demande du propriétaire : durcissement du cycle de vie, HP-06/HP-10 restent ouverts.

**Périmètre :** OS, audit et réconciliation Ubuntu dans `ansible-workstation` (contrat [Option A](workstation-ownership-option-a.md)). Le shell relève de [dotfiles](https://github.com/AlbanAndrieu/dotfiles/blob/main/docs/roadmap-workstation.md), le matériel de [nabla-yubikey](https://github.com/AlbanAndrieu/nabla-yubikey/blob/master/docs/roadmap.md), la gateway de [nabla-openclaw](https://github.com/AlbanAndrieu/nabla-openclaw) et les intégrations NAS/réseau de [nabla-compose](https://github.com/AlbanAndrieu/nabla-compose/blob/master/docs/roadmap-portfolio.md).

**Roadmap revue le 21 novembre 2026, W01 et W14 mis à jour le 28/11, W01, W03, W04, W08 et W09 le 29/11** : absence de pfSense depuis le 18/11, Nexus TrueNAS étudié comme cache, analyse des scans du 16/11 et des contrôles GitHub du 21/11. Aucune nouvelle mesure runtime de l'hôte n'a été effectuée.
Statuts : **ACCEPTED** = preuve runtime opérateur ; **APPLIQUÉ** = exécuté sur la station ;
**CODE ADDED** = code et contrats offline, runtime non vérifié ; **À faire**.


## Portefeuille priorisé — 21 novembre 2026

Les tableaux de livraisons P0–P2 ci-dessous sont **historiques** : ne pas confondre code commité, audit local, apply et réception runtime. Le contrôle de GitHub n'atteste pas une nouvelle mesure réseau, GNOME, disque ou sauvegarde.

| ID | Priorité | Livrable restant | État documenté et critère de réception |
| --- | --- | --- | --- |
| W01 | **P0** | Attribution de la fenêtre GNOME « Capture Input » | **28/11 : attribuée, `ACCEPTED`** par `mise run audit-input-capture` ([`audit-input-capture.py`](../scripts/audit-input-capture.py), 3 tests de contrat, sans capture d'événements ni sudo) : **Deskflow** Flatpak `org.deskflow.deskflow` 1.27.0 (Flathub), lancé par l'autostart GNOME, `deskflow-core server` sur `0.0.0.0:24800` (UFW : LAN seul), TLS actif, 2 clients épinglés, presse-papiers partagé ; backend portail `gnome` ; autostarts Barrier et Synergy désactivés. Verdict `attributed_deskflow_tls_pinned`. **29/11** : partage du presse-papiers **voulu** (décision du propriétaire). **Reste, à faire par toi** : tester le refus du dialogue (preuve que Deskflow ne capture plus clavier/souris sans consentement) |
| W02 | **P0** | PRA Restic et copie indépendante | **24/12** : copie hors site S3 opt-in CODED/TESTED contre un S3 local, restauration sans la source prouvée ; coût estimé sous 0,30 $ par mois (30 Go) ; reste au propriétaire : compte, bucket et copie des secrets hors TrueNAS ([recettes](../openspec/changes/receive-independent-backup-w02/tasks.md#recettes-de-reprise)). 22/11 : test de restauration isolée **réussi** (`Result=success`). Périmètre décidé : `/etc`, `.ssh`, `.gnupg`, `.config` (sans `Claude/vm_bundles` ni le modèle IA de Chrome, 22,6 Go re-téléchargeables), trousseaux, `.password-store`, `keys`, `keyrings-backup`, réglages Maven ; `Documents`/`Pictures`/`Music`/`Videos` sont sur le NFS TrueNAS (snapshots ZFS), les dotfiles sur GitHub. **Reste** : copie hors site et clé de récupération indépendantes de la workstation et de TrueNAS. **24/12** : S3/HTTPS retenu pour le code (OVHcloud par défaut proposé, fournisseur réel non souscrit/validé), Azure Blob n’est pas le backend de ce lot. Le delta W17 couvre uniquement les classes déjà stockées directement sur le NAS et la protection ZFS/ACL à vérifier |
| W03 | **P0** | Conservation auditd et sécurité GNOME | ✅ **Fait** (clos le 11/12 : auditd et GNOME vérifiés le 26/11, délai de verrouillage accepté par le propriétaire le 05/12). Les crons destructeurs et scripts root modifiables ont été retirés le 16/11 (source : [audit sécurité](security-workstation.md)) ; vérifier le statut effectif, les règles auditd chargées, l'autologin et le verrouillage GNOME ; **aucune mutation PAM automatique**. **26/11** : 25 règles auditd chargées (identités, sudoers, PAM, persistance, modules), rétention 8 × 32 Mo, autologin coupé, notifications masquées à l'écran verrouillé ; reste le délai de verrouillage : **33 min confirmées le 29/11** par `audit-drift` (`idle-delay` 1800 s + `lock-delay` 180 s, lus par `/usr/bin/gsettings` ; le `gsettings` de Linuxbrew, prioritaire dans le `PATH`, ne lit pas le dconf de session et affiche 3600/0). **05/12 : risque accepté par le propriétaire** : le délai actuel (33 min) lui convient, ne pas le modifier ni le reproposer |
| W04 | **P0** | Filtrage sans pfSense, Docker, IPv6 et WAN | **24/12** : crypto SSH mesurée — ML-KEM négocié avec GitHub, proposé en premier à TrueNAS et pfSense ; politiques `sshd` candidates éprouvées sur un canari local ; **28/12** : seuils ANSSI appliqués à l'audit ; `id_rsa` (2048 bits, sans phrase secrète) à retirer en premier ([preuves et recettes](../openspec/changes/receive-network-crypto-w04/tasks.md#recettes-de-reprise)). 22/11, lu par l'API Freebox : pas de DMZ, aucune redirection de port, UPnP coupé, accès distant Freebox OS **coupé** (`remote_access: false`) ; IPv6 désactivée sur le R7000 (aucun RA). **Scan WAN externe `ACCEPTED` le 29/11** (nabla-compose `external-attack-surface.yml`, `scan_profile=network`, run 46270950406 depuis un runner GitHub, IP WAN inchangée) : **0 port ouvert, 1 057 ports TCP filtrés** (1-1024, 8081, 30000+, 52190, 60146), comme le 22/11. Restent `NOT_VERIFIED` : NAT/UPnP du R7000 et refus depuis un second hôte LAN. Observabilité : ntopng et Suricata capturent `br0` sur TrueNAS et **ne voient pas** le trafic Internet de la workstation (il passe par le R7000) ; **miroir VXLAN appliqué le 29/11** (`--tags mirror`, opt-in ; Suricata décode le trafic de la workstation : TLS, QUIC, flows) : `DEPLOYED` ; OpenSnitch en journal seul codé (`--tags opensnitch`), application `NOT_RUN` ; manques de visualisation listés dans [exposition réseau](workstation-network-exposure-plan.md). **26/11** : nouvelle connexion entrant par `eno1` vers un conteneur rejetée sauf `ufw route allow` (preuve : 000 depuis TrueNAS sur un port de test) |
| W05 | **P1** | Secure Boot, MOK NVIDIA, TPM/LUKS | TPM 2.0 présent ; Secure Boot désactivé, MOK NVIDIA non enrôlée. Enrôlement puis redémarrage contrôlé et GPU fonctionnel ; étudier récupération LUKS avant tout binding TPM. **26/11** : chaîne shim/GRUB/noyau signée vérifiée, modules NVIDIA signés par la clé DKMS non enrôlée ; procédure console prête ([sécurité](security-workstation.md#secure-boot--procédure-préparée-w05)). **24/12** : l'audit couvre tous les noyaux installés, tous prêts au 28/12 ; enrôlement séparé de l'activation ([recettes R1-R3](../openspec/changes/receive-secure-boot-w05/tasks.md#recettes-de-reprise)) |
| W06 | **P1** | Fin de migration du stockage | **Terminé le 22/11** : `/home.sda-old` (159 Go) comparé au nouveau home (seuls `.android/avd` et un cache Claude manquaient, régénérables), restauration Restic réussie, puis supprimé ; racine de 78 % à 41 % |
| W07 | **P1** | DNS cohérent pour Docker | pfSense retiré le 18/11 : l'hôte route `~int.albandrieu.com` vers Pi-hole (`172.17.0.24`) et le reste vers Cloudflare en DoT. **Quad9 ne sert plus la France depuis le 24/11** : panne DNS du 24 au 25/11, diagnostic et correctif dans [split DNS](workstation-split-dns.md). Le R7000 relaie vers Pi-hole, avec la Freebox en secondaire (25/11). **Fait le 26/11** : `/etc/docker/daemon.json` passé de `9.9.9.9`/Pi-hole à `172.17.0.1` (R7000 : Pi-hole pour `*.int`, Freebox pour le public) puis Cloudflare `1.1.1.1` en secours (capturé dans `files/etc`). Docker redémarré (`live-restore`) et les 9 conteneurs relancés : `nexus.int` et `grafana.com` résolus depuis `telegraf`. **Fait le 27/11** : Quad9 retiré du LAN, Pi-hole redéployé (`1.1.1.1`) et AdGuard Home passé en DoH Cloudflare ([détail](workstation-split-dns.md)) |
| W08 | **P1** | APT/unattended-upgrades, droits Apache, notifications cron | Arbitrer la cadence et maintenir les poches `-security`/ESM signées même pendant un pilote Nexus ; corriger `UMASK 027`, les erreurs de notification et revalider les services après redémarrage. Aucune substitution globale de sources APT sans test et rollback. **29/11 : fait**, déclaré par le propriétaire (`ACCEPTED` opérateur, aucune preuve rejouée par l'agent) |
| W09 | **P1** | Audit de dérive unique, rapide et traçable | **29/11 : `ACCEPTED`** : `mise run audit-drift` ([`audit-workstation-drift.py`](../scripts/audit-workstation-drift.py), 4 tests de contrat, sans sudo, < 2 s) relance une fois chaque audit existant (config/DNS, listeners, filtrage, boot, InputCapture, OpenClaw) et lit en plus le verrouillage GNOME, la dernière sauvegarde Restic et l'occupation disque ; statuts PASS/WARN/FAIL/NOT_RUN, commit du dépôt et horodatage UTC ; sortie 2 seulement sur FAIL. Relevé du 29/11 : **0 FAIL**, 3 PASS (Restic il y a 24 h, InputCapture, disque `/` 41 % et `/home` 73 %), 5 WARN (Secure Boot W05, 29 chemins `/etc` à revoir, 9 écoutes TCP wildcard, verrouillage 33 min W03, gateway OpenClaw source volontairement arrêtée), 1 NOT_RUN (règles pare-feu : `mise run audit-network-privileged`). La copie hors site W02 reste invisible d'ici |
| W10 | **P2** | Bootstrap utilisateur et unités systemd --user | ✅ **Fait** (11/12, accord du propriétaire : 5 liens `systemd --user` cassés retirés — pulseaudio ×2, xscreensaver ×2, warp-taskbar —, liste dans `~/w/nabla-ops/logs/w10-removed-links-20261211.txt` ; autostart Ledger Live désactivé, son AppImage n'existe plus ; `audit-user-startup` : `inventoried`, sans avertissement). **11/12 : inventaire CODED + TESTED** : `mise run audit-user-startup` ([`audit-user-startup.py`](../scripts/audit-user-startup.py), 4 tests de contrat, HOME isolé par `--home`, sans systemctl ni sortie des lignes Exec) ; sortie 2 si `openclaw-gateway` est réactivée. Relevé du 11/12 : 6 autostarts actifs, 8 unités utilisateur activées, gateway définie mais **non activée**, 4 liens d'activation cassés (`pulseaudio.service`/`.socket`, `warp-taskbar`, `xscreensaver`) à nettoyer sur décision du propriétaire. Dotfiles PR #5 fusionnée le 11/11 ; OpenClaw source désactivé depuis le 3/11. Tester sur HOME isolé, inventorier autostarts, ne pas réactiver la gateway source par réparation automatique |
| W11 | **P2** | Performance, nettoyage et capacité | **24/12** : le passage hebdomadaire du 20/12 a échoué sur un cache Go en lecture seule (environ 20 Go non élagués) ; correctif et alerte `audit-drift` CODED/TESTED, réception NOT_RUN ; usage de gvm/nvm mesuré, quarantaine réversible proposée ([recettes](../openspec/changes/receive-capacity-cleanup-w11/tasks.md#recettes-de-reprise)). **11/12** : relevé `cleanup-check` ([nettoyage](workstation-cleanup.md#relevé-du-11122026)) : `/home` à 81-82 % (46 Go libres), images Docker récupérables 71 Go, aperçu BleachBit 14,8 Go ; **le timer hebdomadaire n'est plus installé** (aucun fichier d'unité), contrôle `cleanup_timer` ajouté à `mise run audit-drift` (WARN). Timer réinstallé par le propriétaire le 11/12 (`cleanup_timer` PASS, premier passage le 13/12) ; le timer purge chaque semaine les images Docker sans conteneur créées il y a plus de 7 jours (`DOCKER_UNUSED_IMAGE_DAYS=7`, décision du 11/12) ; reste le sort de `~/.gvm`/`~/.nvm`. Migration NVMe et alertes SMART appliquées, D6 purge Docker déjà réalisée le 13/11. Mesurer caches, CPU, I/O, prompt avant/après ; **aucun prune de volumes ni effacement LUKS** automatique ; 22/11 : timer utilisateur hebdomadaire `cleanup-timer-install` (caches de dev seulement), mesures et décisions dans [nettoyage](workstation-cleanup.md) |
| W12 | **P2** | Documentation et ownership inter-dépôts | ✅ **Fait** (11/12 : 3 liens morts vers nabla-compose et 5 mentions « Compose » de [prérequis YubiKey](yubikey-os-prerequisites.md) repointés vers nabla-yubikey, transféré le 01/11 ; PT-01 en service). Historique : Corriger les références historiques aux YubiKey/Compose, transférer uniquement les diagnostics dont la parité est prouvée ; scripts d'agent minimaux, une seule PR active par chemin partagé **PT-01 — 11/12 : en service en mode local** (`pass-triage start/check/report --root`, porte `mise run test-offline` et L3 `mise run quality` PASS sur `13d2b5d`, PR #62) ; historique : adopter pass-triage ([moteur principal](https://github.com/AlbanAndrieu/nabla-openclaw/blob/master/scripts/coder/devbox-pass-triage.py) ; [contrat d'extensions et déploiement](https://github.com/AlbanAndrieu/nabla-openclaw/pull/57)) via les tâches mise de #52, version utilisateur revue ; si besoin, extension des contrats OS offline et de la gate quality, jamais de deuxième moteur. Parité `mise run test-offline` / `mise run quality` sur SHA exact et recette sur clone dédié, aucun apply/sudo. Aligner PT-01 sur [décision factory SF-04/SF-05](https://github.com/AlbanAndrieu/nabla-openclaw/pull/58) : le runner ne charge ni HOME ni secrets du poste ; les audits hôte restent opérateur. |
| W13 | **P0** | Corriger les risques réels des [scans du 16/11](security-workstation.md) | ✅ **Fait** (clos le 11/12 : `grpck` et ClamAV corrigés le 26/11, `NOPASSWD: ALL` accepté par le propriétaire le 05/12). `NOPASSWD: ALL` et groupes root-equivalents non réceptionnés ; conserver un accès de secours et traiter Apache/Access, auditd et `grpck` avant des ajustements de score CIS. ClamAV incomplet ≠ sain, rkhunter 116 fichiers ≠ infection confirmée ; 22/11 : route `famp-albandrieu` (Apache) protégée par Access + AUD vérifié par cloudflared, comme 33 routes TrueNAS. **26/11** : `grpck` propre, ClamAV de nouveau effectif (clamd sur socket Unix, il ne lisait rien depuis le 21/11) ; `NOPASSWD: ALL` toujours en place ([revue du 26/11](security-workstation.md)). **05/12 : risque accepté par le propriétaire** : `NOPASSWD: ALL` conservé, ne pas le retirer ni le reproposer |
| W14 | **P1** | [Nexus comme cache APT, npm, PyPI, Docker et IaC](workstation-nexus-package-cache.md) | Maven en HTTPS `nexus.int` depuis le 23/11. **27/11** : dépôts APT (7), npm et PyPI créés par OpenTofu (nabla-compose, `enabled_formats` figé par #454). **28/11 : bascule des clients APT/npm/pip/uv `ACCEPTED`** via `playbooks/nexus-clients.yml` (`apt-get update` signé sans avertissement, unattended-upgrades garde les origines Ubuntu, npm/pip servis par Nexus ; rollback documenté). **Reste, côté nabla-compose** : N4 Docker (realm `DockerToken`, hôte `/v2/` privé : décision d'authentification du propriétaire), restauration `cpool/nexus3`, montée 3.98.3, mot de passe `admin` (à faire par le propriétaire). N5 sans besoin mesuré |
| W15 | **P1** | [Laboratoire isolé H04 : VM sujet et instrumentation](lab-vm-isolated.md) (HP-02, HP-10 ; P0 dans la sous-roadmap H04 de nabla-compose, sans changer l'ordre global) | **24/12 : HP-03 reçu hors ligne** — règles et projection PASS sur un vrai Suricata 8.0.9 sans réseau, 8 captures dont 2 avec perte (`mise run replay-deception-rules`) ; restent le cycle de vie de la VM, le proxy et l'export ([preuves et recettes](../openspec/changes/complete-isolated-deception-lab/tasks.md#recettes-de-reprise)). **04/12 : CODED + TESTED** (contrats offline, XML libvirt validé, syntaxe nftables vérifiée) : rôle opt-in `--tags lab_vm`, réseau libvirt sans `<forward>` ni adresse d'hôte, pare-feu hyperviseur nftables, deux VM à la demande jamais en autostart, snapshot propre restauré après chaque run, kill switch, préflight RAM/CPU/disque, recette négative HP-02. **05/12 : `ACCEPTED`** : images construites par `scripts/lab-vm-build-images.sh` (image cloud 26.04 vérifiée GPG + SHA-256, sans compte ni clé), `--check` puis apply, trois runs ; **HP-02 `PASS`** au run 3, compteurs hyperviseur sans fuite, 0 paquet du lab sur `eno1`. Corrigés en route : faux FAIL de la recette, `start` après `stop`, DNS du lab confié à dnsmasq (INetSim 1.3.2 muet). **11/12 : incrément W15 CODED, TESTED ciblé** — arrêt fail-closed, verrou de cycle de vie, commande `halt` préservant les preuves ; 15 scénarios simulés, réception nouvelle révision NOT_RUN ([runbook](lab-vm-isolated.md#durcissement-de-la-fin-de-run--11122026)). **12/12 : HP-03/06/10 PARTIAL** — signatures Suricata synthétiques et projection jq CODED, projection TESTED (12 scénarios) ; replay PCAP NOT_RUN. Lecteur borné mutualisé SSH/EVE et lanceur existant réutilisé : CODED, 10 scénarios ciblés PASS. Restent proxy/DLP TLS, provenance et export Alloy/OTLP validé ; pas de nouveau daemon NAS ([runbook](lab-vm-isolated.md#hp-03--hp-06--hp-10--détecteurs-réutilisables-12122026))  **Réconciliation OpenSpec 19/12 :** [HP-02/03/06/10/11](../openspec/changes/complete-isolated-deception-lab/tasks.md) et [AISEC benchmarks](../openspec/changes/add-ai-security-benchmarks/tasks.md) ; preuves historiques ci-dessus, nouvelle réception NOT_RUN ; backlog détaillé unique. |
| W16 | **P1** | Factory OpenHands Community sur Talos (H11/SF-05) | **24/12** : inventaire reçu, isolement **PASS** et rejouable, sur les deux workers depuis le 28/12 (`mise run check-worker-isolation`) ; GPU unique : pas de passthrough, Ollama reste sur l'hôte ; pas de VM de plus, 30 Gio déjà en swap ; reste l'essai d'arrêt et reprise ([preuves et recettes](../openspec/changes/receive-factory-capacity-w16/tasks.md#recettes-de-reprise)). **Décision validée, runtime NOT_RUN** : [préflight W16](factory-worker-preflight.md), inventaire local CPU/RAM/GPU/IOMMU sans sudo et tests hermétiques ; dimensionner workers CPU isolés dans VM ou pods Talos dédiés, sans accès hôte, HOME/Job, sudo, socket Docker, YubiKey ou réseau admin. Vérifier IOMMU/passthrough exclusif du GPU, extensions/pilote Talos et device plugin, allocation GPU, réseau filtré, reprise après arrêt, sauvegarde et retour Ollama hôte ; conserver le nœud test et le laboratoire W15 distincts. Ansible possède Ubuntu/libvirt, Compose possède VM Talos/config Helm ; coordonner H11, W05/W12/W14. Aucun apply implicite ; un ordonnanceur sur Talos, pas de cron local autonome, pas de cloud de secours. [décision factory SF-04/SF-05](https://github.com/AlbanAndrieu/nabla-openclaw/pull/58) |
| W17 | **P1** (delta sauvegarde **P0**, options **P2**) | [Revue des 35 contrôles Personal Computers](personal-computers-security-review.md) | **27/12 : REVIEWED source** au SHA `388e1f02`, runtime NOT_RUN. USBGuard/automount et sas CIRCLean maintenu à qualifier ; couverture firmware/LUKS/swap et chiffrement/backup NAS à vérifier sans dupliquer W05/W02 ; confidentialité applicative et leurres P2. Projection audit-drift des 35 contrôles CODED/TESTED (1.2), sans réception runtime. **28/12 :** [couverture Restic/NFS/ZFS et plan de remédiation](backup-coverage-w17.md) W17.2.1–2.2 CODED/TESTED (cinq classes, preuves expurgées, aucune migration). Réception P0 W17.2.3 NOT_RUN, **29/12 :** [audit boot/stockage 3.1](boot-storage-w17.md) CODED/TESTED ; 3.2 runtime NOT_RUN, prochain lot hors ligne 4.1 (USB/automount). Backlog unique : [OpenSpec W17](../openspec/changes/add-personal-computer-hardening-w17/tasks.md). Pas de réouverture des risques W03/W13 acceptés. |

**Ordre recommandé :** W13 et W03 clos en risque accepté (05/12), W01 (InputCapture), W02 (PRA), W04/W07 (réseau après pfSense), puis W14 (pilotes Nexus) et W05/W08/W09–W12. W16 (pilote factory validé) progresse en parallèle sans bloquer W02/W04 ni W15. Le stockage W06 dépend toujours de la preuve de restauration W02, **pas seulement de la date du 20/11**.

**Contrats de sécurité :** audit sans privilège par défaut ; plan expurgé, approbation explicite et rollback pour tout apply ; aucune mutation YubiKey, PAM ou secrets ; PR Draft, publications groupées, tests locaux, pas de CI payante ni d'automerge. Toute validation hôte inaccessible depuis l'agent reste **NOT_RUN**. Voir les [actions opérateur](workstation-pending-actions.md).

## Sélection des résidus — 27 décembre 2026

Les réceptions historiques, les décisions (W03/W13, SSD différé à 2027, authd abandonné) et l'ordre des chantiers préexistants sont conservés. Les nouvelles tâches hors ligne W17 peuvent avancer sans attendre l'accès au poste/NAS.

| Priorité / ID | Reste et preuve requise (backlog lié) |
| --- | --- |
| P0 W02 | [PRA indépendant](../openspec/changes/receive-independent-backup-w02/tasks.md) : code S3 local testé, compte/bucket et exercice de perte réelle non reçus ; delta W17 sur couverture NFS/ZFS, clés et copies. |
| P0 W04 | [Réseau et crypto](../openspec/changes/receive-network-crypto-w04/tasks.md) : politiques canari et mesure GitHub reçues ; négociation réelle TrueNAS, rotation des clés et contrôles LAN restants selon tâches. pfSense retiré depuis le 18/11 : ne pas sonder cet alias historique comme cible active. |
| P1 W05 | [Boot](../openspec/changes/receive-secure-boot-w05/tasks.md) : R1/R2 NOT_RUN, R3 reçue sur les trois noyaux du 28/12 ; W17.3.1 ajoute les signaux firmware et couverture du chiffrement, sans réception runtime. |
| P1 W14 | APT/npm/pip reçus ; résidus Docker/NAS appartiennent à Compose H08. |
| P1 W15 / AISEC / DAST-02 | [Lab](../openspec/changes/complete-isolated-deception-lab/tasks.md), [AISEC](../openspec/changes/add-ai-security-benchmarks/tasks.md), [DAST-02](../openspec/changes/add-isolated-dast-worker/tasks.md) : HP-02 historique et replay HP-03 ; cycle de vie, proxy/export, benchmarks et réception Strix selon dépendances. |
| P1 W16 | [Factory/PT-01 R2](../openspec/changes/receive-factory-capacity-w16/tasks.md) : isolement reçu 24/12, arrêt/reprise non reçus, tâches de conformité protocole commun ajoutées par #78 ; pas de nouvelle VM/GPU passthrough. |
| P1 W17 | [Hardening](../openspec/changes/add-personal-computer-hardening-w17/tasks.md) : delta P0 sauvegardes, P1 audit/USB/boot, P2 confidentialité et détection ; revue 1.1, projection 1.2 et couverture/plan P0 2.1–2.2 codés/testés hors ligne ; 2.3 runtime NOT_RUN ; 3.1 boot/stockage CODED/TESTED, réception 3.2 NOT_RUN ; prochaine tâche compatible hors ligne 4.1 (USB/automount). |
| H13/SAST-01 | [Audit source](../openspec/changes/receive-source-audit-h13/tasks.md) : corpus PASS le 24/12, export/collecteur central restant. |
| P2 W11 | [Capacité](../openspec/changes/receive-capacity-cleanup-w11/tasks.md) : correctif nettoyage testé, réception et quarantaine réversible restantes. |

W01/W03/W06/W07/W08/W09/W10/W12/W13 restent des acquis historiques ; l'éventuel test de refus InputCapture W01 est une recette locale, non une nouvelle implémentation. W09 agrège les preuves W02/W04/W05/W11 et désormais les deltas W17 à mesure de leur implémentation. Aucun statut de runtime changé lors de cette réconciliation.

## 21 novembre 2026 — arbitrages réseau, cache Nexus et sécurité

- **Topologie courante** : pfSense **retiré** depuis le 18/11 ; R7000 en routeur de `172.17.0.0/24` et Freebox en routeur amont. `172.17.0.1` reste la passerelle R7000 **et non un service pfSense**. Le split DNS du poste route `~int.albandrieu.com` vers Pi-hole `172.17.0.24`, le public vers Quad9 ; [preuves du 18/11](#18-novembre-2026--retrait-de-pfsense). Ne pas remplacer arbitrairement les DNS Docker par `172.17.0.1` et réviser les descriptions `mise` encore libellées pfSense avant de réutiliser leurs chemins `--apply`.
- **Cache Nexus (W14)** : priorité au runbook [workstation-nexus-package-cache.md](workstation-nexus-package-cache.md). Dans `nabla-compose/terraform/nexus`, `apt-ubuntu-26-04`, `npm-all`, `pypi-all`, `docker-all`, `terraform-proxy` et Hugging Face sont **déclarés, pas attestés déployés**. L'image Compose pointe `3.92.3-alpine` ; Sonatype documente `3.98.3` au 19/11. La route privée `nexus.int.albandrieu.com` est désactivée par défaut. Préparer Nexus/TLS/snapshots/quotas dans Compose avant d'ajouter des sources de paquets ici. L'APT `-security` ne possède pas encore de proxy dédié : **maintenir l'amont signé**.
- **Résultats sécurité (W13)** : [audit documenté du 16/11](security-workstation.md) : Lynis **73/100** avec `grpck`, OpenSCAP **260 PASS / 100 FAIL / 36 N/A** (profil Ubuntu 24.04 adapté, pas validation CIS 26.04), rkhunter **116 binaires signalés** mais contrôlés contre `dpkg`, ClamAV **2 détections non confirmées** sur un scan interrompu. Les scripts root modifiables ont été retirés le 16/11 ; la délégation `NOPASSWD: ALL` et les groupes équivalents à root restent prioritaires. Ne pas supprimer les rapports de détection avant revue.
- **CI GitHub** : sur `master` `9b672df` (21/11), `CI`, `Ansible Syntax` et `CodeQL Python` sont **success** ; `Molecule manual integration` est **skipped**. Il n'y a aucune nouvelle preuve d'exécution des timers `security-scan@` ni des tests d'exposition WAN. La CI ne remplace pas la réception runtime.

**Séparation des responsabilités** : `ansible-workstation` gère les clients APT/npm/PyPI/Docker et leurs audits ; `nabla-compose` gère Nexus, son stockage, son TLS, ses repositories OpenTofu et les scans réseau TrueNAS. Aucune modification du système dans cette PR documentaire.

### Revue du 22/11 — nouvelles gates du pilote Nexus et du miroir CTEM

- **Nexus** : cinq sondes préalables, dont `resolute-updates` et `resolute-security`, marqueur de métadonnées PGP, hôte privé imposé et réponses non journalisées. APT conserve `Signed-By` ; ces gates ne remplacent pas la validation réelle `apt-get update`.
- **CTEM** : rejet de toute modification de l'inode NFS pendant la copie, fichiers temporaires 0600, droits Apache accordés seulement à la publication. Déploiement toujours `NOT_RUN`.

### Lot W13/W14 — livraison de code du 21/11, réception encore ouverte

- **W13 / rapports** : un générateur HTML et JSON expurgé existe désormais dans
  `files/render-security-reports.py`, déployable par `playbooks/security-scans.yml`.
  Une erreur scanner n'est pas équivalente à une preuve de succès. Le contrôle
  Apache des rapports n'accepte plus un en-tête Access non vérifié comme authentification.
  Le site public ne doit recevoir aucun rapport brut (voir `docs/security-workstation.md`).
- **W14 / Nexus** : route HTTPS privée et restriction réseau préparées dans
  `nabla-compose` PR #432, sans déploiement TrueNAS. DNS/TLS et refus WAN
  doivent être mesurés avant toute configuration APT, npm ou PyPI.
## P0 — sécurité et exposition (livraisons historiques)

| Livrable | Gate de validation | Statut |
| --- | --- | --- |
| Retirer le bundle YubiKey/PAM historique du rôle global | Aucune importation `yubikey.yml`, aucune mutation PAM, aucune action matériel | **ACCEPTED** : ancien PPA + templates PAM retirés ; dépendances OS restaurées en opt-in |
| [Prérequis OS YubiKey Ubuntu autonomes](yubikey-os-prerequisites.md) | Audit sans sudo/PAM/PPA ; installation doublement autorisée | **ACCEPTED (audit seul)** : 131/131 PASS, `ok=8 changed=0`, 7/7 paquets présents ; aucun apply |
| [`playbooks/audit-workstation.yml`](../playbooks/audit-workstation.yml), distinct de `workstation.yml` | Tests Python + `mise run audit-syntax` + `changed=0` | **ACCEPTED** : 60/60, `ok=14 changed=0` ; sondes passées par un exécuteur unique fail-closed ; [preuves](audit-workstation.md) |
| [Visibilité Docker/nftables/iptables sans privilèges, lecture privilégiée optionnelle](audit-workstation-network.md) | Lecture locale, `sudo -n` fixe, aucune donnée brute | **ACCEPTED** : 68/68 et 77/77 tests ; sauts DOCKER-USER observés le 11/11 (`audit-network-privileged`, `sudo -n` fixe) : saut présent dans `FORWARD` en IPv4 et IPv6, aucun verdict direct dans `DOCKER-USER`, le filtrage passe par `ufw-user-forward` (mesuré depuis TrueNAS le 10/11) |
| [Sockets TCP/UDP par portée d'écoute, IPv6 zoné](audit-workstation-network.md) | Rapport agrégé sans ports ni adresses | **ACCEPTED** : 95/95 tests, `unknown=0` |
| [ufw par allowlist, NFS serveur retiré, Zabbix vers TrueNAS](workstation-network-hardening.md) | Double approbation, `ufw status verbose` | **APPLIQUÉ** : ufw actif au boot (3/11), INPUT/FORWARD en DROP ; relevé du 10/11 : 18 règles, aucune ouverte à tous, synergy/deskflow limités au LAN ; `--check` avec les drapeaux d'apply : `changed=0` |
| Ports Docker publiés (DNAT avant ufw) | Mesure depuis TrueNAS de chaque port publié | **APPLIQUÉ le 10/11** : le bloc ufw-docker laissait passer toute source privée, LAN compris (Grafana 3009 répondait à TrueNAS). `harden_docker_routes` : 4 règles `FWD`, l'ACCEPT de TrueNAS sur 4000 avant les DROP du LAN, `--check` ensuite `changed=0`. Depuis TrueNAS : 3009 fermé, 4000 ouvert (`/health/liveliness` 200) ; en local, Grafana et LiteLLM répondent toujours. Pas mesuré : le DROP sur 4000 depuis une autre machine du LAN (aucun observateur) ; postgres/redis restent sur `127.0.0.1` ; WAN `not_verified` |
| [Mesures TCP par allowlist privée local/LAN/WAN](workstation-network-measurement.md) | Cibles préautorisées, observateurs séparés | **LOCAL ACCEPTED** 2/2 ; LAN depuis TrueNAS le 10/11, après les routes Docker : 4000, 11434, 9100, 8082 et 10050 ouverts comme prévu, 3009 et 8126 fermés ; WAN différé (aucun observateur externe) |
| Corriger le périmètre Ubuntu 26.04 du playbook historique | Plus de faux « unsupported » ; aucun apply global | **ACCEPTED (10/11)** : plancher de version au lieu de la liste qui s'arrêtait à 25 ; la seule porte (tag `platform`) rend « Ubuntu 26.04 x86_64 » ; test de contrat |

## P1 — configuration, sauvegarde, stabilité

| Livrable | Gate de validation | Statut |
| --- | --- | --- |
| [Stockage : sortir les écritures du SSD SATA usé, récupérer 382 Go de NVMe](#9-novembre-2026--stockage) | Archive vérifiée avant effacement, mesure avant/après | **ÉTAPES 0 À 5 FAITES** : `/home` sur le NVMe le 13/11, `sda` écrit 74 % de moins ; **relevé du 11/12** (Prometheus TrueNAS, lecture seule) : `sda` remonté à **20,2 Gio/jour** sur 7 jours (environ 11 le 13/11), `Wear_Leveling_Count` toujours à 33, 0 secteur réalloué ou en attente sur `sda`/`sdb`/`sdc`, `sdc` à 32 855 h, aucune alerte SMART active ; 4 bis (zram) acceptée le 11/11 ; restent les étapes 6 et 7 et les [propositions D1 à D12 du 13/11](#13-novembre-2026--après-la-bascule-de-home) |
| [Stabilisation workstation/TrueNAS](stabilisation-workstation-truenas.md) : automontages NFS, métriques GPU, Apache durci, journald 2G | `--check`, double approbation | **APPLIQUÉ** : `--check` avec les drapeaux d'apply le 10/11, `ok=31 changed=0` ; partages NFS actifs limités aux 12 de `fstab` ; adresse de sonde Apache rendue au déploiement ; `restic-backup.yml` ne retire plus les collecteurs de node_exporter. Crontab root ClamTk (scan en `nice`/`ionice`, lignes maldet et chkrootkit en double retirées) codée le 10/11, ✅ **Fait** : appliquée le 16/11 à 09:15 ([stabilisation](stabilisation-workstation-truenas.md), ligne 9) ; aucun `clamscan` en cours au relevé du 11/12 |
| Partages NFS TrueNAS et hôte Zabbix en code ([`truenas-nfs-shares.yml`](../playbooks/truenas-nfs-shares.yml), [`zabbix-workstation-host.yml`](../playbooks/zabbix-workstation-host.yml), [`truenas-stabilize.yml`](../playbooks/truenas-stabilize.yml)) | Plan seul par défaut (`mise run truenas-nfs-check`, `zabbix-host-check`) | ✅ **Fait** pour NFS (11/12) ; Zabbix : App arrêtée volontairement depuis le 30/11 (nabla-compose#478), identifiants `ZABBIX_USER`/`ZABBIX_PASSWORD`/`ZABBIX_API_TOKEN_NABLA` dans `nabla/prod/zabbix` ; `zabbix-host-check` sans objet tant que l'App est arrêtée. **APPLIQUÉ le 10/11** avec l'accord de l'opérateur, plans vides ensuite. NFS : 13 partages resserrés sur le LAN, 10 partages `dpool` supprimés ; seule la workstation était connectée, ses 12 automontages répondent. Stabilisation : 5 crons (clamdscan, 4 tests SMART longs), domaine de recherche corrigé, tâche de snapshot 11 supprimée, autostart coupé sur les VM 5 et 7. `zabbix-host-check` pas lancé (jeton API) |
| [Restic](restic-evaluation.md) : sauvegarde quotidienne chiffrée vers TrueNAS | `restic check` + restauration isolée + copie indépendante | ✅ **Fait** (clos le 11/12 : restauration isolée réussie le 22/11, voir W02 ; copie hors site suivie par W02). **APPLIQUÉ** : timer quotidien, dernière sauvegarde réussie le 10/11 à 00:39, `restic check` hebdomadaire réussi le 9/11 ; alerte Zabbix à 26 h, dernière réussite exposée à Prometheus via node_exporter. Restauration isolée : `restic-restore-test.service` codée le 10/11 (restaure `/etc/restic` dans un `/tmp` privé puis `diff -r`), **à installer et lancer** ; copie hors site : fournisseur et budget à décider |
| [Capture /etc et paquets, restauration](workstation-configuration-capture.md#capture-du-contenu-31-octobre-2026) | Secrets et adresses internes expurgés (`@@SECRET@@`, `@@INTERNAL@@`), point fixe testé | ✅ **Fait** (clos le 11/12 : aucun écart à corriger). **POINT FIXE VÉRIFIÉ (10/11)**, restauration jamais appliquée. `restore-etc-check` signalait 80 fichiers à cause du mode `0664` du checkout : les modes sont maintenant fixés (`0644`, `0640` pour `ufw/after.rules`). Reste 9 écarts, tous expliqués : 3 commentaires expurgés, 3 drop-ins qui remplacent des lignes modifiées dans les fichiers d'origine, `after.rules` illisible sans sudo, propriétaire de `snmp_exporter.service`, et le `PATH` de `ollama.service`, qu'`install.sh` réécrit avec celui du shell mais que le drop-in remplace (PATH effectif `/usr/local/bin:/usr/bin:/bin`, vérifié le 11/11) : aucun écart à corriger |
| [Comparer état observé et `policies/home-desktop.yml`](workstation-configuration-capture.md#politique-déclarée-et-dérive) | Dérive classée, sans secrets | **ACCEPTED (10/11)** : `conforms_to_declared_policy` (4 baseline, 9 required, 29 à revoir) après la mise à jour de la politique : ufw actif, gateway OpenClaw arrêtée depuis la bascule du 3/11 |
| Nettoyer `tasks/security.yml` et unattended-upgrades | Pas de `dpkg-reconfigure` ni écrasement de conffile | ✅ **Fait** (clos le 11/12 : APT et unattended-upgrades déclarés faits par le propriétaire le 29/11, voir W08). **CODE ADDED** : drop-in `52unattended-upgrades-workstation`, tâches apt modernes ; absent de la station le 10/11 (unattended-upgrades actif avec la configuration du paquet). **SIMULATION OK le 10/11**, aucun apply : [`playbooks/workstation.yml`](../playbooks/workstation.yml) chargeait un rôle vide (`role: ../` se résolvait en `playbooks/`) ; il charge maintenant le dépôt (322 tâches). `--tags unattended-upgrades --check --diff` : `ok=3 changed=1`, seul le drop-in serait créé. `20auto-upgrades` passe sous le tag `apt-periodic` : il remplacerait la cadence hebdomadaire réglée sur la station (`Update-Package-Lists "7"`) par une cadence quotidienne, à décider |
| [devsec os_hardening + ssh_hardening adaptés au poste](workstation-network-hardening.md#durcissement-os--devsechardeningos_hardening) | Simulation, revue du diff, double approbation | ✅ **Fait** (clos le 11/12 : suites sshd et `UMASK 027` traitées, voir W08). **APPLIQUÉ le 10/11 à 22:18** (`ok=130 changed=38`). Avant l'apply, la relecture du diff avait corrigé deux pièges : `squashfs`/`vfat` restent chargeables (snaps, `/boot/efi`) et les dossiers personnels ne passent plus en `0700`. Vérifié ensuite : snaps, services, conteneurs et sysctl intacts. Deux suites : sshd démarré à tort par le handler du rôle (corrigé dans le code ; arrêté par l'opérateur, `inactive` et `disabled` le 11/11) ; `UMASK 027` gênera Apache sur les nouveaux fichiers ([détails](workstation-network-hardening.md#durcissement-os--devsechardeningos_hardening)) |
| [Howdy et motion : une caméra chacun](howdy-cameras.md) | Audit sans sudo ; PAM jamais modifié | **ACCEPTED (audit seul, 10/11)** : Howdy sur `/dev/video0`, motion sur `/dev/video2`, pas de conflit ; chemins `/dev/videoN` instables, `/dev/v4l/by-id` à préférer ; Howdy retiré du rôle global ; ACL motion restaurée ; activation PAM laissée à nabla-yubikey |
| [authd : session Microsoft Entra ID](authd-entra-id.md) | Opt-in, compte de secours local exigé, sauvegarde PAM/NSS | ✅ **Abandonné** (11/12, décision du propriétaire : pas d'authd ; paquet jamais installé, code laissé inactif). **CODED + TESTED (contrats offline et `--check` station, 04/12)** ; app registration créée ; apply **NOT_RUN** : créer d'abord un compte Entra membre |
| [Nettoyage BleachBit](workstation-cleanup.md) | Caches régénérables uniquement, `check` par défaut | ✅ **Fait** (clos le 11/12 : la suite du nettoyage est suivie par W11). **APPLIQUÉ le 10/11** (`cleanup-apply`, sans sudo) : 6,8 Go et 116 000 fichiers supprimés, 2 erreurs ; `/` à 75 % ; nettoyeur `workstation_dev.xml` installé. Caches pip, npm, yarn, Code, Cursor et des composants Chrome vides. Restent : Chrome, ignoré tant qu'il tourne (cache 2 Go, modèle IA embarqué 4,5 Go, retéléchargé tant que la fonction est active) ; `~/.cache/pre-commit` 15 Go et `~/.cache/uv` 3,3 Go après `gc`/`prune` ; Docker ne retire que le pendant (43 Go d'images et 21 Go de cache de build inutilisés). `apply-system` (sudo) pas lancé ; journald aligné sur `SystemMaxUse=2G` |
| [Réparation de la toolchain utilisateur](user-toolchain-recovery.md) | `check` par défaut, OpenClaw épinglé | **ACCEPTED (10/11)** : `toolchain-check` sans problème ; une gateway désactivée n'est plus une erreur, et `toolchain-repair` ne la redémarre plus (deux gateways interrogeraient les mêmes comptes Telegram et WhatsApp) |
| [OpenClaw : audit de la source Workstation, cible TrueNAS](openclaw-workstation-to-truenas.md) | Contrats offline, aucune mutation | ✅ **Fait** (clos le 11/12). **BASCULE FAITE le 3/11** par `nabla-openclaw` : gateway de la station arrêtée et désactivée, gardée pour le retour arrière. Reste de la bascule retiré le 10/11 : la ligne `tech-news-digest` de 9 h de la crontab utilisateur, qui écrivait `/tmp/td-merged.json` sans rien envoyer (la livraison passe par la gateway TrueNAS) |
| [Extraire le code Workstation de nabla-compose](migration-from-nabla-compose-20261030.md) | Équivalence des sondes, secrets hors dépôt | ✅ **Fait** (clos le 11/12 : lot 1 ; la suite du portage est la ligne « Découpler les scripts »). **LOT 1 BASCULÉ (11/11)** : les 6 diagnostics DNS/Wi-Fi ont le même AST que les originaux de nabla-compose (inchangés depuis `cc3f9ca6`), aux virgules finales près. Seuls trois écarts cosmétiques : `mise run` au lieu de `just`, une lambda en `def`, deux variables extraites. Originaux retirés côté nabla-compose par la [PR #346](https://github.com/AlbanAndrieu/nabla-compose/pull/346), fusionnée le 11/11 (`30d1958b`) : seules restent les tâches `mise run workstation-*` d'ici ([détails](migration-from-nabla-compose-20261030.md#lot-1-copié-2026-11-02--diagnostics-dns-et-wi-fi-du-poste)) |
| [Transférer l'inventaire JSON v1 de dotfiles ici](audit-workstation.md#inventaire-système-json-v1) | Collecteur unique, date/source par champ | ✅ **Fait** (clos le 11/12). **CODE ADDED (10/11)** : `mise run audit-inventory`, sans sudo ; sur la station, même JSON v1 que dotfiles, plus `provenance` (source et date UTC de chaque champ, vérifiées par test de contrat). **Wrapper dotfiles livré et PR #5 fusionnée (11/11)** : `bin/inspect-workstation-system.py` lance ce collecteur, sorties identiques (JSON plus `provenance`, résumé) ; commité (`5f5d47d`), [dotfiles#5](https://github.com/AlbanAndrieu/dotfiles/pull/5) fusionnée le 11/11 |
| Profil minimal des paquets/services opt-in ; retirer les vieilles distributions | `--check` non destructif, idempotence, rollback | ✅ **Fait** (11/12, question 11 tranchée : `workstation_profile: minimal` n'importe que sécurité, réseau, réglages système, git, éditeur, Python, conteneurs et sauvegarde ; `full` reste le défaut ; contrat `test_workstation_profile_contract.py` ; aucun apply). **VIEILLES DISTRIBUTIONS RETIRÉES (10/11)**, code seul : 52 tâches réservées à Ubuntu 12.04–19.10 supprimées (PPA morts, Unity, Wine 17.04…), 84 clauses toujours vraies sur 20.04+ retirées, `gui.yml`, `keepass.yml` et `record.yml` vidés puis supprimés ; plancher du `workstation.yml` racine relevé à 20.04 (tag `platform` : « Ubuntu 26.04 x86_64 », `changed=0`) ; test de contrat : plus aucun `ansible_distribution_version` dans `tasks/`. Rien ne change sur une 20.04+ : les tâches supprimées y étaient toujours sautées. Retour arrière : `git revert`. Profil minimal opt-in : périmètre à décider, après le commit de ce lot ([question 11](workstation-pending-actions.md#2-décisions)) ; idempotence d'un run complet non mesurée (pas d'apply global) |

## P2

| Livrable | Gate de validation | Statut |
| --- | --- | --- |
| Auditer Secure Boot / TPM / module NVIDIA ([`audit-boot-integrity.py`](../scripts/audit-boot-integrity.py)) | Diagnostic seulement | **ACCEPTED (11/11)** : `mise run audit-boot`, sans sudo, 5 tests de contrat. Secure Boot coupé, TPM 2.0 présent ; module NVIDIA 595.71.05 signé par la clé DKMS, mais clé non enrôlée (noyau marqué `E`) : activer Secure Boot couperait le GPU. Enrôlement : [runbook](workstation-pending-actions.md#secure-boot--enrôler-la-clé-dkms-avant-de-lactiver). Liaison TPM des volumes LUKS non examinée (root) |
| Transférer les contrats matériels vers `nabla-yubikey` | Tests hermétiques, aucun secret/PAM | **FAIT (1/11)** : 125 fichiers et 87 recettes `yubikey-*` copiés de nabla-compose, numéros de série retirés, 577 tests ; cutover nabla-compose PR #317 fusionné (copies retirées). Non prouvé : les recettes qui demandent la clé principale, l'USB d'escrow ou une écriture matérielle (suivi dans nabla-yubikey) |
| Découpler les scripts OpenClaw/TrueNAS | API de sonde entre `nabla-openclaw` et `nabla-compose` | ✅ **Fait** (11/12, question 12 tranchée : les scripts restants de nabla-compose relèvent de LiteLLM/CrowdSec/DefectDojo ; les 2 scripts de la gateway du poste sont retirés de nabla-compose). Gateway dans `nabla-openclaw`, épinglée en sous-module `apps/openclaw` ; 59 scripts du poste et 3 de TrueNAS restent dans nabla-compose : retrait ou portage à décider ([question 12](workstation-pending-actions.md#2-décisions)) |
| Pipeline audit → plan → apply + rétablissement éprouvé | Rollback local testé | ✅ **Fait** (clos le 11/12 : rétablissement testé en réel le 11/11). **CODE ADDED (11/11)** : plan et double approbation sur chaque playbook ; retour arrière par `restore-etc.yml` limité à `etc_restore_only` (copie datée, ni unités ni motion), vérification d'un seul fichier `changed=0`, chemin non restaurable refusé. Test réel (journald dérèglé puis rétabli) : [runbook](workstation-pending-actions.md#retour-arrière-ciblé-p2-pipeline-audit--plan--apply) |

## Règles

- **Les faits ne sont pas des sauvegardes.** Snapshots machine hors Git ; Restic assure la
  conservation chiffrée ; garder une copie indépendante de TrueNAS.
- **Pas de CI payante ni de fusion automatique.** Tests de contrat en local (`mise run test-offline`),
  PR revues par l'opérateur.
- **Suivant :** réception des W01–W04 et décisions du [runbook des actions en attente](workstation-pending-actions.md). La bascule de `/home` est déjà achevée depuis le 13/11.

## 30 octobre 2026 — skills Ansible et acceptation DNS

- **Skills** : recette `mise run agent-skills-check` et alias
  `just agent-skills-check`, script de politique et tests hermétiques.
  Vérifie source déclarée, schéma et `computedHash` (format seulement),
  source canonique, liens Claude/Hermes et priorité des règles Ubuntu.
  **ACCEPTED on operator checkout (earlier HEAD): 11/11 PASS**,
  `installation=installed`, `status=pass` pour les deux skills.
  Les fichiers vendor et `skills-lock.json` sont désormais commités
  sur la PR #17 ; les six liens symboliques sont versionnés. Le
  contrôle `missing_manifest` fail-closed et la dernière extension
  de l'audit systemd **doivent encore être rejoués sur le HEAD courant**.
- **Pre-commit** : les hooks de formatage/lint n'altèrent plus
  `.agents/skills/`; les contrôles de secrets restent actifs, avec
  une exception `detect-private-key` pour le scanner de signatures
  `ansible-validator/scripts/scan_secrets.sh`. Ne pas exclure la
  totalité du répertoire des scanners.
- **DNS** : preuve opérateur du 30 octobre : `resolvectl dns eno1`
  affiche `172.17.0.1`, `resolvectl domain eno1` affiche
  `~int.albandrieu.com`; `dig @172.17.0.1` et `getent ahostsv4`
  résolvent `sample.int.albandrieu.com` vers `172.17.0.24`.
  Cela ne valide pas le DNS hors LAN ni la protection effective DNSSEC.
- **OpenClaw** : Gateway `systemd --user` actif/activé et CLI Node
  24/OpenClaw 2026.10.7 observées ; `ExecStart`, HTTP readiness et
  accès aux modèles restent **NOT VERIFIED**. L'avertissement Ansible
  Python Homebrew 3.14 est corrigé dans le code du playbook via
  `ansible_python_interpreter` mais pas encore revalidé sur la station.
- **Suite** : valider les tests des skills, inspecter les diffs tiers
  et réaliser une comparaison expurgée des `ExecStart` effectifs
  avant toute promotion de template ou bascule du Gateway.

## 9 novembre 2026 — stockage

Relevé du 8 novembre (SMART, `/sys/block/*/stat`, `pidstat -d`) :

| Disque | Contenu | État |
| --- | --- | --- |
| Samsung 860 500 Go (SATA, LUKS) | `/`, `/home` (142 Go), `/swapfile` 16 Go | **66 % d'usure** (`Wear_Leveling_Count` 34), 117 To écrits, 35 700 h ; encore 48 Gio écrits par jour, surtout les profils Chrome, Claude Desktop et ChatGPT de `/home` |
| Samsung 970 PRO 1 To (NVMe) | `/docker`, `/workspace` ; `p2` et `p5` en LUKS2 dans `vg-nvme-crypt` (modèles ollama, `/home` à venir) depuis le 11/11 ; 98 Gio non partitionnés entre `p3` et `p4` | 0 % d'usure, 5,9 To écrits |
| 2 × Seagate 2 To (RAID1 LVM) | `/data` 500 Go ; 2,66 To non alloués dans `vg-sata` | `sdc` : 312 646 cycles de têtes (300 000 prévus), 32 000 h ; aucun secteur réalloué ni en attente |

Partitions NVMe inutilisées :

- `nvme0n1p2` (196 Go, ext4) : ancienne installation Ubuntu 21.04 de septembre 2021, 59 Go.
  `workspace/users/albandrieu30` (24 Go, clones de dépôts), `home/albandrieu` (22 Go, dont
  `Pictures` 9,8 Go : 60 fichiers sur 114 absents de l'actuel `~/Pictures`), `var` 7 Go, un
  `swapfile` de 2 Go. Inspectée montée en lecture seule (`ro,noload`), puis démontée.
  Contrôle du 10/11 : les 114 fichiers de `Pictures` (et les 1 400 du zip `Eleonore-001`) sont
  déjà sur TrueNAS (`/media/photo`, `/media/home/albandrieu`) ou dans `/data/photo-TODELETE`
  (sha256, ou nom et taille pour le zip), sauf trois logos publics. Le reste (`home` sans photos,
  `workspace` de 2021) ne vaut pas d'archive, décision de l'utilisateur : `p2` peut être effacée.
- `nvme0n1p5` (187 Go, LUKS2) : un seul emplacement de clé, sans jeton FIDO2, absente de
  `/etc/crypttab`, jamais ouverte dans le journal. Ouverte le 10/11 en lecture seule : un ext4
  créé en septembre 2021, **vide** (28 Ko, seulement `lost+found`). Dernière écriture le
  24/01/2026, 3 Go écrits au total : les sauvegardes qu'elle a portées ont déjà été supprimées.

| Étape | Quoi | Gate | Statut |
| --- | --- | --- | --- |
| 0 | Supprimer les copies Docker d'avant la migration ; `apm = 254` sur les deux disques durs ; écritures en attente plafonnées à 1 Gio, vidage dès 256 Mio | [`stabilize-workstation.yml`](../playbooks/stabilize-workstation.yml), tests de contrat | **FAIT le 9/11** : `/` 84 → 74 %, `APM_level 254`, `vm.dirty_bytes` 1 Gio |
| 1 | Effacer `p2` (`wipefs`), rien à archiver | Photos retrouvées ailleurs (fait) | **FAIT le 11/11** : `wipefs -a` et `blkdiscard` sur `p2` et `p5` |
| 1 bis | Comparer `/data/photo-TODELETE` (53 Go sur le RAID1 de disques durs) à `/media/photo` sur TrueNAS, fichier par fichier (`sha256`), puis le supprimer | 0 fichier absent de TrueNAS | Comparé le 10/11 : 18 671 fichiers sur 18 673 identiques (les deux restants : config de l'éditeur `ee`). `Eleonore/Eleonore/IMG-20200210-WA0000.jpg` est corrompu sur TrueNAS (octets aléatoires) ; la bonne version y est deux fois dans `google/Takeout`, recopiée à sa place le 11/11. **SUPPRIMÉ le 10/11** : `/data` 36 → 25 % (166 → 114 Go) |
| 1 ter | Comparer `/data/music-TODELETE` (94 Gio, bibliothèque `iTunes`) à `/media/music` sur TrueNAS (`sha256`), puis le supprimer | 0 fichier absent ou différent sur TrueNAS | Comparé le 11/11 : 26 329 fichiers sur 26 329 identiques ; seul écart, `.windows-serial` (2 octets, absent de TrueNAS). **SUPPRIMÉ le 11/11** par l'utilisateur : `/data` 25 → 5 % (114 → 20 Gio, reste l'ancienne copie des modèles ollama) |
| 2 | Ouvrir `p5` avec sa phrase de passe, inventorier, archiver ce qui compte | Volume vide, rien à archiver | **FAIT le 10/11** : libre pour l'étape 3 |
| 3 | LUKS2 sur `p2` et `p5`, déverrouillés au boot (clé sur la racine chiffrée, ou YubiKey FIDO2), PV dans un VG `vg-nvme-crypt` : LV `home` 250 Go, LV `models` 40 Go, reste libre | `cryptsetup luksDump`, boot à froid sans intervention | **FAIT le 11/11** : clé `/etc/cryptsetup-keys.d/nvme_crypt.key`, copie et en-têtes LUKS sur la clé USB d'escrow (`luks-escrow/`) ; `/etc/crypttab` en `nofail`, ouverture par `systemd-cryptsetup@` vérifiée ; 92 Go libres dans le VG. Reste à voir un boot à froid ([runbook](runbook-storage-nvme.md)) |
| 4 | Migrer `/home` sur le NVMe : passe finale `rsync -aHAXS` sans session ouverte, `fstab`, ancienne `/home` gardée une semaine | Session graphique normale, 0 Gio/jour de profils sur `sda` (`pidstat -d`) | **FAIT le 13/11** : bascule au boot de 10:33 par l'unité ponctuelle `home-nvme-switch.service` (passe finale 5 min 14 s) ; `/home` sur `vg--nvme--crypt-home`, 160,6 Go, aucune unité en échec ; `sda` de 11:00 à 16:00 : écritures 5,3 → 1,4 Gio, lectures 29,7 → 0,1 Gio ([relevé](#13-novembre-2026--après-la-bascule-de-home)). Montage codifié dans `stabilize_nvme_mounts`, unité retirée du dépôt et du système. Reste : supprimer `/home.sda-old` le 20/11 ([runbook](runbook-storage-nvme.md), § 1) |
| 5 | `OLLAMA_MODELS` sur le LV `models` (drop-in ollama) | Chargement à froid mesuré avant/après (`qwen3.5:4b`, 12 à 17 s aujourd'hui) | **FAIT le 11/11** : LV monté sur `/data/models/ollama` (chemin inchangé), `RequiresMountsFor` dans le drop-in ; **17 s → 5,7 s**. Ancienne copie dans `/data/models/ollama.hdd-20261111`, à supprimer après une semaine |
| 6 | Alertes : `Wear_Leveling_Count` de `sda` sous 20, secteurs réalloués ou en attente sur `sdb`/`sdc` (métriques `smartmon_` déjà exportées, job `workstation_node`) ; prévoir le remplacement de `sdc` (`lvconvert --repair`) | Alerte de test reçue | **DÉPLOYÉ le 13/11** : 3 règles dans `nabla-compose` ([PR #371](https://github.com/AlbanAndrieu/nabla-compose/pull/371), fusionnée), expressions vérifiées sur le Prometheus de TrueNAS (`sda` à 33, 0 secteur défaillant, NVMe à 0). Prometheus redéployé : règles évaluées, `health=ok`, inactives ; alerte de test routée vers Slack, 0 échec ([runbook](runbook-storage-nvme.md) § 2). Reste à prévoir le remplacement de `sdc` |
| 7 | À terme : déplacer `/` et `/boot` du SSD 860 vers le NVMe, ou le remplacer | Après les étapes 4 et 6 | Plus tard |

Après l'étape 4, `sda` ne porte plus que le système (environ 180 Go, 40 %) : moins plein, il s'use
moins par écriture. Pas retenu : `noatime` (gain négligeable face à `relatime`).

Relevé du 10 novembre (6,7 jours sans redémarrage) : l'étape 0 tient (`vm.dirty_bytes` 1 Gio,
`APM_level` 254 sur `sdb` et `sdc`), mais rien n'a encore réduit les écritures sur `sda` :
48 Gio/jour, `Wear_Leveling_Count` normalisé 34 → 33. La swap écrit maintenant : 6,3 Gio occupés
sur `/swapfile`, 23,6 Gio écrits depuis le démarrage (environ 3,5 Gio/jour sur `sda`). `sdc` est passé
de 312 646 à 312 856 cycles de têtes depuis le 8/11 ; toujours 312 856 le 11/11 : `APM_level` 254
a arrêté le parcage des têtes.

Vitesses de lecture séquentielle mesurées le 10/11 (`hdparm -t --direct`) : NVMe 1 956 Mo/s (une
seule file d'attente, lien PCIe 3.0 x4 complet), SSD 860 451 Mo/s, disques durs 214 et 219 Mo/s,
clé USB 36 Mo/s.

| Étape | Quoi | Gate | Statut |
| --- | --- | --- | --- |
| 4 bis | Swap hors de `sda` : zram (`zram-tools`, `PERCENT=25`, priorité 100) devant le `/swapfile`, gardé en secours à priorité basse | Utilisation de `/swapfile` stable sur 24 h (`/proc/swaps`), aucun OOM | **APPLIQUÉ le 10/11** ([`stabilize-workstation.yml`](../playbooks/stabilize-workstation.yml)) : `/dev/zram0` zstd 15,7 Gio, priorité 100 ; reste la mesure sur 24 h (`/swapfile` : 6,3 Gio utilisés au départ, ne doit pas monter ; 5,6 Gio le soir du 10/11, zram 10 Gio). 11/11 : zram plein (15,6 Gio, compressés 3:1, surtout les pages inactives de Claude Desktop, Chrome et des terminaux), `/swapfile` 5,7 Gio : la gate tient. zram passé à `PERCENT=50` (31,4 Gio). **ACCEPTED le 11/11 à 12:45** : `/swapfile` 5,7 Gio (6,3 au départ, n'a pas monté), zram 6 Gio utilisés sur 31,4 (compression 3,3:1), aucun OOM dans le journal noyau depuis le 10/11 |

## 13 novembre 2026 — après la bascule de `/home`

Relevé de 16:00 à 16:15, poste démarré à 10:50.

**Bascule.** Au boot de 10:33, `home-nvme-switch.service` a tourné de 10:33:24 à 10:38:38, avant
GDM. `findmnt /home` : `/dev/mapper/vg--nvme--crypt-home`, ext4 ; `/etc/fstab` porte la ligne
`/home` (`nofail,x-systemd.device-timeout=30s`) ; `lvs` : LV `home` de 250 Gio sur tout
`nvme2_crypt` et le début de `nvme5_crypt`. L'ancien emplacement, `/home.sda-old` sur `/`, n'est
ouvert par aucun processus (`lsof`). Boot de 10:50 : `systemctl --failed` vide,
`journalctl -b -p warning` sans erreur de disque, de LVM ni d'ext4 (restent les avertissements
connus : rasdaemon `cxl`, générateur SysV, `nf_conntrack_max`) ; 17,7 s d'espace utilisateur,
`systemd-cryptsetup@nvme5_crypt` 3,6 s et `@nvme2_crypt` 1,9 s.

| Contrôle des données | Ancienne copie (`/home.sda-old`) | LV NVMe (`/home`) |
| --- | --- | --- |
| Taille apparente de `albandrieu` | 160,23 Go | 160,60 Go (écritures depuis 10:38) |
| Entrées (`find -xdev`) | 3 993 156 | 4 000 615 |
| `jenkins` et `nexus` | 495 264 et 15 544 octets | identiques |
| `.bashrc`, `.gitconfig`, `.ssh/config`, `.ssh/known_hosts`, `.gnupg/pubring.kbx` | — | identiques (`cmp`) |
| Fichiers modifiés après 10:33:24 et absents du LV | 47 images `motion` (10:38:06 à 10:38:27) | non recopiées, inutiles d'après l'opérateur |

Effet sur les disques (Prometheus, job `workstation_node`, de 11:00 à 16:00, le 12/11 puis le
13/11) :

| Disque | Écrit | Lu | Temps occupé |
| --- | --- | --- | --- |
| `sda` (SSD 860 usé) | 5,3 → 1,4 Gio | 29,7 → 0,1 Gio | 319 → 36 s |
| `nvme0n1` | 0,9 → 5,2 Gio | 0,0 → 1,5 Gio | 213 → 291 s |

Sur une minute (16:12), `sda` a écrit 7,6 Mio, soit environ 11 Gio/jour contre 48 le 10/11 :
Chrome et Claude Desktop, premiers écrivains (`pidstat -d`), écrivent maintenant sur le NVMe ;
restent surtout journald, Grafana et le journal ext4 de `/`.

État des disques :

- SMART : `sda` `Wear_Leveling_Count` 33 (inchangé depuis le 10/11), 117 To écrits ; NVMe 0 %
  d'usure, 0 erreur média, 42 °C, 746 entrées au journal d'erreurs, toutes
  `Invalid Field in Command` (commandes d'administration des sondes) ; `sdb` et `sdc` : aucun
  secteur réalloué ni en attente, `sdc` à 32 178 h.
- Alignement : toutes les partitions sur 1 Mio. TRIM : `discard` traverse LUKS (`allow_discards`),
  `fstrim.timer` hebdomadaire (683 Gio le 9/11, 1 h 09 à cause des disques durs) ; `/home` et
  `models` seront taillés pour la première fois le 16/11.
- Ordonnanceurs d'E/S : `none` sur le NVMe, `mq-deadline` sur le SSD et les disques durs.
- Swap : zram 31,4 Gio (priorité 100) devant `/swapfile` 16 Gio sur `sda` (priorité -1), 0 octet
  utilisé ; pas d'hibernation (`resume` absent de la ligne de commande du noyau).
- Place libre : 92 Gio dans `vg-nvme-crypt`, 122,5 Gio non partitionnés sur le NVMe (98,1 entre
  `p3` et `p4`, 24,5 en fin de disque), 2,66 Tio dans `vg-sata`, 1 Gio dans `vgubuntu`.
  Remplissage : `/` 77 % (dont les 160 Go de l'ancienne copie), `/docker` 75 %, `/home` 67 %,
  `/workspace` 65 %, `/data` 5 %. Réserve root ext4 de 5 % sur chaque volume.
- Restic : `/etc`, quatre dossiers de `~` (`.ssh`, `.gnupg`, `.config`, `.local/share/keyrings`) et
  trois fichiers Maven, chaque nuit ; dernière sauvegarde le 13/11 à 00:31, avant la bascule. Le
  reste de `~` n'est pas dans Restic.

Propositions, rien n'est appliqué :

| # | Proposition | Mesure | Gain attendu | Risque |
| --- | --- | --- | --- | --- |
| D1 | Verrouiller le point de montage vide de `/home` sur `/` (`chattr +i`, posé à travers un `mount --bind /` temporaire) | `/home` en `nofail` et autologin GDM : si `vg-nvme-crypt` ne s'ouvre pas, la session s'ouvre sur un `/home` vide de `sda` et y recrée des profils | Plus de session sur un `/home` vide : la connexion échoue visiblement | Faible, réversible (`chattr -i`) ; retirer `nofail` serait plus strict mais mène au shell de secours |
| D2 | Supprimer `/home.sda-old` le 20/11, après une sauvegarde Restic réussie ([runbook](runbook-storage-nvme.md), § 1) | 160 Go sur `/`, scannés en double par ClamAV chaque samedi | `/` de 77 % à environ 42 % : plus de cellules libres pour répartir l'usure du SSD ; scan ClamAV raccourci | Plus de retour arrière vers l'ancienne copie |
| D3 | Supprimer `/data/models/ollama.hdd-20261111` le 18/11 | 20 Gio sur le RAID1 de disques durs | `/data` de 5 à 1 % | Nul : modèles retéléchargeables |
| D4 | Remplacer `/swapfile` par un LV swap chiffré de 8 Gio dans `vg-nvme-crypt`, priorité basse derrière zram | 16 Gio sur `sda`, 0 octet utilisé ; 5,7 Gio utilisés le 11/11, avant zram à `PERCENT=50` | 16 Gio libérés sur `/`, plus aucune écriture de swap sur `sda` | Faible ; supprimer la swap disque sans la remplacer avancerait l'OOM quand zram est plein |
| D5 | Réserve ext4 de 5 à 1 % sur `/home`, `/workspace`, `/docker` et `/data` (`tune2fs -m 1`), 5 % gardés sur `/` | 64,3 Go réservés à root sur ces quatre volumes | +51 Go utilisables (`/home` +10,7, `/workspace` +13, `/docker` +6,3, `/data` +21,4) | Faible, réversible à chaud ; plus de marge pour root sur ces volumes |
| D6 | Purger Docker : images inutilisées et cache de build (`docker image prune -a`, `docker builder prune`) | `/docker` à 75 %, 36 Go libres ; `docker system df` : 79,6 Go d'images et 25,3 Go de cache récupérables | Jusqu'à une centaine de Go libérés (couches partagées : à mesurer après) | Images retéléchargées et premiers builds plus lents |
| D7 | dm-crypt NVMe sans files de travail : `no-read-workqueue,no-write-workqueue` dans `/etc/crypttab` par `stabilize_nvme_crypt` | `nvme2_crypt` et `nvme5_crypt` n'ont que le drapeau `discards` | Latence de lecture aléatoire plus basse sur `/home`, à mesurer (`fio` 4 Kio QD1 avant/après) | Faible, réversible au boot suivant |
| D8 | `/tmp` en tmpfs (`tmp.mount` de systemd, `size=8G`) | `/tmp` sur `/` (`sda`), 31 Mo à 16:00 | Petit, à mesurer : les fichiers temporaires ne touchent plus le SSD usé | Gros fichiers temporaires en RAM ; `/tmp` vidé au reboot |
| D9 | Allouer les 98,1 Gio libres entre `p3` et `p4` : `p6` en LUKS2, PV de `vg-nvme-crypt` | 122,5 Gio non partitionnés | `vg-nvme-crypt` à 190 Gio libres, de quoi accueillir `/` (environ 171 Go après D2) | Moyen : table de partitions du disque en service modifiée ; sauvegarder les en-têtes LUKS avant |
| D10 | Étape 7 : déplacer `vgubuntu-root` sur le NVMe par `pvmove` (PV NVMe chiffré ajouté à `vgubuntu`, initramfs qui l'ouvre), puis `/boot` | `sda` : environ 11 Gio/jour, `Wear_Leveling_Count` 33 | Plus aucune écriture sur le SSD usé ; `/` sur le NVMe (1 956 contre 451 Mo/s en lecture) | Élevé : racine et initramfs ; sauvegarde complète et clé d'escrow avant ; après D2 et D9 |
| D11 | Étape 6 : poser les alertes SMART dans `nabla-compose` ([runbook](runbook-storage-nvme.md), § 2) | `sda` à 33, `sdc` à 32 178 h ; aucune alerte en place | Remplacement anticipé au lieu de subi | Nul |
| D12 | Restic : vérifier le 14/11 la première sauvegarde après la bascule (`restic snapshots --latest 1`), puis décider d'y ajouter `~/Documents`, `~/Backups` et `~/Dropbox` | 4 dossiers de `~` sauvegardés sur 156 Go | Données personnelles avec au plus 24 h de perte | Dépôt plus gros sur TrueNAS, sauvegarde plus longue |

Décisions de l'opérateur le 13/11 : D1, D2, D6 et D11 acceptées.

- D1 **appliquée le 13/11** : `chattr +i` sur le point de montage vide de `/home` sur `/`, posé à
  travers un `mount --bind /` temporaire, retiré aussitôt. Testé avant sur un dossier de `/data` :
  l'écriture est refusée et le montage par-dessus fonctionne. Le retour arrière du
  [runbook](runbook-storage-nvme.md) § 1 commence désormais par `chattr -i`.
- D2 : à faire le 20/11, comme prévu, après une sauvegarde Restic réussie depuis la bascule.
- D11 **déployée le 13/11** : voir l'étape 6.
- D6 **appliquée le 13/11 à 18:20** : `docker builder prune` (25,3 Go), 20 images de registre
  sans conteneur (linters, Prometheus, Alertmanager, images de base) et 3 anciennes versions sans
  tag supprimées ; `/docker` de 101 à 70 Go utilisés (75 → 51 %, 67 Go libres). Gardées : les
  images construites en local, qu'on ne peut pas retélécharger :
  `nabla/ansible-jenkins-slave-docker:node26-test` et `:resolute-test` (21,4 Go, une autre
  session travaillait sur `:runner-test` à ce moment-là) et les 11 tags `bower-sample` (6,7 Go).

Pas retenu : `noatime` (écarté le 9/11), ordonnanceur `none` sur `sda` (SSD SATA peu chargé
désormais), secteurs LUKS de 4 Kio (réchiffrer 382 Go pour un gain CPU marginal, avec un risque
de perte en cas de coupure).

## 18 novembre 2026 — retrait de pfSense

Le Netgate 1100 ne redémarre plus après trois tentatives : il a été retiré, et la Freebox remise
en mode routeur après une réinitialisation usine. Détail et commandes :
[architecture DNS, section 0](homelab-split-dns-architecture.md).

Fait le 18/11 sur la workstation (`TESTED` par lecture runtime, rien de commité) :

- profil `Wired eno1` recréé (renommage du profil « Freebox », l'ancien ayant été supprimé par
  erreur), DNS du lien `172.17.0.24` (Pi-hole sur TrueNAS) avec `~int.albandrieu.com`, DNS IPv4 et
  IPv6 annoncés ignorés ;
- adresse statique `172.17.0.57/24` ajoutée à côté du bail Freebox `192.168.1.x` : TrueNAS
  (`172.17.0.24`, IP fixe) et les automontages NFS de `/media` répondent de nouveau ;
- DNS global de `systemd-resolved` : `172.17.0.1` remplacé par Quad9 (copie
  `/etc/systemd/resolved.conf-2026-11-18`) ;
- contrat du rôle : `workstation_split_dns_resolver` passe à `172.17.0.24` (defaults, gardes des
  tâches, dispatcher NTA, gabarit, scripts de diagnostic, politique `home-desktop`, tests) ;
  dispatcher redéployé dans `/etc/NetworkManager/dispatcher.d/` ; 435 tests verts ;
- relevé : NTA `int.albandrieu.com` posée sur `eno1`, `cloudflare.com` authentifié DNSSEC,
  `defectdojo.int.albandrieu.com` → `172.17.0.24` via NSS, Internet joignable.

Reste à faire :

1. Fait le 18/11 : la Freebox refusant toute adresse LAN hors de `192.168.x.x` (`invalid_gateway_ip`),
   le Netgear R7000 reprend `172.17.0.1` derrière elle. La workstation a la réservation DHCP `.57` et
   la passerelle `172.17.0.1`, TrueNAS sort de nouveau sur Internet. Administration du R7000 :
   `https://172.17.0.1/start.htm` (la racine redirige vers `routerlogin.com` et échoue).
2. Comprendre pourquoi `ipv4.dns` et `ipv4.addresses` du profil `Wired eno1` ont été vidés une fois le
   18/11 (remis à la main) ; garder la même adresse `.57` en statique dans le profil.
3. Compléter les enregistrements locaux de Pi-hole (`grafana.int.albandrieu.com` ne répond pas).
4. Restes de pfSense à retirer ou réorienter : `scripts/diagnose-wifi-path.py` (contrôles propres à
   pfSense), `stabilize_apache_probe_source: 172.17.0.1` dans `playbooks/stabilize-workstation.yml`,
   le commentaire de `tasks/services.yml`, et les entrées `172.17.0.x` de `/etc/hosts`.

## CRYPTO-01 / H13 — SSH et crypto-agilité (07/12)

- Inventaire de clés publiques du compte courant et clés hôte : `python3 scripts/audit-ssh-crypto.py` ; option `--strict` pour la gate locale, `--include-fingerprints` uniquement vers fichier privé 0600. Aucune clé privée, aucun agent, aucun scan réseau. Périmètres multi-comptes, GitHub, clés centralisées et certificats CA à compléter.
- Politique candidate [sshd-crypto-policy.conf](../files/sshd-crypto-policy.conf) : refus des algorithmes legacy et RSA < 3072 (choix local, distinct de PQC). Ne pas installer ni démarrer sshd : il est volontairement arrêté/masqué. Comparer `sshd -T` et les Match effectifs, accès console et secours, validation `sshd -t`, déploiement Ansible explicite puis tests négatifs sur canari, rollback et vérification de l'état masqué.
- OpenSSL Ubuntu : contrôler MinProtocol et SECLEVEL par consommateur, ne pas appliquer globalement sans recette TLS/Restic/NFS/GitHub. Préférer PQ KEX hybride ; ne pas révoquer les clés FIDO2. [Politique H13](https://github.com/AlbanAndrieu/nabla-compose/blob/master/docs/security/homelab-crypto-agility-audit.md).
- Cible CBOM et jointure catalogue V2 chez Compose ; pas de publication de l'inventaire brut. Runtime, L2/L3 et enforcement effectif NOT_RUN.

## H13 / SAST-01 — audit des sources sur Workstation (08/12)

**24/12** : premier audit reçu sur le poste, sans réseau ni accès au HOME (`mise run source-audit`). Corpus synthétique 11/11 ; dépôt réel : 10 signalements revus, aucun à corriger. Reste l'envoi au collecteur central, NOT_RUN sans SSH ([preuves et recettes](../openspec/changes/receive-source-audit-h13/tasks.md#recettes-de-reprise)).

P1, après prérequis OS : utiliser le [contrat commun SARIF / pilote Compose #559](https://github.com/AlbanAndrieu/nabla-compose/pull/559) pour scanner uniquement des clones Git jetables de code autorisé, avec binaire et corpus épinglés/revus; aucune installation automatique, aucun scan de HOME, système, secrets, carte, documents, ni changement OS ou sudo. Garder les gates Ansible et rapports hôte séparés. Fournir preuves source-only et reçu privé au collecteur central; réception avec cas synthétiques vulnérable/corrigé/régression/interruption et garde de confidentialité. L2/L3, installation et recette hôte NOT_RUN.

Cible « Renovate du code source » : [OASIS SARIF 2.1.0 Errata 01](https://docs.oasis-open.org/sarif/sarif/v2.1.0/sarif-v2.1.0.html) et [schéma officiel épinglé](https://github.com/oasis-tcs/sarif-spec/blob/1742a253eb654bf8a4ed7c60eaef7412b2c23553/sarif-2.1/schema/sarif-schema-2.1.0.json) privilégiés pour rapports SAST, baselines et fixes. Réception P1 : fournir scanner et schéma officiels vérifiés dans la sandbox, sans installation implicite; comparer deux commits via `validate`/`baseline` du CLI Compose, vérifier les quatre états (`absent` ≠ résolu). Favoriser les fixes SARIF déterministes, sinon IA locale via la factory; révision, test Ansible négatif, rescan indépendant et Draft avant revue. Ne jamais corriger l'OS/HOME actif. Mesurer couverture, âge et candidats validés via le central; runtime NOT_RUN.

### CRYPTO-03 — accélération SSH/PQC (14/12/2026)

- Le profil candidat moderne retire tous les MAC HMAC-SHA1 côté SSH, sans
  toucher au protocole OTP YubiKey ni aux signatures RSA-SHA2. Le nouveau
  profil `files/sshd-pqc-strict.conf` est une **alternative exclusive**,
  avec ML-KEM hybride en tête, sntrup hybride en compatibilité, AES256-GCM
  / ChaCha20-Poly1305 et SHA2-ETM. Ne pas cumuler les deux fichiers :
  OpenSSH retient la première valeur. Ne pas installer ni démarrer sshd
  sur cette workstation volontairement masquée.
- `python3 scripts/check-ssh-pqc-capabilities.py` contrôle les capacités
  du binaire SSH local via ssh -Q, sans réseau ni lecture de secrets.
  Un résultat positif ne prouve ni le serveur, ni la configuration effective,
  ni la négociation : ajouter `--effective <hôte>` (`ssh -G`, exécute les
  Match exec de la configuration) et `--negotiate <hôte>` (une connexion
  coupée avant l'authentification). Vérifier OpenSSH >= 9.9, les deux noms KEX, `ssh -G`
  pour les clients (sans Match exec non revu), et sur serveur canari
  `sshd -t`, `sshd -T -C ...`, ssh-audit, pqcscan et connexion réelle
  avec KEX hybride imposé. Préserver FIDO2 et une session de secours.
- Ne pas durcir le système OpenSSL global ni modifier PAM, service ou
  firewall sans recette. Reprendre inventaire public existant et transmettre
  les preuves privées vers H13 Compose. CODED ; tests et runtime NOT_RUN
  sur session API-only. Voir [CRYPTO-03 Compose](https://github.com/AlbanAndrieu/nabla-compose/pull/617).

## DAST agentique — décision du 20/12/2026

DAST-02 : [tâches OpenSpec](../openspec/changes/add-isolated-dast-worker/tasks.md). Préparation documentaire, runtime NOT_RUN. Extension H13/AISEC, PentAGI conditionné à H10/H04; ordre global inchangé. Ne pas rejouer les acquis ni dupliquer les tâches existantes. Strix prioritaire, ZAP/Nuclei conservés. Référence transverse : [portefeuille Compose](https://github.com/AlbanAndrieu/nabla-compose/blob/docs/agentic-dast-openspec/docs/roadmap-portfolio.md).

## CB-03 — Qualification GPU CyberBench (27/12/2026)

P0 préparation synthétique 8B, P1 20B/27B sous capacité prouvée. SPECIFIED ; mesure GPU, exécution locale et acceptation NOT_RUN. [OpenSpec — préflight et critères](../openspec/changes/add-cyberbench-workstation/tasks.md). Runner FastAPI CB-01, routes Compose CB-02 ; aucune réouverture des acquis W11/W16 ou W15/H04, aucune mutation OS ni connexion du guest au plan de confiance.
