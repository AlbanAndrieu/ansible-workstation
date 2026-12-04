# Laboratoire isolé H04 : VM sujet et instrumentation (HP-02, HP-10)

**Statut :** CODED et TESTED (contrats offline, XML validé par `virt-xml-validate`,
syntaxe nftables vérifiée dans un namespace réseau jetable) le 04/12/2026.
`--check`, apply, démarrage et recette HP-02 : **NOT_RUN**.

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

Préparation, **à faire par toi**, hors du réseau du lab (exemple à partir de
l'image cloud Ubuntu 26.04) :

```bash
sudo install -d -m 0711 /var/lib/libvirt/nabla-lab/base
cd /var/lib/libvirt/nabla-lab/base
# Instrumentation : INetSim répond à tout, sans upstream (dns_default_ip 192.0.2.2).
sudo virt-customize -a nabla-lab-instrumentation.qcow2 --install inetsim,auditd \
  --run-command "sed -i 's/^#\?service_bind_address.*/service_bind_address 192.0.2.2/; s/^#\?dns_default_ip.*/dns_default_ip 192.0.2.2/' /etc/inetsim/inetsim.conf"
# Sujet : outils de la recette et script HP-02.
sudo virt-customize -a nabla-lab-subject.qcow2 --install curl,bind9-dnsutils,netcat-openbsd,iputils-ping \
  --copy-in /usr/local/share/nabla-lab/hp02-negative-test.sh:/usr/local/bin
sha256sum nabla-lab-*.qcow2   # à reporter dans base_sha256 (host_vars, hors dépôt)
```

Adresses statiques (netplan, sans `routes`), console série (`console=ttyS0`) et compte
local à configurer dans les mêmes images. Aucune clé SSH, aucun token, aucun montage.

## Commandes du propriétaire

Les variables (`workstation_lab_vm_enabled: true`, `base_sha256`) vont dans
`~/w/ansible-workstation-ops/lab-vm-vars.yml`, hors dépôt.

```bash
ansible-playbook -i hosts playbooks/workstation.yml --tags lab_vm --check --diff -K \
  -e @$HOME/w/ansible-workstation-ops/lab-vm-vars.yml
```

```bash
ansible-playbook -i hosts playbooks/workstation.yml --tags lab_vm --diff -K \
  -e @$HOME/w/ansible-workstation-ops/lab-vm-vars.yml
```

Un run :

```bash
sudo nabla-lab preflight   # RAM, charge CPU, disque ; abandon si saturé
sudo nabla-lab start       # préflight, garde-fous XML, SHA-256, pare-feu, réseau, overlays, VM
sudo virsh console nabla-lab-subject
sudo nabla-lab status      # état des VM et compteurs du pare-feu
sudo nabla-lab stop        # arrêt et restauration du snapshot propre
sudo nabla-lab kill        # kill switch : destroy + undefine VM et réseau, overlays et pare-feu retirés
```

Préflight : `MemAvailable` ≥ RAM des VM (5 GiB par défaut) + réserve
`workstation_lab_vm_min_free_after_mib` (4 GiB, Ollama continue de tourner),
charge 1 min ≤ 0,75 par CPU, 20 GiB libres. Seuils indicatifs, à recaler sur mesure.

## Recette négative HP-02

Depuis la VM sujet, INetSim démarré sur l'instrumentation :

```bash
sudo hp02-negative-test.sh
```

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
