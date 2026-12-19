# Proposition — Audit SARIF source-only sur workstation

## Why

Contrat Compose canonique et garde de confidentialité préparés ; recettes scanner et export non reçues.

## What Changes

Migrer les résidus H13/SAST-01 de la roadmap en exigences et tâches traçables. Conserver les preuves datées et l'ordre du propriétaire, sans refaire les acquis.

## Capabilities

### New Capabilities

- `receive-source-audit-h13` : Audit SARIF source-only sur workstation.

### Modified Capabilities

Aucune modification de service par cette proposition.

## Impact

Clones Git jetables de code autorisé, binaire/corpus épinglés ; pas de scan HOME, OS, secrets, carte, ni sudo. Pas de deuxième collecteur.
