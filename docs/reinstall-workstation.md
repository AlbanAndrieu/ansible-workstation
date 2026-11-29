# Réinstaller la workstation depuis la clé USB

La clé (Verbatim STORE N GO 32 Go) contient l'ISO officielle **Ubuntu 26.04.1 Desktop**,
signature vérifiée et écrite telle quelle, donc Secure Boot intact. Une partition `CIDATA` porte
l'autoinstall rendu par [`playbooks/install-media.yml`](../playbooks/install-media.yml).

**Aucun secret sur la clé.** L'identité et le disque restent demandés à l'écran.
Les données ne sont pas sur la clé : elles restent dans Restic sur TrueNAS (environ 32 Gio par
snapshot, plus que la clé). Le mot de passe Restic, la YubiKey et les PIN restent avec toi.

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

## Installer

1. Démarrer sur la clé (F12 au démarrage). L'installateur saute la langue, le clavier `fr` et le
   fuseau `Europe/Paris`, puis s'arrête sur **Disk setup**.
2. **Choisir « Manual installation », jamais « Erase disk ».** La machine a plusieurs disques :
   NVMe pour `/home`, `/workspace` et docker, SATA RAID1 pour `/data`. Ne reformater que le disque
   système `sda` (465,8 Go : ESP, `/boot`, LUKS + LVM). Ne pas toucher aux autres : `/home` et
   `/workspace` survivent à la réinstallation.
3. Créer le compte `albandrieu` (UID 1000), puis confirmer **Install**.
4. Avec du réseau, l'installateur clone ce dépôt dans `/opt/ansible-workstation`. Sinon, le faire
   à la main après le premier démarrage :
   `git clone https://github.com/AlbanAndrieu/ansible-workstation.git`.

Validé dans une VM QEMU/OVMF le 29/11/2026 : l'autoinstall est lu depuis `CIDATA`, seules les
sections disque et compte sont demandées, et le dépôt est cloné dans `/opt/ansible-workstation`.
Le clavier `fr` est appliqué ; la locale finale est `C.UTF-8` (l'installateur Desktop ignore
`locale`) : `restore-etc.yml` remet `/etc/default/locale`. L'installation applique aussi les mises
à jour de sécurité, d'où environ 45 minutes au total.

## Restaurer la configuration, dans l'ordre

Chaque playbook vérifie seulement par défaut ; il n'écrit qu'avec ses deux variables
`*_apply=true *_apply_approved=true`.

1. `/etc` capturé : [`playbooks/restore-etc.yml`](../playbooks/restore-etc.yml), qui restaure les
   sources APT, les keyrings et la configuration ; PAM seulement avec `etc_restore_pam`.
2. Paquets APT, snap et flatpak capturés :
   [`playbooks/restore-packages.yml`](../playbooks/restore-packages.yml).
3. Poste : [`playbooks/workstation.yml`](../playbooks/workstation.yml) avec `-K`.
4. Dotfiles : `git clone https://github.com/AlbanAndrieu/dotfiles.git`, selon leur README.
5. Données privées (`~/.config`, `~/.gnupg`, …) : `restic restore` depuis TrueNAS
   (voir [Restic](restic-evaluation.md)). Le mot de passe du dépôt était chiffré par le TPM de
   l'ancienne installation : le reprendre dans Vaultwarden (item « restic workstation »).
6. YubiKey, PAM et secrets : [prérequis YubiKey](yubikey-os-prerequisites.md), à faire par toi.

## Garder la clé à jour

Capturer de nouveau `/etc` et les paquets avant une réinstallation (`files/etc`, `files/packages`,
voir [capture](workstation-configuration-capture.md)). La clé n'a besoin d'être réécrite que pour
une nouvelle version d'Ubuntu, puisqu'elle clone le dépôt au moment de l'installation.
