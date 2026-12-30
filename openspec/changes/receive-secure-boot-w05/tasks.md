# Tâches — Secure Boot, NVIDIA et récupération LUKS

## 1. Résidus W05

- [ ] 1.1 Recevoir procédure console, sauvegarde et récupération LUKS ; enrôlement MOK/activation Secure Boot seulement sur décision opérateur.
- [ ] 1.2 Recetter reboot, modules NVIDIA, GPU et retour arrière ; TPM binding demeure décision distincte.

Les statuts et preuves historiques résident dans la roadmap liée. Ne cocher qu'après preuve de la tâche ; conserver les limites et NOT_RUN. Aucun changement de priorité.

## Mesures du 24/12/2026 (poste, sans sudo)

- `mise run audit-boot` : Secure Boot désactivé, TPM 2.0, clé DKMS non enrôlée.
- Les **deux** noyaux installés (44, actif, et 48, le plus récent) ont un module NVIDIA
  signé par la clé DKMS à enrôler. L'audit ne regardait que le module chargé : un
  noyau sans module signé aurait fait perdre le GPU au redémarrage. Il refuse
  désormais ce cas, Secure Boot actif ou non.
- Ce que l'audit prouve : la clé qui a signé chaque module est celle du certificat DKMS.
  Il ne recalcule pas la signature ; le noyau la vérifie au chargement.
- Blocage attendu, **non éprouvé** : aujourd'hui `sig_enforce` vaut `N`. Avec Secure
  Boot, `CONFIG_IMA_ARCH_POLICY=y` doit l'imposer. *Lockdown* n'en dépend pas
  (`CONFIG_LOCK_DOWN_IN_EFI_SECURE_BOOT` absent) : l'ancien critère `[integrity]` était faux.
- 28/12 : après mise à jour, trois noyaux installés sur trois couverts, le 56 actif.
- `/etc/crypttab` : trois volumes LUKS, aucun `tpm2-device`. Rien n'y lie le
  déverrouillage au TPM. Les en-têtes LUKS, lisibles par root seul, ne sont pas examinés.

## Décision contestée, défaut retenu

L'enrôlement de la clé et l'activation de Secure Boot étaient une seule décision. Les
séparer réduit le risque : clé enrôlée et Secure Boot éteint, rien n'est bloqué et la
clé peut être retirée. R1 peut donc se faire à n'importe quel redémarrage, R2 plus tard.
Restent au propriétaire : sudo, console, firmware.

## Recettes de reprise

### R1 — enrôler la clé DKMS, Secure Boot éteint

Préconditions : présence à la console, clavier filaire, `mise run audit-boot` rend
`secure_boot_off_enroll_dkms_key_first`. Choisir un mot de passe à usage unique.

```bash
sudo mokutil --import /var/lib/shim-signed/mok/MOK.der
mokutil --list-new
```

Redémarrer, puis dans MokManager : *Enroll MOK*, vérifier l'empreinte, confirmer.
Critères : `mise run audit-boot` rend `secure_boot_off_ready_to_enable` et `nvidia-smi`
répond. Retour arrière : `sudo mokutil --revoke-import` avant le redémarrage,
`sudo mokutil --delete /var/lib/shim-signed/mok/MOK.der` après. Reçu : NOT_RUN.

### R2 — activer Secure Boot

Préconditions : R1 reçue ; phrase secrète LUKS testée sans YubiKey ; en-tête de chaque
volume LUKS sauvegardé hors du poste (`sudo cryptsetup luksHeaderBackup`), car il
permet le déverrouillage avec une ancienne phrase et se protège comme un secret.
Suivre les étapes 4 et 5 de la
[procédure console](../../../docs/security-workstation.md#secure-boot--procédure-préparée-w05).
Critères : verdict `secure_boot_on`, `sig_enforce` à `Y`, `nvidia-smi` répond, les trois volumes s'ouvrent,
sur chaque noyau installé. Retour arrière : désactiver Secure Boot dans le firmware.
Reçu : NOT_RUN. Le delta [W17.3.1](../../../docs/boot-storage-w17.md) expose sig_enforce et SetupMode sans évaluer une recette réelle ; l'audit ne conclut plus à Secure Boot opérationnel si l'enforcement est inconnu ou désactivé.

### R3 — après chaque nouveau noyau

`mise run audit-boot` avant de redémarrer. `…_kernel_without_signed_nvidia` : ne pas
redémarrer sur ce noyau, reconstruire avec `sudo dkms autoinstall -k <noyau>`.
Reçu : PASS le 24/12 pour les noyaux 44 et 48.
