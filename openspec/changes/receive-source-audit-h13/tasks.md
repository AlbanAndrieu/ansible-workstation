# Tâches — Audit SARIF source-only sur workstation

## 1. Résidus H13/SAST-01

- [x] 1.1 Recevoir outils et schéma officiels épinglés, corpus synthétique vulnérable/corrigé/régression/interruption, baseline SARIF et refus de l'absence comme résolution.
- [ ] 1.2 Recevoir export privé au collecteur central, fixes déterministes ou agent isolé, tests Ansible et rescan ; PR Draft avant revue.

Les statuts et preuves historiques résident dans la roadmap liée. Ne cocher qu'après preuve de la tâche ; conserver les limites et NOT_RUN. Aucun changement de priorité.

## Preuves du 24/12/2026 (poste, sans sudo)

Entrées conformes aux empreintes de nabla-compose (`opengrep-pins.json`) : OpenGrep
2.1.0, règles `f1d2b56`, schéma OASIS `1742a253`.

Corpus synthétique (`source-audit corpus`), 11 contrôles sur 11 :

| Scénario | Résultat |
| --- | --- |
| Bac à sable | ni `~/.ssh`, `~/.gnupg`, `~/.config`, ni réseau |
| Code vulnérable, puis simplement déplacé | signalé, puis `unchanged` |
| Corrigé | `absent`, clôture jamais autorisée |
| Régression | `new` |
| Scan interrompu | rapport partiel sans reçu, refusé comme référence |
| Règles d'une autre empreinte | refusées |

Dépôt réel, révision `24292cf` : 10 signalements, rapport SARIF valide, 3 secondes.
Revue faite, **aucun à corriger** :

- 9 `dangerous-subprocess-use-audit` : arguments passés en liste, sans shell.
- 1 `use-defused-xml` : lit le résultat OpenSCAP produit sur le poste ; `ElementTree`
  ne charge pas d'entité externe.
- 6 fichiers partiellement lus : gabarits `[...]` du skill `ansible-generator`,
  qui ne sont pas du YAML valide.

Limite : OpenGrep couvre surtout le Python et peu le YAML Ansible ; `ansible-lint`
et les tests de contrat restent nécessaires.

## Décision contestée, défaut retenu

« Installer un scanner » n'était pas nécessaire : les outils épinglés du cron
nabla-compose servent aussi ici. Défaut : exécution à la demande, sans cron local.
Aucune règle n'est désactivée pour les 10 faux positifs, afin de garder les suivants visibles.

## Recettes de reprise

### R1 — rejouer l'audit

Préconditions : checkout nabla-compose à jour, binaire et schéma aux empreintes
épinglées. Le dépôt doit être commité, seule la révision `HEAD` est analysée.

```bash
IN="--compose $HOME/w/nabla-compose --scanner $HOME/w/nabla-ops/tools/opengrep-2.1.0/opengrep_linux_x86 --schema $HOME/w/nabla-ops/oasis-schema-1742a253/sarif-schema-2.1.0.json"
mise run source-audit corpus $IN
mise run source-audit scan $IN --output ~/w/nabla-ops/logs/sarif-ansible-$(date +%Y%m%d)
```

Critères : `PASS`, puis `OBSERVED` avec `oasis_valid: true`. Le rapport cite du code :
le garder privé. Reçu : PASS le 24/12.

### R2 — envoi au collecteur central (tâche 1.2, nabla-compose)

Préconditions : SSH TrueNAS disponible, DefectDojo joignable, accord sur l'ajout
de ce cinquième dépôt au cron quotidien OpenGrep.

1. Dans nabla-compose, ajouter `ansible-workstation` à
   `config/security/opengrep-engagements.json` et le producteur
   `ansible-workstation-opengrep` à `config/security/defectdojo-allowed-imports.json`,
   sur le modèle des quatre dépôts présents.
2. Créer le produit et l'engagement avec le script versionné de nabla-compose.
3. Laisser passer le cron de 01:30, puis vérifier un import unique et 10
   signalements, sans extrait de code publié.

Retour arrière : retirer les deux entrées ; l'historique DefectDojo reste. Reçu : NOT_RUN.
