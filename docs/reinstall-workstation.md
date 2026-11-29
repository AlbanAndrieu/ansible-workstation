# Réinstaller la workstation depuis la clé USB

La clé (Verbatim STORE N GO 32 Go) contient l'ISO officielle **Ubuntu 26.04.1 Desktop**,
signature vérifiée et écrite telle quelle, donc Secure Boot intact. Une partition `CIDATA` porte
l'autoinstall rendu par [`playbooks/install-media.yml`](../playbooks/install-media.yml). C'est le
**seul** autoinstall : pas d'`autoinstall.yaml` à la racine de la clé, ni sur la ligne de commande.

**Aucun secret sur la clé.** L'identité et le disque restent demandés à l'écran. Les données ne
sont pas sur la clé, elles sont dans Restic sur TrueNAS ; le mot de passe Restic est dans
Vaultwarden (élément `restic workstation`), et la YubiKey et les PIN restent avec toi.

## Les disques : ce qu'on efface, ce qu'on garde

| Disque | Modèle, n° de série | Contenu | Réinstallation |
|---|---|---|---|
| `sda` 465,8 Go | Samsung SSD 860, `S4HBNF0MA03587N` | ESP, `/boot`, `/` (LUKS `sda3_crypt` + LVM `vgubuntu`) | **Effacé** |
| `nvme0n1` 953,9 Go | Samsung SSD 970 PRO, `S5JXNS0R502322V` | `/home` et `/data/models/ollama` (LUKS `nvme2_crypt`/`nvme5_crypt`, LVM `vg-nvme-crypt`), `/workspace` (LVM non chiffré), `/docker` | **Gardé** |
| `sdb` + `sdc` 1,8 To | Seagate ST2000DM008, `ZFL8X7CP` + `WFL2X890` | `/data` (LVM RAID1 `vg-sata`) | **Gardé** |

Deux cas :

- **A. Seul le système est à refaire** (cas normal) : on réinstalle sur `sda`, puis on rebranche
  `/home`, `/workspace`, `/data` et `/docker`. Les dotfiles et le workspace sont toujours là.
- **B. Perte du NVMe** : tout ce qui suit, plus « Dotfiles » et « Workspace » ci-dessous.

⚠️ **`/home` ne se déverrouille qu'avec `/etc/cryptsetup-keys.d/nvme_crypt.key`**, un fichier
stocké sur `sda`, donc effacé à la réinstallation. Chaque volume LUKS du NVMe n'a **qu'un seul
slot**, celui de ce fichier. Il en existe deux copies : dans Restic (vérifiée identique le
29/11/2026) et dans Vaultwarden (note `luks workstation nvme home`, champ `NVME_CRYPT_KEY_BASE64`,
qui déverrouille bien les deux volumes, testé le 29/11/2026). Avant toute réinstallation, ajoute
une phrase de passe de secours (à faire par toi) :

```bash
sudo cryptsetup luksAddKey --key-file /etc/cryptsetup-keys.d/nvme_crypt.key /dev/nvme0n1p2
sudo cryptsetup luksAddKey --key-file /etc/cryptsetup-keys.d/nvme_crypt.key /dev/nvme0n1p5
```

## Avant de réinstaller (ancien système encore en marche)

1. Mettre la capture à jour et la pousser sur GitHub : `files/etc` et `files/packages`
   ([capture](workstation-configuration-capture.md)).
2. Lancer une sauvegarde et la vérifier :
   `sudo systemctl start restic-backup.service`, puis `systemctl show restic-backup -p Result`.
3. Vérifier que le mot de passe Restic de Vaultwarden ouvre le dépôt :

   ```bash
   bw list items --search restic | jq -j '[.[] | select(.name == "restic workstation")][0].login.password' \
     | restic -r /media/backup/workstation --password-file /dev/stdin snapshots --latest 1 --no-lock
   ```

4. Pousser chaque dépôt du workspace. Les dossiers qui ne sont pas des dépôts Git ne sont **pas**
   sauvegardés, par exemple `nabla-ops` (5,7 Go) et `*-ops`. Copie-les sur TrueNAS si tu en as besoin.
5. Ajouter la phrase de passe LUKS de secours (ci-dessus).

## Fabriquer ou mettre à jour la clé

```bash
cd /data/iso && curl -fsSLO https://releases.ubuntu.com/26.04.1/SHA256SUMS \
  -O https://releases.ubuntu.com/26.04.1/SHA256SUMS.gpg \
  -O https://releases.ubuntu.com/26.04.1/ubuntu-26.04.1-desktop-amd64.iso
# Vérification seule : signature, SHA256, autoinstall et clé cible.
ansible-playbook playbooks/install-media.yml -e install_media_device=/dev/disk/by-id/usb-Verbatim_STORE_N_GO_231834753631201-0:0
# Écriture : efface toute la clé.
ansible-playbook playbooks/install-media.yml -e install_media_device=/dev/disk/by-id/usb-Verbatim_STORE_N_GO_231834753631201-0:0 \
  -e install_media_apply=true -e install_media_apply_approved=true
```

Le playbook refuse tout chemin qui n'est pas un disque entier `/dev/disk/by-id/usb-*`, amovible et
de 128 Gio au plus.

## Installer Ubuntu sur `sda`

1. Démarrer sur la clé (F12 au démarrage). L'installateur saute la langue, le clavier `fr` et le
   fuseau `Europe/Paris`, puis s'arrête sur **Disk setup**.
2. Choisir **Erase disk and install Ubuntu**, puis **Encrypt with a passphrase** (LUKS + LVM, comme
   avant). Ne jamais choisir le chiffrement matériel par TPM : il lierait le disque à cette carte
   mère. Si l'installateur demande le disque, prendre **Samsung SSD 860 (465,8 Go)**.
3. Créer le compte `albandrieu` : c'est le premier utilisateur, donc UID 1000, comme avant. Les
   fichiers de `/home` et de `/workspace` lui appartiendront de nouveau.
4. Sur **Review your choices**, vérifier que *Installation disk* est le disque de 465,8 Go. Sinon,
   **Back**. Rien n'est écrit avant le clic sur **Install**.
5. Avec du réseau, l'installateur clone ce dépôt dans `/opt/ansible-workstation`. Sinon, après le
   premier démarrage :
   `sudo git clone https://github.com/AlbanAndrieu/ansible-workstation.git /opt/ansible-workstation`.
   L'installation dure environ 45 minutes, mises à jour de sécurité comprises.

Validé dans une VM QEMU/OVMF le 29/11/2026 : l'autoinstall est lu depuis `CIDATA`, seules les
sections disque et compte sont demandées, et le dépôt est cloné dans `/opt/ansible-workstation`.
Le clavier `fr` est appliqué ; la locale finale est `C.UTF-8` (l'installateur Desktop ignore
`locale`), et `restore-etc.yml` remet `/etc/default/locale`.

## Après le premier démarrage

### 1. Récupérer les secrets d'accès

```bash
sudo apt-get install -y restic nfs-common jq
sudo snap install bw   # ou npm, selon ta préférence
bw config server https://vaultwarden.albandrieu.com && bw login && export BW_SESSION="$(bw unlock --raw)"
sudo mkdir -p /media/backup && sudo mount -t nfs4 172.17.0.24:/mnt/cpool/backup /media/backup
pw() { bw list items --search restic | jq -j '[.[] | select(.name == "restic workstation")][0].login.password'; }
pw | restic -r /media/backup/workstation --password-file /dev/stdin snapshots --latest 1 --no-lock
```

L'adresse IP de TrueNAS sert tant que le DNS du homelab n'est pas restauré (`nabla` ne se résout
qu'après `homelab-dns.yml`).

### 2. Cas A : rebrancher `/home`, `/workspace`, `/data`, `/docker`

Ne **jamais** restaurer tout `/etc` sur le nouveau système : `crypttab` et `fstab` référencent
l'UUID de l'ancien `sda3`, et le système ne démarrerait plus. On restaure dans un dossier à part,
puis on ne recopie que les lignes du NVMe et des disques SATA.

```bash
# Restic tourne en albandrieu : NFS en root_squash refuse root.
pw | restic -r /media/backup/workstation --password-file /dev/stdin restore latest \
  --target ~/restore --include /etc/cryptsetup-keys.d --include /etc/crypttab --include /etc/fstab
sudo install -d -m 0700 /etc/cryptsetup-keys.d
sudo install -m 0400 ~/restore/etc/cryptsetup-keys.d/nvme_crypt.key /etc/cryptsetup-keys.d/
grep -E '^nvme[25]_crypt ' ~/restore/etc/crypttab | sudo tee -a /etc/crypttab
grep -E ' /(home|workspace|data|docker|data/models/ollama|var/lib/containerd) |nabla:/mnt/cpool' \
  ~/restore/etc/fstab | sudo tee -a /etc/fstab
sudo systemctl daemon-reload && sudo cryptdisks_start nvme2_crypt && sudo cryptdisks_start nvme5_crypt
sudo vgchange -ay && sudo mount -a && findmnt /home /workspace /data
shred -u ~/restore/etc/cryptsetup-keys.d/nvme_crypt.key && rm -rf ~/restore
```

Si Restic est indisponible, le fichier de clé se reprend dans Vaultwarden. Le décodage passe par
un tube et n'écrit le fichier en clair nulle part ailleurs que dans sa destination :

```bash
bw list items --search 'luks workstation nvme home' \
  | jq -j '[.[] | select(.name == "luks workstation nvme home")][0].fields[]
           | select(.name == "NVME_CRYPT_KEY_BASE64") | .value' \
  | base64 -d | sudo install -D -m 0400 /dev/stdin /etc/cryptsetup-keys.d/nvme_crypt.key
```

Les lignes `crypttab` sont alors à recopier à la main, à partir du tableau ci-dessus :
`nvme2_crypt UUID=<blkid /dev/nvme0n1p2> /etc/cryptsetup-keys.d/nvme_crypt.key luks,discard,nofail`,
et de même pour `nvme5_crypt` sur `/dev/nvme0n1p5`.

Puis redémarrer : `/home` est de nouveau monté, avec ses dotfiles et ses fichiers.

### 3. Restaurer la configuration du poste, dans l'ordre

Chaque playbook vérifie seulement par défaut, et n'écrit qu'avec ses deux variables
`*_apply=true *_apply_approved=true`. Lancer depuis le checkout de `/workspace`, une fois monté, ou
depuis `/opt/ansible-workstation`.

1. [`restore-etc.yml`](../playbooks/restore-etc.yml) : la capture choisie de `/etc` (sources APT,
   keyrings, locale, réseau…) ; PAM seulement avec `etc_restore_pam`.
2. [`restore-packages.yml`](../playbooks/restore-packages.yml) : paquets APT, snap et flatpak.
3. [`workstation.yml`](../playbooks/workstation.yml) avec `-K`, puis `homelab-dns.yml`,
   `nexus-clients.yml` et `truenas-nfs-shares.yml` si besoin.
4. **Sauvegarde Restic** : le TPM est neuf, donc remettre d'abord le mot de passe existant.
   Ne pas laisser le playbook en générer un nouveau, il refuse d'ailleurs ce cas :

   ```bash
   pw | sudo systemd-creds encrypt --name=restic.password - /etc/credstore.encrypted/restic.password
   ansible-playbook playbooks/restic-backup.yml -e restic_apply=true -e restic_apply_approved=true -K
   ```

5. YubiKey, PAM et secrets : [prérequis YubiKey](yubikey-os-prerequisites.md), à faire par toi.

## Cas B seulement : dotfiles et workspace

**Dotfiles.** Le home **est** le dépôt `dotfiles` : `~/.git` pointe sur
<https://github.com/AlbanAndrieu/dotfiles>, il n'y a pas de dossier à part. Le `bootstrap.sh` et le
README viennent d'un modèle repris tel quel ; ne pas s'y fier.

```bash
cd ~ && git init -b main && git remote add origin https://github.com/AlbanAndrieu/dotfiles.git
git fetch origin && git checkout -f main   # écrase les fichiers par défaut du nouveau compte
pw | restic -r /media/backup/workstation --password-file /dev/stdin restore latest --target / \
  --include ~/.ssh --include ~/.gnupg --include ~/.config --include ~/.local/share/keyrings
```

**Workspace** (`/workspace/users/albandrieu30`, 190 Go, `~/w` pointe dessus). Il n'est **pas**
sauvegardé, sauf les trois fichiers `~/.m2/settings*.xml` et `toolchains.xml` qui sont dans Restic.
Sur 80 dossiers, 69 sont des dépôts Git, à recloner depuis GitHub. Les 11 autres sont perdus
(`nabla-ops`, `*-ops`, `anaconda3`, archives…).

Sur un NVMe neuf, recréer d'abord les partitions et les groupes LVM sous les mêmes noms
(`vg-nvme0n1`, `vg-docker`, `vg-nvme-crypt`), pour que les lignes `fstab` restaurées restent
valables. Recréer aussi `/home` chiffré, avec un nouveau fichier de clé **et** une phrase de passe.

```bash
sudo vgcreate vg-nvme0n1 /dev/nvme0n1p3   # NVMe neuf seulement
sudo lvcreate -L 300G -n workspace-nvme0 vg-nvme0n1 && sudo mkfs.ext4 /dev/vg-nvme0n1/workspace-nvme0
sudo mount /workspace && sudo install -d -o albandrieu -g albandrieu /workspace/users/albandrieu30
cd /workspace/users/albandrieu30 && gh auth login
gh repo list AlbanAndrieu --limit 500 --json name -q '.[].name' | xargs -n1 gh repo clone
mr checkout   # les dépôts de ~/.mrconfig (/media/www)
pw | restic -r /media/backup/workstation --password-file /dev/stdin restore latest --target / \
  --include /workspace/users/albandrieu30/.m2
```

## Garder la clé à jour

La clé clone le dépôt au moment de l'installation : il suffit de garder `files/etc` et
`files/packages` à jour sur GitHub. On ne réécrit la clé que pour une nouvelle version d'Ubuntu.
