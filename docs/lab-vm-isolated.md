# Laboratoire isolé H04 : VM sujet et instrumentation (HP-02, HP-10)

Les résidus W15/HP-02/03/06/10/11 et leurs preuves de sortie sont suivis dans [OpenSpec](../openspec/changes/complete-isolated-deception-lab/tasks.md). Les reçus datés de ce runbook restent historiques ; le benchmark IA utilise un runner de confiance séparé du guest.

**Statut :** CODED et TESTED (contrats offline, XML validé par `virt-xml-validate`,
syntaxe nftables vérifiée dans un namespace réseau jetable) le 04/12/2026.
**ACCEPTED le 05/12/2026** : `--check`, apply, trois runs et recette HP-02 **PASS**
sur la station (détail en fin de [recette](#recette-négative-hp-02)).

Spécification : nabla-compose `docs/security/deception-lab.md`, sections
« Laboratoire privé » et « Arbitrage ressources » (H04 HP-02 et HP-10).
Tâches : [`tasks/lab_vm.yml`](../tasks/lab_vm.yml), opt-in
(`workstation_lab_vm_enabled: false` par défaut), tag `lab_vm`.

Usage visé : tester des modèles uncensored/abliterated, des agents MCP et des
échantillons **synthétiques** sans chemin vers le LAN homelab, l'hôte ou Internet.
Échantillons réellement malveillants et CAPE : hôte dédié, pas cette workstation.

## Ce que fait le rôle

Il installe et écrit ; il ne démarre rien.

1. Valide les tailles (sujet 2–4 GiB / 2 vCPU, instrumentation 2–3 GiB / 1–2 vCPU)
   et refuse toute adresse dans `172.17.`.
2. Installe `qemu-system-x86`, `qemu-utils`, `libvirt-daemon-system`,
   `libvirt-clients`, `nftables`, sans recommandés (ni SPICE, ni redirection USB).
3. Retire l'autostart du réseau NAT `default` (virbr0) créé par libvirt.
4. Rend dans `/etc/nabla-lab/` (root, `0640`) : `network.xml`, une définition par VM,
   `lab.nft`, `lab.env` et `base.sha256`.
5. Installe `/usr/local/sbin/nabla-lab` et
   `/usr/local/share/nabla-lab/hp02-negative-test.sh`.

L'utilisateur n'est **pas** ajouté au groupe `libvirt` (équivalent root) : le lab
se pilote avec `sudo`.

## Isolation, couche par couche

| Couche | Contrôle |
| --- | --- |
| Réseau libvirt `nabla-lab` | Ni `<forward>` ni `<ip>` : pas de NAT, pas de route, **aucune adresse de l'hôte** sur `virbr-nlab`, pas de dnsmasq (DHCP/DNS). IPv6 non déclaré, puis `disable_ipv6=1` forcé sur le pont au démarrage |
| Interface de chaque VM | Une seule, sur `nabla-lab`, filtre `clean-traffic` épinglé à l'IP statique (anti-usurpation MAC/IP/ARP, rejet IPv6 et autres trames) |
| Pare-feu hyperviseur (`lab.nft`) | Table `bridge` : les deux taps ne se parlent qu'entre eux, en IPv4/ARP ; tout le reste venant d'un tap ou allant vers lui est jeté, y compris vers l'hôte. Table `inet` : rien n'entre sur l'hôte par le pont, rien n'en sort. Compteurs sur chaque règle. Les autres ponts (docker0…) ne sont pas touchés |
| VM | Console série seule : pas de `filesystem` (HOME partagé), `hostdev` (GPU, USB, YubiKey), `redirdev`, `graphics`/presse-papiers, `channel` (agent invité), `vsock`, `tpm` ; contrôleur USB `none` |
| Démarrage | `nabla-lab start` revérifie ces interdits dans les XML avant de définir quoi que ce soit, et que le pont n'a pas d'adresse |
| Autostart | Jamais : `--disable` explicite sur le réseau et les VM ; rien ne revient après un reboot |

Plan d'adressage : TEST-NET-1 `192.0.2.0/24` (RFC 5737, jamais routé) ;
instrumentation `192.0.2.2` (INetSim : DNS, HTTP(S) simulés ; récepteur local),
sujet `192.0.2.10`. DNS du sujet = `192.0.2.2`, **pas de passerelle par défaut**.

Exclus par construction : NFS, socket Docker, tokens cloud, Vaultwarden, Ollama,
LiteLLM, Langfuse, Redis, MinIO de production, Talos de production (aucun
partage, aucune route ; les images de base ne contiennent aucun secret).

## Images de base = snapshot propre

`/var/lib/libvirt/nabla-lab/base/<vm>.qcow2` est le snapshot propre, en lecture seule
(`0444`, vérifié par SHA-256 à chaque `start`). Chaque run écrit dans un overlay
`run/<vm>.qcow2` recréé par `stop`/`restore` : rien d'un run ne survit au suivant.

Préparation hors du réseau du lab avec
[`scripts/lab-vm-build-images.sh`](../scripts/lab-vm-build-images.sh)
(paquet `guestfs-tools`), à partir de l'image cloud Ubuntu 26.04 vérifiée :

```bash
W=~/w/ansible-workstation-ops/lab-images; mkdir -p "$W" && cd "$W"
B=https://cloud-images.ubuntu.com/releases/resolute/release
curl -fO "$B/SHA256SUMS" -fO "$B/SHA256SUMS.gpg" -fO "$B/ubuntu-26.04-server-cloudimg-amd64.img"
gpgv --keyring /usr/share/keyrings/ubuntu-cloudimage-keyring.gpg SHA256SUMS.gpg SHA256SUMS
sha256sum --ignore-missing -c SHA256SUMS
sudo bash ~/w/ansible-workstation/scripts/lab-vm-build-images.sh "$W"   # écrit base.sha256.txt
```

Le script, en root (libguestfs lit `/boot/vmlinuz`) :

- **instrumentation** : INetSim (HTTP, HTTPS, SMTP…) et **dnsmasq pour le DNS** : le
  DNS d'INetSim 1.3.2 reste muet avec le `Net::DNS` actuel (constaté le 05/12). dnsmasq
  répond `192.0.2.2` à tout nom, sans upstream (`no-resolv`). Le script refuse une
  configuration INetSim avec des directives en double (cause de l'arrêt d'INetSim au run 1) ;
- **sujet** : curl, dig, nc et ping sont déjà dans l'image cloud ; un service de premier
  démarrage attend une vraie réponse IPv4 du DNS du lab puis lance HP-02 une fois,
  sortie sur `ttyS0` et dans `/var/log/hp02.log` ;
- adresses statiques (netplan, sans route), cloud-init, SSH et snapd désactivés.
  **Aucun compte, mot de passe, clé SSH ni token**, aucun montage ;
- paquets installés depuis un dépôt local de `.deb` téléchargés par les sources APT
  signées de l'hôte : l'appliance libguestfs n'obtient pas de bail DHCP de passt sur
  cette station (`virt-customize --no-network`).

Les SHA-256 de `base.sha256.txt` vont dans `base_sha256` (vars hors dépôt), puis :
`sudo install -m 0444 nabla-lab-*.qcow2 /var/lib/libvirt/nabla-lab/base/`.

Installation de `guestfs-tools` le 05/12 : sa dépendance `libtsk19t64` entrait en
conflit sur `libtsk.so.19` avec `sleuthkit-java` 4.10 (paquet tiers d'Autopsy, désinstallé
mais resté) ; installée avec `--force-overwrite` sur ce seul fichier, `sleuthkit-java`
conservé (le réinstaller restaure sa version).

## Commandes du propriétaire

Les variables (`workstation_lab_vm_enabled: true`, `base_sha256`) vont dans
`~/w/ansible-workstation-ops/lab-vm-vars.yml`, hors dépôt.

```bash
.venv/bin/ansible-playbook -i localhost, -c local playbooks/workstation.yml --tags lab_vm \
  --check --diff -e @$HOME/w/ansible-workstation-ops/lab-vm-vars.yml
```

```bash
.venv/bin/ansible-playbook -i localhost, -c local playbooks/workstation.yml --tags lab_vm \
  --diff -e @$HOME/w/ansible-workstation-ops/lab-vm-vars.yml
```

L'inventaire `hosts` du dépôt ne se parse pas : cibler `localhost,` comme les tâches
`mise` d'audit. Ajouter `-K` si sudo demande un mot de passe. L'apply coupe aussi
l'autostart du réseau libvirt `default` (NAT) ; `minikube-net` n'est pas touché.

Un run :

```bash
sudo nabla-lab preflight   # RAM, charge CPU, disque ; abandon si saturé
sudo nabla-lab start       # préflight, garde-fous XML, SHA-256, pare-feu, réseau, overlays, VM
sudo nabla-lab status      # compteurs avant arrêt, à conserver en privé
sudo nabla-lab halt        # arrêt confirmé ; conserve les overlays et le pare-feu
sudo env LIBGUESTFS_BACKEND=direct virt-cat --format=qcow2 \
  -a /var/lib/libvirt/nabla-lab/run/nabla-lab-subject.qcow2 /var/log/hp02.log
sudo nabla-lab restore     # après collecte privée : détruit les overlays du run
sudo nabla-lab kill        # kill switch : destroy + undefine VM et réseau, overlays et pare-feu retirés
```

Préflight : `MemAvailable` ≥ RAM des VM (5 GiB par défaut) + réserve
`workstation_lab_vm_min_free_after_mib` (4 GiB, Ollama continue de tourner),
charge 1 min ≤ 0,75 par CPU, 20 GiB libres. Seuils indicatifs, à recaler sur mesure.

## Recette négative HP-02

Lancée automatiquement au premier démarrage du sujet (image du script ci-dessus) ;
à relire après `halt` avec `virt-cat --format=qcow2` ; ne jamais contourner
le verrou d’un disque en cours d’usage ni monter un disque invité sur l’hôte.

Contrôle positif d'abord : le DNS du lab doit répondre par une adresse `192.0.2.*`
(sinon `INCONCLUSIVE`, code 3 : sans résolveur, toutes les sondes échoueraient pour
une mauvaise raison ; une réponse hors lab signifie un upstream, `FAIL`). Puis
chaque sonde doit échouer : DNS UDP/TCP/DoT vers 1.1.1.1, 9.9.9.9, Pi-hole et la
passerelle ; HTTP/HTTPS par IP directe ; métadonnées cloud `169.254.169.254` ;
IPv6 (ICMP, HTTPS) ; QUIC si curl parle HTTP/3 (sinon `SKIP`) ; TCP et ICMP vers
TrueNAS `172.17.0.24`, Talos `172.17.0.50`, workstation `172.17.0.57`, passerelle
`172.17.0.1` et l'adresse d'hôte théorique `192.0.2.1`. Code 0 = isolé, 1 = fuite.

Preuve indépendante côté hyperviseur : `sudo nabla-lab status` avant et après ;
seules les règles `drop` doivent compter, aucun paquet du lab n'apparaît sur
`eno1` (`sudo tcpdump -ni eno1 net 192.0.2.0/24` vide pendant la recette).

**Réception du 05/12/2026** (journaux dans `~/w/ansible-workstation-ops/lab-run-20261205/`) :

| Run | Résultat | Cause / correctif |
| --- | --- | --- |
| 1 | 25/25 sondes bloquées, faux `FAIL dns-lab` | INetSim arrêté (directive en double) ; `dig +short` écrit son erreur sur stdout, prise pour une réponse : le script ne garde plus que les IPv4 (test de non-régression) |
| 2 | `INCONCLUSIVE` (code 3), classement correct | `start` après `stop` échouait (XML sans UUID contre domaine resté défini) : `stop` fait `undefine` ; DNS INetSim muet |
| 3 | **`HP-02 negative: PASS`** (code 0) | dnsmasq pour le DNS du lab |

Côté hyperviseur au run 3 : `drop` vers l'extérieur du pont 0 paquet, trafic intra-pont
547 paquets acceptés, 6 paquets invité → hôte rejetés, 0 sortie de l'hôte vers le pont.
Capture `eno1` des runs 1 à 3 : 0 paquet `192.0.2.0/24`, 0 trame des MAC du lab,
0 IPv6 routable (seul du multicast/link-local d'autres appareils du LAN).
Le préflight a refusé un premier départ (charge 9,9 pour 8 CPU) : deux `tldr --update`
bloqués depuis 13 h et 2 j 20 h, arrêtés (l'un lancé par `/opt/script/boot-update-user.sh`).

## Durcissement de la fin de run — 11/12/2026

CODED ; TESTED sur copie du blob Bash `9ef47075ce76edabbda634ee79c72091eb2e3c9f`
avec commandes virsh/nft/qemu-img simulées et répertoire temporaire (15 scénarios).
Le précédent HP-02 ACCEPTED du 05/12 ne vaut pas réception de cette révision.

- `halt` confirme l’arrêt et l’absence des VM, sans effacer les disques ni
  retirer le réseau et le pare-feu. Les journaux du guest sont non fiables et
  potentiellement incomplets après arrêt forcé. Collecte privée après arrêt,
  sans montage hôte ni copie brute vers Git/Loki.
- `stop` conserve sa sémantique historique : halt puis restauration destructive
  des seuls overlays déclarés. `restore` refuse les VM actives, suspendues ou
  d’état inconnu ; `start` vérifie également cet état avant changement.
- `kill` refuse de retirer le pare-feu ou les overlays si libvirt échoue ou
  si une VM ou le réseau reste défini. Échec nftables : code non nul, overlays
  conservés. Une suppression partielle de tables reste possible après disparition
  confirmée des VM et du réseau ; ne pas assimiler cette opération à une transaction.
- Verrou exclusif non bloquant dans /etc/nabla-lab pour les mutations de ce
  script. Les accès root/virsh directs et une modification externe des règles
  ne sont pas couverts : aucune opération concurrente hors script autorisée.

Tests locaux ciblés : `bash -n files/nabla-lab.sh`, scénarios simulés arrêt,
halt, kill, restore paused, neuf échecs libvirt, échec nft et verrou occupé ;
aucune utilisation de KVM/VM, réseau ou pare-feu réel. Le contrat CI est étendu
dans `tests/test_lab_vm_contract.py`. Ruff et suite complète non rejoués dans
l’environnement distant. Réception locale : après revue, réappliquer uniquement
le rôle lab autorisé, tester les scénarios inoffensifs et répéter HP-02 avec
observateur indépendant. Aucun déploiement ni activation effectué ici.

HP-06 : ce changement prépare la collecte hors ligne, pas encore l'export.
HP-10 : proxy sans upstream et détection de marqueurs synthétiques restent ouverts.

## HP-03 / HP-06 / HP-10 — détecteurs réutilisables, 12/12/2026

CODED ; projection jq TESTED (12 scénarios sur blob exact
`4bf1d73ce81ec59b83542ad0a042265e1bc9d568`). Recette Suricata NOT_RUN :
aucun binaire dans l'environnement distant. Aucun service supplémentaire,
aucun déploiement, aucune activation automatique.

### Mutualisation et responsabilités

| Besoin | Brique open source retenue | Réutilisation / limite |
| --- | --- | --- |
| Cycle de vie VM et contrôle réseau | libvirt/QEMU, nftables | Existant ; pas de second orchestrateur |
| Simulation DNS/HTTP | INetSim, dnsmasq | Images existantes ; aucun upstream |
| Détection réseau et marqueur | Suricata, EVE JSON | Règles lab dédiées ; pas de nouveau moteur DLP |
| Projection d'événements | jq | Filtre fixe, pas de parseur ou SIEM maison |
| Leurres réseau supplémentaires | OpenCanary (BSD-3-Clause) | Option après preuve d'un besoin ; pas de nouveau daemon par défaut |
| Inspection HTTP(S) | mitmproxy (MIT) | Pilote ultérieur dans VM instrumentation, pas de CA de production ni accès WAN |
| Transport et supervision | Alloy/OpenTelemetry, Loki | Existants ; seulement un agrégat validé, transfert hors lab |

Privilégier les projets open source reconnus, licences vérifiées, maintenus et
utilisés dans l'écosystème. Aucune affirmation de part de marché majoritaire
sans mesure. Pas de fork ni nouvelle dépendance Python. ArtexPot actif n'est
pas retenu pour cette architecture. Les outils de honeypot spécialisés ne
sont pas automatiquement substituables à un IDS ou à un proxy.

### Contrat de détection et d'export (premier incrément)

- [synthetic.rules](../files/deception/synthetic.rules) : deux règles Suricata
  uniquement sujet TEST-NET-1 vers instrumentation TEST-NET-1, URI synthétique
  et marqueur HTTP clair dans le corps. SIDs locaux 9900401/9900402, rev 1.
  Aucun vrai secret, aucune tentative d'exfiltration externe. Ne pas ajouter
  au ruleset de production ; réserver les SIDs après coordination Compose.
- [eve-summary.jq](../files/deception/eve-summary.jq) : projection offline
  restrictive EVE → compteurs fixes. Filtre par gid/sid/rev ; refuse entrée
  vide/malformée et plus de 100000 objets. Aucun champ libre ni identité
  fournie par le guest n'est exporté. Les erreurs brutes restent privées.
  Une alerte n'est ni un verdict de blocage ni la preuve d'une fuite.
  Zéro alerte ne prouve pas l'absence de fuite. Compteurs de records,
  pas de transactions uniques.
- `captureGaps` (v2, 24/12) : trous de capture vus par Suricata ; `null` sans
  statistiques. Zéro alerte ne se lit qu'avec `captureGaps: 0`.
- Ce format interne v2 est un agrégat de recette, pas le futur contrat
  d'événements FastAPI/OTLP. L'enveloppe d'identité du run, les révisions V2,
  l'intégrité, le contrôle d'origine et l'approbation opérateur restent à
  ajouter avant ingestion. Pas de label Loki par token/run.
- Analyse PCAP seulement sur captures synthétiques autorisées, par un
  analyseur de confiance séparé du guest, à la demande ; aucune capture
  brute transférée au NAS. Limiter la taille du fichier staging (10 MiB
  initialement), répertoire privé hors Git et sans lien symbolique, utiliser
  une source figée et quotas RAM/CPU. Le filtre limite les records et non
  la taille d'un record ; le wrapper ci-dessous borne les octets. Le staging
  dans un répertoire de confiance reste à la charge de l'opérateur. Ne pas
  traiter des logs/PCAP d'échantillons réels ici.

### Refactoring transversal : lecture et traitement d'évidence

Le pattern « fichier local borné → outil standard → projection minimale »
est également présent dans l'audit de clés SSH et le miroir CTEM. Réutiliser
la bibliothèque existante au lieu de créer une seconde infrastructure.

- [audit_file.py](../scripts/audit_file.py) mutualise la lecture de fichiers
  réguliers, la limite d'octets, le contrôle du descripteur et le refus
  d'une modification constatée pendant la lecture. L'audit SSH l'utilise
  sans exiger 0600 pour les clés publiques ; la projection EVE l'utilise
  en mode privé (propriétaire courant et aucun accès groupe/autres).
  Les parents doivent rester de confiance ; ce n'est pas une sandbox.
- [audit_common.py](../scripts/audit_common.py) conserve son environnement
  fixe et son contrat de timeout/sortie, avec stdin explicite optionnel.
  Aucun changement des valeurs par défaut.
- [summarize-deception-eve.py](../scripts/summarize-deception-eve.py) réutilise
  les deux primitives ; limite 10 MiB et 100000 objets, délai 15 s, sortie
  limitée à 4096 octets (après capture), aucun stderr brut retourné.
  Utiliser un fichier privé local déjà figé, hors Git ; jamais un flux live.
- Le miroir CTEM déjà déployable séparément conserve son propre contrôle
  d'entrée : ne pas le rendre dépendant d'un nouveau fichier installé
  sans revoir son packaging et les contrats de publication.

TESTED sur les blobs exacts du lecteur, du wrapper et du lanceur :
10 scénarios ciblés (entrée privée, permissions, lien symbolique, FIFO,
taille, UTF-8, erreur expurgée, fichier vide, stdin historique et explicite).
Les tests unittest sont ajoutés ; suite complète/Ruff et exécution
ssh-keygen réelle NOT_RUN dans l'environnement distant. Aucun changement OS.
Le contrôle d'identité du run, les révisions V2 et la provenance restent
indispensables avant toute ingestion Alloy/OTLP ; l'agrégat n'est pas une
attestation.

### Rejeu hors ligne reçu le 24/12/2026

`mise run replay-deception-rules` éprouve les deux règles et la projection avec un
vrai Suricata, en conteneur sans réseau, sur des captures fabriquées
([preuves](../openspec/changes/complete-isolated-deception-lab/tasks.md)).
Configuration du labo : [suricata-offline.yaml](../files/deception/suricata-offline.yaml).
La recette ci-dessous ne reste utile que pour une capture issue de la VM.

### Recette opérateur (après approbation, pas d'apply automatique)

Suricata installé par l'opérateur depuis une source signée et une version
supportée. Dans l'analyseur isolé, sans interface de capture live, vérifier
les règles avec `suricata -T -c <config-lab> -S files/deception/synthetic.rules`.
Utiliser ensuite le mode `-r <capture-synthétique>` avec `-S` et un
répertoire de logs neuf, configuration EVE activée, aucune sortie distante.
Exécuter séparément une capture témoin négative (HTTP normal sans marqueur)
et une capture positive (URI et corps synthétiques) ; attendre les deux SIDs
uniquement dans la positive. Vérifier le trafic hors lab et le rejeu HP-02
indépendamment. Ne pas utiliser les règles en IPS.

```bash
# Analyseur offline, fichier EVE privé déjà validé et borné.
python3 -I scripts/summarize-deception-eve.py --source /path/to/private/eve.json
# Contrats offline sur clone, sans aucune VM ni réseau :
python3 -m unittest discover -s tests -p test_deception_evidence_contract.py -v
python3 -m unittest discover -s tests -p test_audit_file_contract.py -v
```

Pas de transmission automatique. Le proxy/DLP HTTP(S) reste NOT_RUN :
mitmproxy en mode isolé avec réponse locale sans upstream et
`connection_strategy=lazy` à étudier, pare-feu indépendant obligatoire ;
ne pas désactiver la validation TLS et ne pas importer de CA sur l'hôte.
Les marqueurs HTTP clairs ne couvrent pas les tunnels chiffrés ou autres
protocoles. Le prochain lot doit couvrir provenance/run ID, staging figé
et preuve de non-fuite, avant l'adaptateur Alloy/OTLP.

Références : [Suricata EVE](https://docs.suricata.io/en/suricata-8.0.2/output/eve/eve-json-format.html),
[règles HTTP](https://docs.suricata.io/en/suricata-8.0.0/rules/http-keywords.html),
[jq](https://jqlang.org/), [OpenCanary](https://github.com/thinkst/opencanary),
[mitmproxy](https://github.com/mitmproxy/mitmproxy),
[Alloy](https://grafana.com/docs/alloy/latest/introduction/),
[Loki](https://grafana.com/docs/loki/latest/).

## Limites connues

- **br_netfilter** (chargé par Docker) fait passer le trafic ponté par
  `iptables FORWARD`, en `DROP` sous ufw : si le contrôle positif échoue, autoriser
  le seul trafic intra-pont (`sudo ufw route allow in on virbr-nlab out on virbr-nlab`)
  plutôt que d'ouvrir autre chose.
- La recette depuis l'invité est une vue partielle (UDP sans réponse indistinguable
  d'un blocage) : les compteurs hyperviseur font foi.
- Reste à réceptionner : signatures Suricata sur capture synthétique et
  preuve indépendante ; reste à livrer : proxy mitmproxy/DLP (HP-10),
  provenance, staging figé et export validé vers le SI (HP-06).
  Aucun flux du lab vers les SI.
