# Laboratoire isolé H04 : VM sujet et instrumentation (HP-02, HP-10)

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

## Limites connues

- **br_netfilter** (chargé par Docker) fait passer le trafic ponté par
  `iptables FORWARD`, en `DROP` sous ufw : si le contrôle positif échoue, autoriser
  le seul trafic intra-pont (`sudo ufw route allow in on virbr-nlab out on virbr-nlab`)
  plutôt que d'ouvrir autre chose.
- La recette depuis l'invité est une vue partielle (UDP sans réponse indistinguable
  d'un blocage) : les compteurs hyperviseur font foi.
- Pas encore livrés : proxy Squid/mitmproxy et DLP sur marqueurs (reste de HP-10),
  Zeek/Suricata EVE hors ligne sur le pont, export d'événements expurgés par
  collecteur indépendant (HP-06). Aucun flux du lab vers les SI.
