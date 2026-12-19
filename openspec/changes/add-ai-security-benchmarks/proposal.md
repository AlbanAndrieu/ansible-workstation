# Proposition — AI Security Lab V3

## Why

Comparer les modèles locaux et hébergés dans des conditions reproductibles, en utilisant les capacités GPU existantes et l'isolation W15.

## What Changes

Préparer le préflight et le protocole de benchmark de Promptfoo existant ; pas de nouvel orchestrateur ni installation automatique.

Contexte commun : AI Security Lab V3, sous H04 et les roadmaps existantes ; aucune activation connectée avant les preuves d'isolation, aucun affaiblissement d'un service public, données synthétiques uniquement, autorisation opérateur et rollback. Le runbook de référence est dans nabla-compose : docs/runbooks/ai-security-lab.md.

## Capabilities

### New Capabilities

- `ai-security-benchmarks` : Comparer les modèles locaux et hébergés dans des conditions reproductibles, en utilisant les capacités GPU existantes et l'isolation W15.

### Modified Capabilities

Aucune capacité OpenSpec existante : première introduction dans ce dépôt.

## Impact

W15/H04, scripts d'audit existants, configuration Promptfoo maintenue côté FastAPI ; pas de mutation Ansible, service ou GPU.
