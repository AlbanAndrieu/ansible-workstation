# W17.3.1 — audit de démarrage et couverture du chiffrement

Ce delta complète les audits W05 et W09 existants. Il n'active ni Secure Boot,
ni TPM/PCR, ni GRUB, ni flash firmware, ni modification de partitions. Les
réceptions réelles [W05 R1–R3](../openspec/changes/receive-secure-boot-w05/tasks.md)
et W17.3.2 restent séparées.

## Signaux de démarrage en lecture seule

`audit-boot-integrity.py` conserve sa sortie v2 et ajoute `boot_security`.

| Signal | Interprétation et limite |
| --- | --- |
| SecureBoot, SetupMode (efivarfs) | Un octet booléen valide ; valeur inconnue ou accès refusé ≠ désactivé. Setup Mode et Secure Boot doivent être cohérents. |
| Module signature enforcement | `/sys/module/module/parameters/sig_enforce` : Y/N ; Secure Boot activé sans enforcement prouvé ne donne plus PASS. Cela ne remplace pas l'essai réel de refus d'un module. |
| Lockdown | Mode sélectionné dans securityfs ; distinct de Secure Boot et de sig_enforce. `none` ne contredit pas automatiquement Secure Boot sur ce noyau (W05). |
| DBX | Présence de la variable EFI, sans lire son contenu ; fraîcheur/révocations NOT_RUN. |
| GPU et MOK | Conserver les portes W05 de couverture des noyaux ; taint inaccessible ne prouve pas une signature de confiance. MOK inaccessible ≠ non enrôlée. |
| UEFI externe / édition GRUB | NOT_RUN : pas de lecture du hash GRUB, des variables BootOrder ni de changement firmware. Contrôle console nécessaire. |

Les versions DMI et les paquets `fwupd`, `mokutil`, `sbsigntool`,
`cryptsetup`, `tpm2-tools` ainsi que l'état `fwupd.service` sont recensés dans
l'inventaire existant. Leur présence ne prouve ni disponibilité d'une mise
à jour ni prise en charge par LVFS. Pas d'appel fwupdmgr susceptible de
déclencher un daemon ou une mise à jour ; support et fraîcheur firmware
restent NOT_RUN. Pas d'installation de paquets sur la base de cet audit.

## Couverture locale

Le collecteur `audit-workstation-inventory.py` réutilise une seule invocation
`lsblk --json --tree --properties-by udev,none --output MAJ:MIN,TYPE,FSTYPE,MOUNTPOINTS`.
Le [manuel Ubuntu](https://manpages.ubuntu.com/manpages/resolute/man8/lsblk.8.html)
confirme que `--tree` est nécessaire sans NAME, et que `udev,none` interdit le
repli libblkid (lecture directe des partitions). Une version sans cette
option, une permission insuffisante ou une sortie vide donnent NOT_RUN,
sans fallback privilégié. Les identifiants major:minor servent uniquement
aux jointures en mémoire, jamais à la sortie.

```text
lsblk (arbre udev) + mountinfo + /proc/swaps + sysfs power
             ↓
     projection bornée, sans identifiant
             ↓
  root / home / data / workspace / swap / reprise hibernation
             ↓
     audit-drift (PC-02, PC-26, PC-31) + recettes W05/W17
```

Le rapport additionnel `storage_coverage` (schéma
`workstation-storage-coverage/v1`) distingue :

- `luks_ancestor_observed` : un chemin de topologie contient un mapping crypt
  issu d'un parent crypto_LUKS ; plusieurs chemins doivent être cohérents.
- `dm_crypt_without_luks_proof` : mapping crypt sans ascendance LUKS établie.
- `no_luks_in_visible_chain` : pas de LUKS visible sur le chemin, à revoir ;
  ne prouve pas l'absence de chiffrement natif, fichier ou matériel.
- `mixed_or_unknown` : chemins contradictoires ou hétérogènes.
- `unknown` : non observé, données malformées/inaccessibles, montage empilé,
  réseau, dataset ZFS ou filesystem multi-device non qualifié.

Un montage couvrant une classe (par exemple /home sur /) est distingué d'un
montage exact ; ce signal ne couvre ni tous les sous-montages, ni les
symlinks, ni les contenus. Les systèmes de fichiers ext2/3/4, xfs et f2fs
sont seulement qualifiés au niveau du périphérique visible ; aucun contrôle
de chiffrement natif, de tous les membres RAID/Btrfs/ZFS ou de clés LUKS
n'est inféré. La topologie ne prouve pas la politique de récupération.

Pour le swap, les partitions actives doivent correspondre au nombre de
périphériques marqués SWAP, et les swapfiles sont associés à leur montage
couvrant. Un rapprochement contradictoire reste inconnu. La capacité
d'hibernation annoncée par le noyau et le périphérique de reprise configuré
sont observés séparément ; même une ascendance LUKS ne prouve pas une reprise
sécurisée (offset, configuration initramfs, clés et politiques à recevoir).
Aucune lecture de fichier de swap, clé, crypttab, partition ou en-tête LUKS.

Ni nom de périphérique, ni chemin privé, ni identifiant major:minor, ni
empreinte, ni nom de volume n'est publié. PC-02 signale les chemins
manifestement à revoir mais ne reçoit pas le chiffrement complet du poste.
PC-26 signale Setup Mode ou dbx absent ; la politique firmware reste à
recevoir. PC-31 requiert désormais Secure Boot actif, mode utilisateur et
enforcement actif, ainsi que le verdict GPU W05 ; aucun PASS sur un signal
manquant. Le verdict W05 reste un audit technique, pas une preuve de
redémarrage/rejet d'un module. La recette W17.3.2 (console, récupération,
firmware supporté, boot externe, GRUB et TPM) demeure NOT_RUN.

Les tests utilisent uniquement des graphes de périphériques synthétiques,
proc/sysfs fictifs et mocks ; aucune sonde du poste ou de TrueNAS ici.
