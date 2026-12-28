# Tâches — Qualification GPU CyberBench (CB-03)

## 1. P0 — préparation hors ligne

- [ ] 1.1 [CODE] Préparer préflight et modèle de reçu expurgé à partir des audits GPU existants, avec tests mock de capacité, licence/empreinte, limites/OOM et absence de mutation.
- [ ] 1.2 [CODE] Préparer la matrice des trois candidats 8B et baselines, quantifications révisées, limites contexte et concurrence 1 ; réutiliser le runner CB-01 et routes CB-02.

## 2. Recette Workstation (NOT_RUN)

- [ ] 2.1 [RUNTIME] Autorisation opérateur et preuve de capacité libre, provenance des poids et rollback ; smoke local séquentiel sans trafic extérieur.
- [ ] 2.2 [RUNTIME] Qualification du lot synthétique complet selon CB-01, reçus mesure et absent/null, comparer au modèle existant ; accepter par modèle et quantification, pas par seul nombre de paramètres.
- [ ] 2.3 [RUNTIME] P1 : mesurer faisabilité des 20B/27B uniquement si mémoire/capacité démontrées ; sinon conserver NOT_RUN et ne pas changer TrueNAS.
- [ ] 2.4 Valider OpenSpec strict, gates natives et reçus au SHA exact ; aucune activation/archivage implicites.
