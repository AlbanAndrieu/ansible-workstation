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

### R2 — remplacer les deux RSA 2048

Précondition : savoir à quoi sert chaque clé, et disposer d'un autre accès
fonctionnel. Repérer les empreintes dans un terminal privé :

```bash
python3 scripts/audit-ssh-crypto.py --include-fingerprints | jq '.keys[] | select(.classical=="BELOW_TARGET")'
```

Déployer la remplaçante, prouver la connexion, puis seulement retirer l'ancienne.
Retour arrière : remettre la ligne publique retirée. Geste du propriétaire
(rotation de clé). Reçu : NOT_RUN.

### R3 — frontière LAN (tâche 1.1)

Précondition : second hôte du LAN, autre que TrueNAS, et accès à l'interface du
R7000. Depuis ce second hôte, `<IP>` étant l'adresse du poste :

```bash
nc -zvw3 <IP> 22; nc -zvw3 <IP> 9100
```

Critères : les deux ports refusés ou filtrés (9100 n'est ouvert qu'à TrueNAS) ; sur
le R7000, UPnP coupé et aucune redirection vers le poste. Reçu : NOT_RUN.
