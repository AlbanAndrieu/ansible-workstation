# authd : ouverture de session Microsoft Entra ID

**Statut :** CODED et TESTED le 04/12/2026 : contrats offline, puis `--check --diff`
sur la station (`ok=12 changed=5 failed=0`, 2 erreurs ignorées attendues, voir plus bas).
App registration `nabla-authd-workstation` créée (consentement admin accordé). Apply
**NOT_RUN** : le tenant n'a pas encore de compte membre (voir « Comptes autorisés »).

Tâches : [`tasks/security_authd.yml`](../tasks/security_authd.yml), opt-in
(`workstation_authd_enabled: false` par défaut), tag `authd`.

## Ce que fait le rôle

1. Valide les identifiants Entra (UUID) et la liste des UPN autorisés.
2. **Compte de secours** : exige que `workstation_authd_rescue_user` soit un
   compte local (`files`) avec un mot de passe utilisable (`passwd --status` = `P`)
   et membre du groupe `sudo` local. Sinon, échec avant tout changement : le rôle
   ne crée ni ne change aucun mot de passe.
3. **Sauvegarde** `/etc/pam.d` et `/etc/nsswitch.conf` dans
   `/var/backups/authd-pam-nss.tar.gz`, une seule fois (jamais réécrite : c'est
   l'état d'avant authd).
4. Installe `authd` (archive Ubuntu 26.04, qui l'inscrit dans PAM et NSS) et le
   snap `authd-msentraid`, déclare le broker dans `/etc/authd/brokers.d/`.
5. Écrit dans `broker.conf` uniquement `issuer`, `client_id` et
   `allowed_users` (mode `0600`), puis redémarre le broker si besoin.

`allowed_users` ne contient jamais `OWNER` par défaut : sans liste explicite, le
premier compte Entra connecté deviendrait propriétaire.

## Prérequis Entra (tenant Free, sans Intune)

App registration dédiée : *Allow public client flows* activé (device code),
permissions déléguées Graph `openid`, `profile`, `email`, `offline_access`, `User.Read` et `GroupMember.Read.All`
(ce dernier avec consentement admin). **Aucun secret client** : le broker est un client public. Tenant ID et client ID
ne sont pas des secrets mais restent hors dépôt, dans `~/w/ansible-workstation-ops/authd-vars.yml` :

```yaml
workstation_authd_enabled: true
workstation_authd_tenant_id: <tenant-uuid>
workstation_authd_client_id: <client-uuid>
workstation_authd_allowed_users:
  - prenom.nom@domaine.onmicrosoft.com
```

## Comptes autorisés

Le seul compte du tenant est l'invité MSA `…#EXT#@…onmicrosoft.com` : son UPN contient
`#`, invalide comme login Linux. Créer un compte **membre** (mot de passe et MFA par le
propriétaire), par exemple `alban@<tenant>.onmicrosoft.com`, avant l'apply.

Le snap `authd-msentraid` n'est publié que sur `0.x/stable` (`latest/stable` est vide,
vérifié le 04/12/2026) ; authd `0.6.1ubuntu0.2` vient de l'archive 26.04.

## Simulation

```bash
ansible-playbook -i hosts playbooks/workstation.yml --tags authd --check --diff -K \
  -e @$HOME/w/ansible-workstation-ops/authd-vars.yml
```

En `--check` sur un poste sans authd, la copie de la déclaration du broker et
le démarrage d'`authd.service` échouent sans effet (ignorés en mode check) :
le snap et le paquet n'existent pas encore.

## Retour arrière

Depuis le compte de secours, sur un TTY (`Ctrl+Alt+F3`) si GDM ne laisse plus
entrer :

```bash
sudo snap remove authd-msentraid && sudo apt-get purge authd
sudo tar -C /etc -xzf /var/backups/authd-pam-nss.tar.gz && sudo pam-auth-update --package
```

Garder une session root ouverte pendant le premier apply et tester une
connexion Entra **et** une connexion du compte de secours avant de la fermer.

Références : [installer authd](https://documentation.ubuntu.com/authd/stable-docs/howto/install-authd/),
[configurer authd](https://documentation.ubuntu.com/authd/stable/howto/configure-authd).
