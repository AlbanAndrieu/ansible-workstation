# W17 — couverture des sauvegardes workstation et TrueNAS

## Périmètre et responsabilité

Le [PRA W02](../openspec/changes/receive-independent-backup-w02/tasks.md) conserve
le code et les réceptions Restic/S3 ; le NAS relève de
[nabla-compose](https://github.com/AlbanAndrieu/nabla-compose/blob/d3087e3d9f75a98210c5013858c16d9b85a359e9/docs/truenas-zfs-snapshot-policy.md).
Ce document définit un échange de preuves, pas un deuxième moteur de backup,
un appel TrueNAS, ni une nouvelle politique de rétention.

| ID stable | Périmètre à prouver | Protection primaire | Propriétaire de la preuve |
| --- | --- | --- | --- |
| `restic_system` | Configuration locale, secrets et fichiers couverts par [include.txt.j2](../files/restic/include.txt.j2) ; exclusions W02 conservées | Dépôt Restic chiffré sur NAS + ZFS | Workstation (Restic), Compose (ZFS/ACL) |
| `nfs_documents` | Documents directement stockés sur NAS | ZFS + copie indépendante | Compose |
| `nfs_pictures` | Images directement stockées sur NAS | ZFS + copie indépendante | Compose |
| `nfs_music` | Musique directement stockée sur NAS | ZFS + copie indépendante | Compose |
| `nfs_videos` | Vidéos directement stockées sur NAS | ZFS + copie indépendante | Compose |

Les noms logiques ne prouvent aucun montage ni dataset réel. Une classe peut
couvrir plusieurs datasets : tout signal positif doit couvrir le périmètre
entier, sinon `scope=partial` ou `unknown`. Les données reconstructibles et
dotfiles Git ne sont pas ajoutés au périmètre W02 sans décision. Ne pas recopier
les documents sur le poste pour les faire entrer artificiellement dans Restic.

## Contrat expurgé W17.2.1

`scripts/audit_backup_coverage.py` produit le champ
`personal_computer_hardening.backup_coverage` de `audit-drift`. La source
optionnelle est une pièce JSON locale déjà expurgée et consolidée, lue sur
stdin uniquement avec `--backup-evidence-stdin`. Aucun accès API/SSH/NFS,
lecture de clés, découverte de fichiers ou commande de backup n'est ajouté.
Sans pièce, les cinq classes restent NOT_RUN ; la sonde de service W09
continue comme avant.

Format `workstation-backup-evidence/v1` : objet strict, taille maximale 64 Kio,
clés uniques, dates UTC à la seconde, deux révisions Git complètes (provenance
des collecteurs, pas une signature), liste de zéro à cinq classes uniques.
Exemple **synthétique et volontairement incomplet** (SHA fictifs) :

```json
{
  "schema": "workstation-backup-evidence/v1",
  "observed_at": "2026-12-28T12:00:00Z",
  "revisions": {
    "workstation": "1111111111111111111111111111111111111111",
    "nabla-compose": "2222222222222222222222222222222222222222"
  },
  "classes": [
    {
      "class_id": "restic_system",
      "scope": "complete",
      "restic_client": "encrypted",
      "restic_snapshot": "present",
      "restic_snapshot_at": "2026-12-28T08:00:00Z",
      "zfs_state": "unknown"
    }
  ]
}
```

Tous les champs de classe sont facultatifs hormis `class_id`. Une valeur
absente ou `unknown` ne vaut jamais PASS. Les seules valeurs autorisées sont :

| Champ | Valeurs hors `unknown` | Preuve attendue |
| --- | --- | --- |
| `scope` | `complete`, `partial`, `absent` | Correspondance de toute la classe aux sources, dépôts et copies réels ; aucun simple nom de mount |
| `restic_client` | `encrypted`, `unencrypted` | Dépôt Restic lisible avec mécanisme de chiffrement client vérifié, sans accéder aux secrets dans le rapport |
| `restic_snapshot` | `present`, `absent` | Snapshot Restic couvrant toute la classe ; pas le statut du service systemd |
| `zfs_state` | `encrypted_unlocked`, `encrypted_locked`, `unencrypted` | Propriétés encryption/encryptionroot/keystatus par dataset ; dès qu'un dataset n'est pas chiffré, `unencrypted` ; verrouillé seulement si tous sont chiffrés et au moins un est verrouillé |
| `transport` | `encrypted_verified`, `cleartext` | Transport client/NAS réellement protégé et vérifié, pas la seule présence de HTTPS sur l'UI TrueNAS |
| `acl` | `least_privilege_verified`, `overbroad` | Exports et droits effectifs (lecture, écriture, accès non autorisé), identité du poste distincte de l'administration NAS |
| `snapshot` | `present`, `absent` | Snapshot ZFS couvrant la classe entière, adapté à la cohérence applicative |
| `replication` | `independent`, `same_domain`, `none` | État de la réplication ZFS, informatif : une copie S3 indépendante peut convenir sans réplication ZFS |
| `copy_domain` | `independent`, `same_domain`, `absent` | Copie récupérable après perte simultanée workstation et NAS ; autre pool sur le même NAS ne suffit pas |
| `copy_encryption` | `encrypted_verified`, `unencrypted` | Données sauvegardées chiffrées hors source |
| `copy_delete_protection` | `denied_verified`, `deletion_possible` | Test négatif de suppression depuis l'identité du poste ; un timer sans prune ne suffit pas |
| `recovery_keys` | `independent_verified`, `dependent_on_source` | Clés/identité récupérables sans workstation, TrueNAS, coffre hébergé dessus ni TPM seul |
| `restore` | `independent_verified`, `source_only`, `failed`, `not_tested` | Restauration isolée depuis la copie indépendante et intégrité vérifiée pour toute la classe ; aucun fichier ou hash privé dans le rapport |

`restic_cadence`, `snapshot_cadence`, `copy_cadence` acceptent
`within_target_verified` ou `outside_target` : vérifier cadence effective
sur plusieurs points, pas seulement la configuration d'un timer. Les champs
`restic_snapshot_at`, `snapshot_at`, `copy_at` et `restore_at` acceptent
une date UTC ou null ; une opération positive sans date ne prouve pas sa
fraîcheur. Prendre la date la plus ancienne pertinente pour une classe
multi-datasets. Les preuves et copies/snapshots ont une fenêtre de **48 h** ;
la restauration une fenêtre **90 jours**. Ce sont des seuils d'évaluation
proposés W17 (48 h cohérent avec W09), pas des SLA acceptés ni une modification
des fréquences ou rétentions TrueNAS existantes. Pour les classes NFS,
les trois champs Restic sont N_A, sans supposer de duplication sur le poste.

Les dates futures, extra-clés, identifiants non reconnus, doublons et types
invalides invalident la pièce ; une pièce périmée ne rejoue aucun PASS ni
échec historique. Pas de valeur ZFS brute, nom de fichier/dataset, montage,
adresse NFS, identifiant de compte, `keylocation`, clé, contenu ou hash de
document dans l'échange. Le code rejette le champ non prévu sans en afficher
la valeur. La sortie ne reprend que les états bornés, l'âge, les IDs publics
du contrat et la provenance Git/date.

`workstation-backup-coverage/v1` contient les cinq classes, leurs contrôles,
statut agrégé (FAIL > WARN > NOT_RUN > PASS), état de la pièce et
`runtime_acceptance=NOT_RUN`. Un PASS signifie exclusivement que **la pièce
fournie** satisfait les critères ; les SHA ne prouvent pas son authenticité.
PC-03 peut signaler une lacune, mais ne devient pas PASS sur ce seul rapport.
W09 garde ses comptes et son code de sortie historiques. La réception W17.2.3
et W02 restent distinctes.

## Plan non destructif W17.2.2

La projection émet sous `remediation` des IDs de recommandations par classe,
avec propriétaire, contrôles manquants et portes communes. Un signal inconnu
déclenche une collecte de preuve, pas un changement ; un écart observé dans
une pièce actuelle permet de **préparer** un plan, pas de l'exécuter. Le plan
ne contient aucun ordre ZFS, identifiant NAS, paramètre de clé ou action
exécutable. `execution=NOT_RUN`, `authorization_required=true`,
`retain_source=true`.

| Écart confirmé | Préparation (sans changement de données) |
| --- | --- |
| Couverture incomplète | Réconcilier classe → datasets/exports → tâches/snapshots → copie et recette. Réutiliser politique ZFS/alertes Compose ; W02 reste canonique pour Restic. |
| Dataset non chiffré | Préparer une **cible séparée** chiffrée (nouvelle racine de chiffrement dédiée, AES-256-GCM proposé), jamais un changement destructif du dataset/pool source ; contrôler capacité, quota, héritage, clés, exports, permissions et clients avant transfert. |
| Dataset chiffré verrouillé | Vérifier disponibilité attendue, indépendance de la clé, procédure de déverrouillage et redémarrage ; pas de déverrouillage automatique. |
| Transport non protégé / ACL trop larges | Qualifier un transport chiffré compatible avec les automontages NFS/clients (sans supposer NFS chiffré), identité de backup bornée et vérification des permissions effectives ; aucun changement d'export avant recette. |
| Snapshot ou copie périmée, absente ou même domaine | Revoir la cadence par classe, rétention, capacité et alertes Prometheus/Zabbix existantes ; snapshot local ≠ copie indépendante. Pour Restic réutiliser W02/S3, pour NFS direct coordonner une cible indépendante côté NAS. |
| Copie non chiffrée, supprimable, clés dépendantes | Préparer chiffrement de la copie et contrôle anti-effacement avec identité séparée/versionnement ou mécanisme d'immutabilité approprié ; tester le refus de suppression sur cible jetable ; récupération des clés hors des deux systèmes. |
| Restauration échouée ou limitée à la source | Préparer test hors source par classe, vérifier intégrité, temps mesuré et seuil de RTO approuvé avant réception. |

### Portes avant migration (toutes NOT_RUN ici)

1. Inventaire de l'existant et preuve des classes complètes ; capacité libre,
   quotas et estimation de l'espace de coexistence source/cible, rétention et
   temps de copie, avec marge validée. Ne jamais dimensionner par supposition.
2. Cible chiffrée distincte isolée ; clés de récupération conservées
   indépendamment, reprise après redémarrage testée sur cible.
3. Vérifier transport NFS/clients, ACL, exports, droits et fonctionnalité
   sans modifier les montages actifs. Transfert non destructif sur cible ;
   cohérence des données et permissions mesurée, source inchangée.
4. Copie indépendante testée et copie protégée contre suppression depuis
   le poste, sans compromettre l'identité d'administration NAS.
5. Restaurer en zone isolée depuis la copie seule, comparer contenu, intégrité
   et métadonnées, mesurer RPO/RTO par classe, vérifier perte simultanée source
   et poste/TrueNAS. Alerte fraîcheur testée contre la télémétrie existante.
6. Sélection de la cible et bascule uniquement par décision explicite après
   revue ; rollback vers source intacte. Aucune suppression de la source
   avant réception revue et décision spécifique distincte.

Aucun nouvel apply, migration, snapshot, copie ou accès TrueNAS dans ce lot.
La pièce réelle reste à produire et recevoir par Compose/Workstation en W17.2.3.
