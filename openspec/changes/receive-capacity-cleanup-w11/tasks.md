# Tâches — Capacité et nettoyage non destructif

## 1. Résidus W11

- [ ] 1.1 Mesurer espace, cache, CPU/IO, prompt et exécution timer ; décider gvm/nvm avec propriétaire ; vérifier absence d'effacement de volumes ou HOME actif.
- [x] 1.2 Corriger l'échec du passage hebdomadaire sur un cache Go en lecture seule et le signaler dans `audit-drift` (code et tests, 24/12).
- [ ] 1.3 Recevoir le correctif 1.2 sur le poste (recette R1).
- [ ] 1.4 Mettre `~/.gvm` puis `~/.nvm` en quarantaine réversible (recette R2).

Les statuts et preuves historiques résident dans la roadmap liée. Ne cocher qu'après preuve de la tâche ; conserver les limites et NOT_RUN. Aucun changement de priorité.

## Mesures du 24/12/2026 (poste, lecture seule)

| Mesure | Résultat |
| --- | --- |
| `/home`, `/workspace`, `/docker`, `/` | 78 %, 74 %, 60 %, 44 % |
| Timer | actif ; passage du 13/12 réussi, celui du 20/12 en échec (9 926 fichiers d'un cache Go en lecture seule) |
| Élagage en attente | environ 20 Go dans les clones inactifs, 255 Mo dans `tmp/` |
| `~/.gvm` | 7,5 Go, aucun processus, unité, cron ou fichier shell ne l'utilise |
| `~/.nvm` | 7,3 Go, 17 versions ; aucun processus ; cité par `~/.zshrc`, une ligne de crontab, l'unité `openclaw-gateway` (inactive) et le `PATH` d'`ollama.service`, dont le binaire est ailleurs |

CPU/IO et temps d'affichage du prompt avant/après : NOT_RUN.

## Décision gvm/nvm : contestée, défaut retenu

La question « supprimer ou garder » n'a pas à bloquer : mise fournit déjà Node et
Go. Défaut : aucune suppression automatique, quarantaine par renommage sur le
même volume, instantanée et réversible, `gvm` d'abord. Le renommage ne libère
pas d'espace ; seule la suppression finale, geste du propriétaire, le fait.

## Recettes de reprise

### R1 — nettoyage hebdomadaire corrigé

Précondition : PR fusionnée et `~/w/ansible-workstation` sur un commit qui la
contient, car l'unité exécute le script de ce checkout.

```bash
cd ~/w/ansible-workstation && grep -c unlock_dirs scripts/workstation-cleanup.sh
mise run cleanup-check
systemctl --user start workstation-cleanup.service
systemctl --user show workstation-cleanup.service -p Result
mise run audit-drift
```

Critères : au moins 1, puis `Result=success`, puis `cleanup_timer` PASS ; aucun clone
supprimé. Retour arrière : les dossiers élagués se régénèrent (`uv sync`,
`npm ci`) ; `mise run cleanup-timer-remove` arrête le timer.
Reçu : NOT_RUN.

### R2 — quarantaine de gvm puis nvm

Préconditions : sauvegarde Restic de moins de 24 h et aucun processus sous ces
chemins. Pour nvm, retirer d'abord ses trois lignes de `~/.zshrc` (dépôt
dotfiles), son chemin du `PATH` de la crontab et réinstaller avec mise les
outils globaux encore utiles de Node 24.14.1 (`agent-browser`, `cline`,
`opencommit`, `vercel`).

```bash
ls -l /proc/[0-9]*/exe 2>/dev/null | grep -E '/\.(gvm|nvm)/' || echo "aucun processus"
mv -T ~/.gvm ~/.gvm.quarantaine-$(date +%Y%m%d)
```

Attendre 7 jours, puis refaire la même chose pour `~/.nvm`. Critères : shells,
cron, `mise run audit-drift` et portes des dépôts inchangés. Retour arrière :
renommer dans l'autre sens. La suppression reste au propriétaire.
Reçu : NOT_RUN.
