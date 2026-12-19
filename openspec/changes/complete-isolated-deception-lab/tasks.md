# Tâches — Réception de la VM et des capteurs DECEPTION

## 1. Résidus à réceptionner

- [ ] 1.1 [HP-02/W15] Recetter la nouvelle révision du cycle de vie (11/12) : verrou, halt, kill switch, interruption, retour snapshot et absence d'autostart ; rejouer les refus IPv4/IPv6/DNS/UDP/host/LAN/WAN avec compteur hyperviseur indépendant, contexte synthétique.
- [ ] 1.2 [HP-03/06] Rejouer les signatures Suricata synthétiques et la projection EVE (déjà codées/testées offline) sur capture locale bornée, témoin propre inclus ; établir attribution, provenance SHA/version et pertes capteur.
- [ ] 1.3 [HP-10] Compléter et recetter proxy HTTP(S) local sans upstream, CA de test limitée au lab et DLP de marqueur synthétique ; pas de désactivation TLS ni Squid production. Prouver refus réseau indépendants et absence de flux résiduels.
- [ ] 1.4 [HP-06] Finaliser staging figé, provenance, taille/schéma/quotas, contrôle indépendant et export différé de seuls agrégats vers Compose ; aucune route guest vers SI. Tester refus de données brutes et rejeu idempotent.
- [ ] 1.5 [HP-11] Recetter auditd et analyse statique synthétique à la demande ; Falco/ModelScan/YARA supplémentaires uniquement si lacune justifiée. Mesurer CPU/RAM/disque, latence, pertes ; transmettre le reçu à Compose H04.
- [ ] 1.6 [W15] Recevoir rollback complet et restauration, documenter état d'arrêt et preuves privées ; aucun changement OS privilégié sans validation opérateur.

Les gates et reçus historiques restent dans la roadmap ; ne cocher qu'avec preuve au périmètre de la tâche. Aucune activation implicite.
