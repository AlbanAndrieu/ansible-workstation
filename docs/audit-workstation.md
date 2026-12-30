# Audit Ubuntu workstation — P0 (lecture seule)

Ce playbook appartient **uniquement** à `ansible-workstation`. Il ne charge
pas `tasks/workstation.yml`, les rôles de provisioning, YubiKey/PAM, les
secrets, Restic ni le réseau du homelab. L'[architecture Option A](workstation-ownership-option-a.md)
conserve l'état souhaité dans Git et les observations sensibles hors Git.

## Procédure locale

Exécuter dans le checkout Ansible local, **sans sudo** et sans ajouter de
`--become`. Le projet Ansible doit déjà disposer d'une `.venv` validée.

```bash
cd /workspace/users/albandrieu30/ansible-workstation

# Aucune installation, synchronisation ni exécution de rôles.
python3 -m unittest discover -s tests -p 'test_*contract.py' -v

# Vérification statique du nouveau playbook seulement.
mise run audit-syntax

# Audit explicite : sortie anonymisée dans le terminal.
mise run audit-workstation
```

Équivalent sans mise :

```bash
.venv/bin/ansible-playbook -i localhost, -c local \
  --syntax-check playbooks/audit-workstation.yml
.venv/bin/ansible-playbook -i localhost, -c local \
  playbooks/audit-workstation.yml
```

Le playbook utilise `hosts: localhost`, `connection: local`,
`gather_facts: false` et `become: false`. Il appelle les modules
`ansible.builtin.setup`, `service_facts`, `package_facts`, `slurp`
et une commande ciblée `systemctl show` **sans shell**, puis des opérations en mémoire
`set_fact`/`assert`. Cette commande ne fait que lire trois unités `.timer`
autorisées ; elle conserve `changed_when: false` et `no_log: true`. Seule la dernière
tâche `debug` affiche une structure réduite. Tous les faits bruts et les
résultats intermédiaires utilisent `no_log: true`.

Les faits sont utilisés en mémoire dans le playbook et ne sont pas archivés
par ce projet. **Ansible peut créer ses fichiers de modules temporaires sous
`~/.ansible/tmp`**, puis les nettoyer ; cela ne constitue pas un snapshot ni
une sauvegarde. Aucune configuration système ni rapport persistant n'est écrit
par les tâches de ce playbook. Ne pas rediriger la sortie de la commande
Ansible vers le dépôt. Les paramètres noyau sont lus dans une **liste
fermée** de chemins sous `/proc/sys`. Le contrôle `failed_when: false`
ne masque que les lectures manquantes de ces paramètres : les valeurs
absentes sont affichées `unknown`, jamais `0` par défaut.

## Rapport approuvé

Schéma `workstation-ansible-audit/v1` (ajouts compatibles) : date UTC,
version Ubuntu, noyau, architecture, mémoire, **7 services** via
`service_facts`, **3 timers** lus avec `systemctl show`, **10 paquets**,
**9 sysctls**, **5 points de montage** et **signal noyau AppArmor**.
Les états de services sont ceux du collecteur Ansible (`running/stopped`),
ceux des timers proviennent de `ActiveState` et `UnitFileState`.
Le signal noyau AppArmor vaut `enabled`, `disabled` ou `unknown` ; il ne
prouve pas le mode d'application des profils. Aucun hostname, utilisateur, IP, MAC,
UUID, numéro de série, unité complète, variables d'environnement, règle
de pare-feu, token ni fichier PAM n'est affiché.

Le collecteur Python historique
[`dotfiles/bin/inspect-workstation-system.py`](https://github.com/AlbanAndrieu/dotfiles/blob/main/bin/inspect-workstation-system.py)
reste disponible ; ce playbook n'est **pas** encore son remplaçant JSON.
L'équivalence du schéma et le transfert définitif seront traités à P1.

**Interprétation :** `apparmor.service: stopped` dans `service_facts`
ne prouve pas qu'AppArmor est désactivé ; le signal noyau est observé
séparément. La présence de profils en mode enforcing reste non vérifiée.
Les trois timers n'apparaissaient pas dans `service_facts` et ne doivent
plus être notés `unknown` sans une lecture ciblée.
`nftables.service: stopped` et
`ufw.service: stopped` ne démontrent pas l'absence de filtrage, notamment
avec Docker. `ip_forward=1` est une observation, pas une instruction de
désactivation. Un montage présent ne prouve ni RAID1 sain ni sauvegarde.
Une version de paquet installée ne prouve pas l'absence de vulnérabilité.

## Inventaire système JSON v1

[`scripts/audit-workstation-inventory.py`](../scripts/audit-workstation-inventory.py)
est le collecteur canonique du schéma `workstation-system-inventory/v1`, porté
de `dotfiles/bin/inspect-workstation-system.py` le 10 novembre 2026 : mêmes
champs (OS, matériel, montages attendus, LUKS, UEFI/Secure Boot/TPM, sysctl,
unités systemd, versions de paquets), sans sudo, sortie sur le terminal seulement.

```bash
mise run audit-inventory
.venv/bin/python -B scripts/audit-workstation-inventory.py
```

La première commande sort le JSON, la seconde un résumé lisible. La clé
`provenance` reprend l'arborescence des champs v1 et donne pour chacun `source`
(fichier lu ou commande exacte) et `observed_at` (UTC, à la seconde) ;
[`tests/test_workstation_inventory_contract.py`](../tests/test_workstation_inventory_contract.py)
vérifie que chaque champ en a une. Les commandes passent par
`audit_common.run_fixed` ; l'état des unités vient de `systemctl show`
(`ActiveState`, `UnitFileState`), qui donne les mêmes valeurs que
`is-active`/`is-enabled`.

Équivalence vérifiée le 10/11 sur la station : hors `provenance`, sortie
identique à celle du collecteur dotfiles. Delta W17 : un `lsblk` absent,
mal formé ou vide rend les observations de stockage inconnues (`null` JSON) ;
seul un paquet au statut dpkg `installed` reçoit une version, pas un paquet
supprimé dont la configuration subsiste. Cette distinction ne prouve toujours
pas la couverture de chiffrement des volumes.

### Projection W17 dans l'audit de dérive

`mise run audit-drift` conserve le contrat `workstation-drift-summary/v1`
et ses compteurs ; le champ additionnel `personal_computer_hardening`
(`workstation-personal-computer-hardening/v1`) présente les 35 IDs PC-01…PC-35,
avec SHA complet (ou `unknown`), horodatage UTC, source, raison et statut.
Les reçus historiques ne sont que des références à la matrice, jamais des
observations courantes. Les contrôles manuels restent `NOT_RUN` (source
`manual`) et le contrôle Windows est `N_A`.

Une exécution Restic récente ne démontre ni la couverture NFS/ZFS ni la
restauration hors site ; un LUKS détecté ne démontre pas le chiffrement
de root/home/swap ; Secure Boot prêt à être activé n'est pas activé.
Les compteurs W09 historiques ne sont pas un score de sécurité W17.
La projection ne transmet aucun nom d'hôte, valeur brute, identifiant
de périphérique ou secret. Aucun nouveau collecteur privilégié, politique
appliquée ni contrôle runtime reçu dans cette passe.

W17.2.1–2.2 ajoutent une projection P0 de cinq classes de sauvegardes et
des recommandations non exécutables. Le [contrat des preuves et plan
non destructif](backup-coverage-w17.md) précise les champs, les seuils
proposés et les responsabilités. Sans pièce expurgée explicite, elles restent
NOT_RUN ; aucune sonde réseau supplémentaire. Le paramètre optionnel
`--backup-evidence-stdin` accepte uniquement une pièce JSON bornée ; un PASS
de la pièce ne ferme pas PC-03 ou les réceptions W02/W17.2.3.

Le delta W17.3.1 ajoute [boot et couverture des volumes](boot-storage-w17.md) :
ascendance LUKS, swap, reprise hibernation, SetupMode, DBX et enforcement.
Les signaux restent partiels et ne constituent pas une recette runtime.

## Sécurité et limites

- L'audit **n'exécute pas** `workstation.yml` ni de playbook d'apply.
- Pas de root, pas de modification PAM, SSH, DNS, UFW, nftables, Secure Boot,
  YubiKey, services systemd ou paquets.
- Aucun snapshot privé, coffre, Restic ou sauvegarde de données n'est créé.
- Un changement de politique système nécessite un plan, la validation
  d'un rollback et une action **opt-in** séparée.
- L'absence de faits OS ou d'un gestionnaire de paquets compatible peut
  interrompre l'audit ; la correction ne doit pas être une installation
  automatique au moment de l'exécution.
- Les futurs rapports privés devront définir lieu de stockage, contrôle
  d'accès, rétention et chiffrement Restic **avant** activation.

## Exécution des sondes (1er novembre 2026)

Les scripts d'audit qui lancent une commande (`audit-openclaw-source.py`,
`audit-workstation-configuration.py`, `audit-workstation-listeners.py`,
`audit-workstation-network.py`, `audit-workstation-network-privileged.py`,
`measure-workstation-docker-publishing.py`) passent tous par
[`scripts/audit_common.py`](../scripts/audit_common.py), chargé par chemin :
argv fixe sans shell, environnement minimal (sauf `systemctl --user`, qui
a besoin du bus de session), binaires système en chemin absolu, stdin vide,
délai borné. Une sortie trop longue est un **échec**, jamais une sortie
tronquée analysée comme complète ; stderr et sortie partielle ne quittent
jamais le module. `measure-workstation-reachability.py` reste sans aucun
lanceur de commande. `tests/test_audit_common_contract.py` applique au
module l'union des jetons interdits des scripts.

## Observations réellement validées le 27 octobre 2026

L'opérateur a fourni la preuve de l'ancienne révision (commit `86634080`) :
**58/58 tests PASS**, `mise run audit-syntax` PASS et audit
`localhost ok=10 changed=0 failed=0` à **2026-10-27T21:17:41Z**.
Le rapport confirme Ubuntu 26.04, noyau 7.0.0-38, paquets et sysctls
attendus, mais faisait apparaître **AppArmor stopped** et **3 timers
unknown**, sans raison de conclure à une désactivation réelle.
L'interpréteur Ansible local était découvert dans Homebrew Python 3.14.

**Nouvelle preuve opérateur**, après fast-forward `8663408..da296ad` :
`60/60` contrats PASS, `mise run audit-syntax` PASS, et
`mise run audit-workstation` **`ok=14 changed=0 failed=0`**.
Horodatage de l'observation : `2026-10-27T21:37:57Z`.

Le rapport confirme `apparmor_kernel=enabled` et les timers
`apt-daily.timer`, `apt-daily-upgrade.timer` et `fstrim.timer`
**actifs/activés**. Il ne contient plus l'avertissement
d'interpréteur Homebrew Python. La lecture de `apparmor.service=stopped`
dans `service_facts` demeure une donnée distincte, non suffisante pour
prouver la politique d'enforcement des profils.

Cette correction ajoute : `ansible_python_interpreter:
"{{ ansible_playbook_python }}"` (Python du contrôleur), signal noyau
AppArmor et lecture séparée des trois timers via `/usr/bin/systemctl show`.
**La nouvelle collecte est vérifiée en runtime** ; aucune réparation
du noyau ou des services n'a été effectuée.

## Gates d'acceptation

1. `tests/test_workstation_audit_contract.py` vérifie les modules autorisés,
   l'interpréteur Python local, la commande de lecture systemd exacte, les
   champs publiés, le traitement AppArmor et les interdictions de mutation.
2. `mise run audit-syntax` valide le YAML avec la version Ansible locale
   du projet.
3. `mise run audit-workstation` produit un rapport borné avec
   `changed=0`, sans échec ni écriture système.
4. Les valeurs sont comparées à l'inventaire du 27/10 et qualifiées
   `observed`, `unknown` ou `needs-review`. Pas de statut `secure`
   inventé par un résultat de commande.

Statut : **audit P0 système ACCEPTED (runtime), commit `da296ad`**.
La lecture des timers et du bit AppArmor est validée ; l'application des
profils AppArmor et le filtrage réseau restent **NOT VERIFIED**.
Continuer avec le [contrôle P0 réseau](audit-workstation-network.md), sans sudo.
