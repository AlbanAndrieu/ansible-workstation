# Tâches — Exposition réseau et crypto SSH/PQC

## 1. Résidus W04/CRYPTO-01/03

- [ ] 1.1 Recevoir NAT/UPnP R7000 et refus second hôte LAN, capteurs VXLAN et couverture des flux ; OpenSnitch journal-only après accord.
- [ ] 1.2 Compléter inventaire clés publiques SSH/hôte/CA et CBOM, ssh -Q/-G, sshd -T uniquement sur serveur canari autorisé, vrai KEX hybride et rollback ; ne pas démarrer sshd masqué.
- [x] 1.3 Mesurer la configuration cliente effective et l'échange réellement négocié, sans authentification ; éprouver les deux politiques serveur sur un canari local (24/12).

Les statuts et preuves historiques résident dans la roadmap liée. Ne cocher qu'après preuve de la tâche ; conserver les limites et NOT_RUN. Aucun changement de priorité.

## Preuves du 24/12/2026 (poste, sans sudo)

| Contrôle | Résultat |
| --- | --- |
| Inventaire des clés publiques | complet : 9 au niveau, 2 RSA 2048 sous la cible de 3072 (une clé utilisateur, une clé autorisée) ; 1 fichier `.pub` d'un autre outil, hors périmètre |
| Configuration effective vers TrueNAS et pfSense (`ssh -G`, sans connexion) | ML-KEM hybride proposé en premier ; HMAC-SHA1 encore proposé en dernier recours |
| Négociation avec GitHub | `mlkem768x25519-sha256`, ChaCha20-Poly1305 |
| Canari `sshd-pqc-strict.conf` | syntaxe valide, ML-KEM négocié, client classique seul refusé, SHA-1 refusé |
| Canari `sshd-crypto-policy.conf` | syntaxe valide, ML-KEM négocié, client classique accepté, SHA-1 refusé |

### Correction du 28/12 : clés confrontées à l'ADR 0006 et aux seuils ANSSI

Le relevé du 24/12 classait toute courbe `MODERN`. nabla-compose applique l'avis ANSSI
du 18/12/2026 : RSA d'au moins 3072 bits, courbes d'au moins 384 bits. L'audit suit
désormais ce seuil (`BELOW_ANSSI`).

| Clé | Constat | Suite |
| --- | --- | --- |
| Deux `ED25519-SK` (YubiKey) | 256 bits | garder : OpenSSH n'a pas de clé FIDO2 plus longue, l'ADR demande de préserver FIDO2 |
| `id_ed25519` | 256 bits, protégée | repli ; à remplacer quand un type conforme sera accepté partout |
| `id_rsa` | 2048 bits, **sans phrase secrète**, encore autorisée sur le poste | **retirée de l'usage le 28/12**, archivée ; fin du retrait en R2 |
| ECDSA autorisée | 256 bits | R2 : identifier, puis retirer si inutile |
| `id_ecc_pty` | 521 bits, certificat expiré le 01/02/2024 | **retirée de l'usage le 28/12**, archivée |

- **Clés à ne plus utiliser** (décision du propriétaire, 28/12) : `id_rsa` et `id_ecc_pty`.
  Copie identique, fichiers `.pub` compris, dans `/media/backup/workstation/keys/` (TrueNAS,
  lecture par le propriétaire seul). `id_rsa` y est en clair : elle n'a pas de phrase secrète.
  Ce dossier est aussi celui des clés du dépôt Restic : ne pas toucher au fichier au long nom
  hexadécimal, sans lui les sauvegardes sont illisibles. Restic 0.18.1 ignore les autres fichiers
  (essai sur un dépôt jetable : `check`, `prune`, restauration).
- Aucune signature post-quantique : OpenSSH n'en utilise pas ici, l'ADR la prévoit après
  interopérabilité. L'échange de clés, lui, est hybride (ML-KEM).
- **29/12, source vérifiée :** [avis ANSSI du 18/12/2026](https://cyber.gouv.fr/actualites/courbes-elliptiques-et-transition-post-quantique/).
  Il recommande l'augmentation transitoire des paramètres classiques et l'accélération
  de la transition post-quantique. Le seuil générique ne nomme pas Ed25519 ou FIDO2 :
  `BELOW_ANSSI` indique un écart de dimensionnement, **pas** une preuve de compromission,
  une non-conformité réglementaire, une dépréciation OpenSSH ni une autorisation de
  retirer FIDO2. `--strict` est une gate de rapport opt-in, pas une politique SSH.
  Préserver la YubiKey et l'accès de secours jusqu'à une alternative réellement reçue.
- Le calendrier NIST IR 8547 n'a pas été revérifié dans ce lot ; aucune échéance de
  retrait ne lui est attribuée ici.
- L'archivage de la clé RSA sans phrase secrète n'est pas une preuve de révocation ni
  de chiffrement. Lors de R2, vérifier tous les accès, conserver une sauvegarde
  chiffrée indépendante et séparer les archives SSH du dépôt Restic sans toucher
  aux clés Restic. Migration et vérification réelles NOT_RUN.

Canari : `sshd` au premier plan, utilisateur courant, `127.0.0.1:15022`, clé
d'hôte jetable, aucune clé autorisée, arrêté après l'essai. Le service système
est resté arrêté (`ssh` désactivé, `ssh.socket` masqué). `RequiredRSASize` et les certificats n'ont pas été éprouvés.

## Décision contestée, défaut retenu

« Attendre un canari autorisé » ne bloquait que la preuve des politiques : un
`sshd` local et non privilégié la donne sans exposer le poste. Défaut pour un futur
serveur : `sshd-crypto-policy.conf`, qui préfère l'hybride sans couper les anciens
clients. `sshd-pqc-strict.conf` seulement si tous les clients négocient l'hybride.
Les deux fichiers restent non installés.

## Recettes de reprise

### R1 — négociation avec TrueNAS (pfSense : historique, retiré le 18/11)

Précondition : terminal du propriétaire sur le LAN, hôtes déjà présents dans
`known_hosts`. Chaque commande ouvre une connexion et s'arrête avant
l'authentification : pas de touche YubiKey, mais l'hôte journalise une tentative
sans succès. Une seule exécution par hôte, pour ne pas déclencher de blocage.
L’alias pfSense appartient au relevé historique `ssh -G` uniquement : ne pas le sonder
comme cible active, le routeur a été retiré du homelab le 18/11 (roadmap).

```bash
python3 scripts/check-ssh-pqc-capabilities.py --negotiate truenas
```

Critère : `"hybrid": true`. Si `false`, noter l'algorithme et mettre à jour le
serveur, dans nabla-compose. `NOT_VERIFIED` : hôte injoignable ou refus. Aucun retour
arrière, rien n'est modifié. Reçu : NOT_RUN.

### R2 — retirer `id_rsa` et l'ECDSA autorisée

C'est une seule clé RSA, comptée deux fois (fichier et `authorized_keys`). Sans phrase
secrète, une copie du fichier suffit à s'en servir : l'en protéger d'abord, sans rien
casser, avec `ssh-keygen -p -f ~/.ssh/id_rsa`. Puis chercher les serveurs qui l'acceptent.

Précondition : savoir à quoi sert chaque clé, et disposer d'un autre accès
fonctionnel. Repérer les empreintes dans un terminal privé :

```bash
python3 scripts/audit-ssh-crypto.py --include-fingerprints | jq '.keys[] | select(.classical=="BELOW_TARGET" or .algorithm=="ECDSA")'
```

Déployer la remplaçante, prouver la connexion, puis seulement retirer l'ancienne.
Retour arrière : remettre la ligne publique retirée. Geste du propriétaire
(rotation de clé). Reçu : clés archivées le 28/12. Reste NOT_RUN : retirer `id_rsa` de
`authorized_keys`, la référence à `id_ecc_pty` de `~/.ssh/config`, puis les fichiers de `~/.ssh`.

### R3 — frontière LAN (tâche 1.1)

Précondition : second hôte du LAN, autre que TrueNAS, et accès à l'interface du
R7000. Depuis ce second hôte, `<IP>` étant l'adresse du poste :

```bash
nc -zvw3 <IP> 22; nc -zvw3 <IP> 9100
```

Critères : les deux ports refusés ou filtrés (9100 n'est ouvert qu'à TrueNAS) ; sur
le R7000, UPnP coupé et aucune redirection vers le poste. Reçu : NOT_RUN.
