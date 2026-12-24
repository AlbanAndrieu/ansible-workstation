# Tâches — PRA Restic indépendant

## 1. Résidus W02

- [ ] 1.1 Comparer options stockage objet et récupération indépendante, coût, chiffrement et rétention ; décision propriétaire.
- [x] 1.3 Coder la copie hors site opt-in, chiffrée avec son propre mot de passe, et l'éprouver contre un S3 local (24/12).
- [ ] 1.2 Après accord, recevoir sauvegarde et restauration isolée avec empreinte/temps et scénario perte locale ; aucune exportation de clé ou donnée dans Git.

Les statuts et preuves historiques résident dans la roadmap liée. Ne cocher qu'après preuve de la tâche ; conserver les limites et NOT_RUN. Aucun changement de priorité.

## Décision fournisseur : contestée, défaut retenu (24/12/2026)

Le choix ne bloque plus le code : toute offre **S3 en HTTPS** convient, le dépôt
est chiffré par Restic avant l'envoi et changer de fournisseur revient à changer
une variable.

- **Coût mesuré** : dépôt de 30 Go, soit moins de 0,30 $ par mois aux tarifs
  relevés le 24/12 (Backblaze B2 6,95 $ le To par mois, OVHcloud Standard environ
  8,3 $ ; sources tierces, à revérifier à la souscription).
- **Défaut** : OVHcloud Object Storage en France, trafic sortant inclus. Azure Blob n'est
  pas retenu : son API n'est pas S3 et demanderait un second chemin de code.
- **Rétention** : le poste ne supprime rien à distance ; un poste compromis qui
  utilise cette unité n'efface pas la copie. Pour l'empêcher vraiment, activer
  le versionnement du bucket ou une clé sans droit de suppression.
- **Point faible à fermer** : Vaultwarden tourne sur TrueNAS. Le mot de passe
  hors site et la clé S3 doivent donc exister aussi hors de TrueNAS et du poste
  (papier ou coffre tiers), sinon la perte des deux rend la copie inutilisable.

Restent au propriétaire : ouvrir le compte, payer et garder cette copie des secrets.

## Preuve du 24/12/2026 (S3 local jetable `moto`, HTTP en boucle locale)

Les commandes extraites de `restic-offsite.service.j2` passent deux fois de suite
(initialisation, copie, restauration vérifiée, horodatage ; second passage sans
doublon). Source et cache supprimés, la restauration depuis la seule copie
distante est identique ; le mot de passe local n'ouvre pas la copie distante.
`systemd-analyze verify` sans remarque. Aucune donnée réelle envoyée.

## Recettes de reprise

### R1 — activer la copie hors site (propriétaire, sudo)

Préconditions : PR fusionnée, bucket privé créé, sa clé S3 sous la main, dernière
sauvegarde locale réussie (`mise run audit-drift`, `backup_restic` PASS).

Créer les deux secrets, sans les afficher ni les écrire dans l'historique :

```bash
head -c 32 /dev/urandom | base64 | sudo systemd-creds encrypt --name=restic-offsite.password - /etc/credstore.encrypted/restic-offsite.password
read -rp "Access key : " AK; read -rsp "Secret key : " SK; echo
printf '[default]\naws_access_key_id = %s\naws_secret_access_key = %s\n' "$AK" "$SK" | sudo systemd-creds encrypt --name=restic-offsite.s3 - /etc/credstore.encrypted/restic-offsite.s3
unset AK SK
```

Ne jamais relancer la première commande si une copie distante existe déjà : le
nouveau mot de passe ne l'ouvrirait pas. Garder ce mot de passe hors du poste et
de TrueNAS ; le relire dans un terminal privé avec
`sudo systemd-creds decrypt /etc/credstore.encrypted/restic-offsite.password -`.

Installer puis lancer, avec l'adresse réelle du bucket :

```bash
.venv/bin/ansible-playbook -i localhost, -c local playbooks/restic-backup.yml -e restic_offsite_repository=s3:https://<endpoint>/<bucket> -e restic_apply=true -e restic_apply_approved=true -K
sudo systemctl start restic-offsite.service
systemctl show restic-offsite.service -p Result
systemctl list-timers restic-offsite.timer
```

Critères : `Result=success`, `/var/lib/restic/offsite-last-success.prom` daté du
passage, objets chiffrés visibles dans le bucket. Retour arrière :
`sudo systemctl disable --now restic-offsite.timer` ; la sauvegarde locale n'est
pas touchée. Reçu : NOT_RUN.

### R2 — exercice de perte totale

Précondition : R1 reçue, et une **autre** machine avec Restic 0.18+, sans accès au
poste ni à TrueNAS. Utiliser seulement les secrets gardés à part.

```bash
export AWS_SHARED_CREDENTIALS_FILE=<fichier s3 privé> RESTIC_REPOSITORY=s3:https://<endpoint>/<bucket>
restic snapshots
time restic restore latest --target ./pra --include /etc/restic --verify
```

Critères : fichiers restaurés, durée et date du snapshot notées. Supprimer
ensuite `./pra` et le fichier de clé. Reçu : NOT_RUN.

### R3 — alerte de fraîcheur (nabla-compose)

La règle `ResticBackupStale` ne lit que `last-success.prom`. Après R1, ajouter une
règle sur `offsite-last-success.prom` (seuil 50 h). Avant R1 elle n'aurait aucune
série. D'ici là, un échec produit seulement la notification de bureau. Reçu : NOT_RUN.
