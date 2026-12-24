# Tâches — Réception de la VM et des capteurs DECEPTION

## 1. Résidus à réceptionner

- [ ] 1.1 [HP-02/W15] Recetter la nouvelle révision du cycle de vie (11/12) : verrou, halt, kill switch, interruption, retour snapshot et absence d'autostart ; rejouer les refus IPv4/IPv6/DNS/UDP/host/LAN/WAN avec compteur hyperviseur indépendant, contexte synthétique.
- [x] 1.2 [HP-03/06] Rejouer les signatures Suricata synthétiques et la projection EVE (déjà codées/testées offline) sur capture locale bornée, témoin propre inclus ; établir attribution, provenance SHA/version et pertes capteur.
- [ ] 1.3 [HP-10] Compléter et recetter proxy HTTP(S) local sans upstream, CA de test limitée au lab et DLP de marqueur synthétique ; pas de désactivation TLS ni Squid production. Prouver refus réseau indépendants et absence de flux résiduels.
- [ ] 1.4 [HP-06] Finaliser staging figé, provenance, taille/schéma/quotas, contrôle indépendant et export différé de seuls agrégats vers Compose ; aucune route guest vers SI. Tester refus de données brutes et rejeu idempotent.
- [ ] 1.5 [HP-11] Recetter auditd et analyse statique synthétique à la demande ; Falco/ModelScan/YARA supplémentaires uniquement si lacune justifiée. Mesurer CPU/RAM/disque, latence, pertes ; transmettre le reçu à Compose H04.
- [ ] 1.6 [W15] Recevoir rollback complet et restauration, documenter état d'arrêt et preuves privées ; aucun changement OS privilégié sans validation opérateur.

Les gates et reçus historiques restent dans la roadmap ; ne cocher qu'avec preuve au périmètre de la tâche. Aucune activation implicite.

## Preuves HP-03/06 du 24/12/2026 (poste, sans sudo)

`mise run replay-deception-rules` : PASS avec Suricata 8.0.9, à la même empreinte que
l'App nabla-compose, dans un conteneur sans réseau ni capacité. Les captures sont
fabriquées par le script ; chaque fichier EVE passe par la projection du dépôt.

| Capture | URI | Corps | Trou signalé |
| --- | --- | --- | --- |
| HTTP ordinaire (témoin) | 0 | 0 | non |
| Deux marqueurs | 1 | 1 | non |
| URI encodée (`%6e`) | 1 | 0 | non |
| Marqueur coupé entre deux segments | 1 | 1 | non |
| Presque le marqueur | 0 | 0 | non |
| Même contenu, autre source | 0 | 0 | non |
| Segment perdu au milieu ou à la fin | 0 | 0 | **oui** |

- **Attribution** : seule l'adresse du sujet déclenche les règles.
- **Pertes** : `tcp.reassembly_gap` ne voit pas une perte en fin d'échange ; il faut
  aussi lire `tcp.ack_unseen_data`. Depuis la passe suivante (tâche 1.4, partielle),
  l'agrégat v2 porte leur somme dans `captureGaps`. `0` : aucun trou vu ; `> 0` :
  capture trouée ; `null` : aucune statistique. « 0 alerte » n'a de sens qu'avec `0`.
  Des statistiques illisibles font refuser tout l'agrégat.
- **Encore ouvert en 1.4** : identité du run, staging figé, contrôle indépendant,
  export. Les pertes du noyau en capture live ne sont pas comptées (outil hors ligne).
- **Limites** : ni HTTPS, ni corps compressé, ni capture produite par la VM du labo.

## Décision contestée, défaut retenu

« Suricata installé par l'opérateur » n'était pas nécessaire : l'image déjà épinglée
par nabla-compose suffit, à la demande. Rien n'est installé sur l'hôte et les règles
restent hors du jeu de production.

## Recettes de reprise

### R1 — rejouer les règles

Après toute modification de `files/deception/` ou de la version de Suricata :

```bash
AGENT_EXECUTION_MODE=workstation mise run replay-deception-rules
```

Critère : `overall: PASS`. `NOT_RUN` : Docker ou l'image manquent. Aucun retour arrière,
rien n'est conservé. Reçu : PASS le 24/12.

### R2 — cycle de vie et isolement de la VM (tâche 1.1)

Précondition : accord du propriétaire pour les commandes sudo du
[runbook du labo](../../../docs/lab-vm-isolated.md#durcissement-de-la-fin-de-run--11122026) ;
aucune session graphique critique. Suivre ce runbook sans le recopier ici, puis
relever le compteur de l'hyperviseur. Critères : tous les refus HP-02, retour au
snapshot, aucun démarrage automatique. Reçu : NOT_RUN sur la révision du 11/12.
