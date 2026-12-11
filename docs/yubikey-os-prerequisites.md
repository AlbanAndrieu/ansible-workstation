# YubiKey sur Ubuntu — prérequis OS avec Ansible, sans PAM ni enrollment

**Propriétaire :** `ansible-workstation` (paquets et services Ubuntu).
**Statut : ACCEPTED runtime pour l'audit seul — 30 octobre 2026 ; aucune installation APT ni mutation PAM/YubiKey.**
**Audits/cryptographie matériels :** [nabla-compose](https://github.com/AlbanAndrieu/nabla-compose/tree/master/scripts/workstation), sans copie de ses scripts.

## Pourquoi le bundle historique a été retiré

Le code précédent [`tasks/yubikey.yml` sur `master`](https://github.com/AlbanAndrieu/ansible-workstation/blob/master/tasks/yubikey.yml)
mélangeait :

1. Un PPA `ppa:yubico/stable` ajouté même si `yubikey_enabled` était faux.
   Le champ `state` visible dans la version historique est en outre
   syntaxiquement cassé.
2. Une installation de paquets `libfido2-1`, `libpam-u2f`,
   `pamu2fcfg`, `libykpiv1`, `python3-ykman`,
   `yubikey-manager`, `yubico-piv-tool`, `yubikey-agent`.
3. La **copie de template** de `/etc/pam.d/common-auth` lorsque
   `pam_enabled=true`. L'ancien `defaults/main.yml` déclarait
   `pam_enabled: true`.

Il était donc justifié de **retirer ce bundle du rôle général** :
la copie de `common-auth` risquait de casser sudo ou l'ouverture de
session, et le PPA et certains noms de paquets historiques ne sont pas
appropriés comme base Ubuntu moderne. En revanche, supprimer
**également toute capacité Ansible de provisionner les bibliothèques
et outils du système** allait trop loin. Cette fonction revient ici
sous une forme sûre et indépendante.

**Aucune suppression Git ne désinstalle des paquets déjà présents et
aucune suppression ne restaure un `/etc/pam.d` précédemment modifié.**

## Code réellement réutilisable de nabla-compose

| Source (nabla-yubikey depuis le cutover du 01/11, [nabla-compose#317](https://github.com/AlbanAndrieu/nabla-compose/pull/317)) | Élément utile | Destination/owner |
| --- | --- | --- |
| [`bootstrap-yubikey-manager.sh`](https://github.com/AlbanAndrieu/nabla-yubikey/blob/master/scripts/workstation/bootstrap-yubikey-manager.sh) | Liste APT Ubuntu : `yubikey-manager pcscd libu2f-udev libpcsclite-dev pkg-config` ; vérification de `/usr/bin/ykman` | Dépendances APT gérées ici ; contrôles CLI spécifiques dans nabla-yubikey |
| [`inspect-yubikey-dependencies-readonly.py`](https://github.com/AlbanAndrieu/nabla-yubikey/blob/master/scripts/workstation/inspect-yubikey-dependencies-readonly.py) | Existence de `pcscd` / `scdaemon`, état agent GPG/SSH, outillage de restauration ; sortie expurgée | Diagnostic avancé dans nabla-yubikey (`just dependencies-readonly`), pas de seconde copie |
| [`docs/workstation-yubikey-full-capabilities.md`](https://github.com/AlbanAndrieu/nabla-yubikey/blob/master/docs/workstation-yubikey-full-capabilities.md) | PIV / OTP / FIDO2 / OpenPGP / SSH-sk / KeePassXC / age, chacun avec des gates de sécurité | Contrats d'usage et matériel dans nabla-yubikey |
| [ADR-WKS-001](https://github.com/AlbanAndrieu/nabla-compose/blob/master/docs/adr/adr-workstation-option-a.md) | Séparation « Ubuntu OS chez Ansible ; matériels YubiKey et escrow chez Compose » | Conserve l'Option A acceptée ; depuis le 01/11, matériel YubiKey dans nabla-yubikey, serveur d'escrow toujours dans Compose |

**Incohérence en amont à corriger dans nabla-yubikey (toujours présente le 11/12), sans imposer une version
arbitraire :** son bootstrap affiche « Ubuntu Resolute fournit `ykman
5.9.2` » mais définit `NABLA_YKMAN_VERSION:-5.8.0`. Un paquet APT
légitime pourrait donc échouer au `--check` malgré une installation
correcte. Ce playbook ne vérifie que la présence du paquet et son
candidat dans les sources Ubuntu **déjà configurées**. Il ne modifie pas
la version imposée par nabla-yubikey et ne télécharge pas de binaire Python.

## Paquets Ubuntu contrôlés

| Profil | Paquets | But |
| --- | --- | --- |
| **Runtime (base)** | `yubikey-manager`, `pcscd`, `libu2f-udev`, `libfido2-1`, `opensc`, `gnupg`, `scdaemon` | YKMan, PC/SC, udev/FIDO2, PKCS#11, GPG/OpenPGP |
| Build optionnel | `libpcsclite-dev`, `pkg-config` | En-têtes et détection PC/SC pour un éventuel `age-plugin-yubikey` géré hors Ansible |
| PAM outil optionnel | `libpam-u2f` | Mettre à disposition le module ; **aucun** enrollment, édition ou activation de PAM |

La présence des paquets ne démontre pas le fonctionnement des
appareils. `age-plugin-yubikey` construit avec Cargo, les liens
`~/.local/bin`, `sops` et les identités SSH/GPG ne sont pas gérés
par ce playbook. L'ancien PPA Yubico et la version historique
`libykpiv1` ne sont pas réintroduits. Aucune installation
`yubikey-agent` ou `python3-ykman` redondante par défaut.

## Preuve sur la workstation — 30 octobre 2026

L'opérateur a synchronisé sa branche et exécuté les trois tâches :

- `mise run test-offline` : **131 tests PASS**, 0 échec, 0 erreur.
  Les refus intentionnels de CLI sensibles (`--ack-*`) sont des
  contrats réussis, pas des installations refusées.
- `mise run yubikey-os-syntax` : syntaxe Ansible **PASS**.
- `mise run yubikey-os-audit` : `localhost ok=8 changed=0
  unreachable=0 failed=0 skipped=3`, `mode=audit_only`.
  `hardware_accessed=false`, `pam_configuration_changed=false`.
  **Tous les 7 paquets runtime sont déjà installés**, et les 7
  candidats des sources Ubuntu configurées sont disponibles :
  `yubikey-manager`, `pcscd`, `libu2f-udev`,
  `libfido2-1`, `opensc`, `gnupg`, `scdaemon`.

**Décision :** aucun `apt apply` YubiKey nécessaire. La présence
des paquets ne prouve pas les capacités des cartes, et l'installation
des profils facultatifs (`libpam-u2f`, `libpcsclite-dev`,
`pkg-config`) n'a pas été demandée.

Après le succès de l'audit, `mise` affiche une alerte **distincte**
sur des outils de développement manquants (`age`, `fnox`,
`pre-commit`, `kustomize`, `plumber`, `yamllint`,
`bitwarden`, `azure-cli`). Le `mise.toml` local ne déclare que
`python`, `node` et `uv` dans `[tools]` : vérifier les autres
configurations `mise` actives avant un `mise install` général.
Cette alerte ne signifie **pas** une dépendance YubiKey manquante.
`mise install` peut télécharger et installer des outils utilisateur
mais ne provisionne ni PAM ni les paquets APT.

## Audit sans modification (par défaut)

```bash
cd /workspace/users/albandrieu30/ansible-workstation

mise run test-offline
mise run yubikey-os-syntax
mise run yubikey-os-audit
```

Le playbook utilise exclusivement l'hôte local Ubuntu **24.04 ou
26.04**. Il lit `package_facts` et `apt-cache show` sur les noms de
paquets autorisés. La sortie contient uniquement :
`package_presence` et `ubuntu_repository_candidate` (booléens),
les profils optionnels et des limites. Pas de `sudo`, PPA, accès aux
tokens, interaction GPG ou écriture sur l'OS par défaut. Les résultats
privés intermédiaires restent `no_log` et ne sont pas enregistrés.

## Plan et installation — jamais implicites

L'étape ci-dessous **n'a pas été exécutée**. La conserver comme
procédure future lorsque l'opérateur accepte une mutation APT, et non
comme condition d'audit. Avant installation, inspecter le plan
et disposer d'un accès console local de secours. L'installation d'un
paquet APT peut déclencher des scripts de mainteneur et l'activation
du service `pcscd`, même si Ansible ne démarre pas de service lui-même.

```bash
# Simulation uniquement, après examen des noms de paquets :
.venv/bin/ansible-playbook -i localhost, -c local \
  playbooks/yubikey-os-prerequisites.yml \
  --check --ask-become-pass \
  -e yubikey_os_apply=true \
  -e yubikey_os_apply_approved=true

# Installation réellement autorisée, uniquement lors d'une séance séparée :
.venv/bin/ansible-playbook -i localhost, -c local \
  playbooks/yubikey-os-prerequisites.yml \
  --ask-become-pass \
  -e yubikey_os_apply=true \
  -e yubikey_os_apply_approved=true
```

**Important :** ces commandes sont des exemples de procédure pour un
opérateur consentant, **pas une approbation automatique**. Les deux
variables sont exigées. Les profils optionnels peuvent être ajoutés
par `-e yubikey_os_build_deps_enabled=true` et/ou
`-e yubikey_os_pam_tools_enabled=true`, après examen des paquets.
Les commandes ne modifient pas `/etc/pam.d` et ne provisionnent
aucune YubiKey. `--check` simule les actions du module APT mais
n'est pas un audit exact des scripts de post-installation.

Ne pas passer les flags d'apply au playbook historique
`playbooks/workstation.yml`, qui reste un provisionneur général.
Ne pas utiliser de `--tags` pour contourner des contrôles.

## Contrôles après une installation séparément autorisée

- Refaire `mise run yubikey-os-audit` ; vérifier les paquets installés.
- Utiliser dans **nabla-yubikey** `bootstrap-yubikey-manager.sh --check`
  après correction ou paramétrage cohérent de la version, puis
  `just yubikey-dependencies-readonly` pour vérifier les processus et
  composants utilisateurs.
- Tester les utilisations une par une (KeePassXC OTP2, FIDO2 SSH,
  GPG/OpenPGP, PIV, SOPS/age) en lecture seule et sans imprimer
  secrets, numéros de carte ou identités.
- Toute activation de PAM, création de clé ou mutation de slot
  reste **NO-GO sans approbation explicite et retour arrière testé**.

**Aucun appel à `sudo`, APT, PAM, au socket Docker ou à une
YubiKey n'est lancé pendant la création de cette PR.**

## SSH avec la YubiKey et trousseau GNOME (15 novembre 2026)

**Symptôme :** `ssh -p 9922 admin@172.17.0.1 true` demandait deux fois
« Autoriser », le PIN et le toucher de la YubiKey. Au démarrage, plusieurs
mots de passe étaient demandés.

**Cause SSH :** `SSH_AUTH_SOCK` pointe vers `gcr-ssh-agent`, qui republie tous
les `~/.ssh/*.pub`, y compris les clés `ED25519-SK` des deux YubiKey. ssh
demande d'abord à l'agent de signer : l'agent affiche sa fenêtre, demande le
PIN et le toucher, puis échoue (`process_sign_request2: sshkey_sign: invalid
format` dans `journalctl --user -u gcr-ssh-agent`). ssh signe alors lui-même,
d'où la seconde série. `AddKeysToAgent no` ne suffit pas : gcr republie les
clés publiques.

**Correction** (dépôt dotfiles, `~/.config/ssh/common.conf`, bloc `Host *`) :
`IdentityAgent none`. ssh signe directement : un PIN et un toucher par
connexion maître (`ControlPersist` 10 min, 8 h pour GitHub). Git signe avec
`gpg-agent`, non touché. Sans YubiKey, la clé de secours `~/.ssh/id_ed25519`
demande sa phrase de passe à chaque nouvelle connexion maître.

**Cause au démarrage :**

1. La phrase LUKS du disque système (`sda3_crypt`) : normale.
2. La connexion automatique de GDM ne transmet aucun mot de passe à PAM
   (`gkr-pam: no password is available for user`) : le trousseau `login`
   restait verrouillé et le premier programme qui lisait un secret le
   redemandait.
3. Deux trousseaux, `login` et `Default_Keyring` (celui par défaut, avec les
   secrets de Chrome, VS Code, Bitwarden CLI, Git et d'un disque LUKS USB) :
   chacun se déverrouillait à part.
4. Un `default.keyring` corrompu (« invalid or unrecognized format »).

**Corrections :**

| Changement | Où | Retour arrière |
| --- | --- | --- |
| Connexion automatique coupée : le mot de passe de session déverrouille `login` | `/etc/gdm3/custom.conf`, capturé dans [`files/etc/gdm3/custom.conf`](../files/etc/gdm3/custom.conf) (`restore-etc.yml`) | `AutomaticLoginEnable = true` ; sauvegarde `/etc/gdm3/custom.conf.bak-20261115` |
| `login` trousseau par défaut ; les 26 secrets de `Default_Keyring` copiés dans `login` (empreintes identiques), puis `Default_Keyring` supprimé | `~/.local/share/keyrings/` | `Default_Keyring.keyring.bak-20261115` et `default.bak-20261115` à remettre en place, session fermée |
| `default.keyring` corrompu mis de côté | `~/.local/share/keyrings/default.keyring.corrupt-20261115` | Aucun : il n'était plus lisible |

Le mot de passe du trousseau `login` doit être celui de la session. Si une
demande de déverrouillage revient après la prochaine connexion, changer le
mot de passe de `login` dans Seahorse pour celui de la session. Le trousseau
`gogcli` reste à part : il ne se déverrouille que si `gog` en a besoin.

Les secrets ne passent pas par Ansible : seule la configuration GDM est
versionnée ici.

## Connexion GDM bloquée quand la YubiKey est branchée (25/11/2026)

**Symptôme :** après la phrase LUKS, l'écran de connexion GDM n'aboutit pas
tant que la YubiKey est branchée, même en la touchant ; la débrancher rend la
connexion par mot de passe.

**Cause :** l'interface CCID/PIV de la YubiKey est vue comme une carte à puce.
GDM bascule alors sur le service PAM `gdm-smartcard` (`pam_sss
try_cert_auth`), alors qu'aucun certificat n'est configuré dans SSSD : la
connexion ne peut pas aboutir. La YubiKey n'est pas un facteur de connexion de
session sur ce poste.

**Correction :** dans la section `[org/gnome/login-screen]` de
`/etc/gdm3/greeter.dconf-defaults`, `enable-smartcard-authentication=false`
décommenté, puis `sudo /usr/share/gdm/generate-config` (relancé par
`ExecStartPre` de `gdm.service` à chaque démarrage). Capturé dans
[`files/etc/gdm3/greeter.dconf-defaults`](../files/etc/gdm3/greeter.dconf-defaults)
(`restore-etc.yml`).

- Contrôle : `sudo -u gdm env DCONF_PROFILE=gdm dconf read
  /org/gnome/login-screen/enable-smartcard-authentication` renvoie `false`.
- Retour arrière : remettre `/etc/gdm3/greeter.dconf-defaults.bak-20261125`,
  puis relancer `generate-config`.
- Réception `NOT_RUN` : se déconnecter, YubiKey branchée, et se reconnecter au
  mot de passe.
- Écran de verrouillage : il lit le réglage de l'utilisateur, pas celui de
  GDM. Passé aussi à `false` le 25/11 avec `gsettings set org.gnome.login-screen
  enable-smartcard-authentication false` (base dconf utilisateur, hors
  Ansible, sauvegardée par restic avec `~/.config`).
