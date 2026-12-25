# Proposition — Capacité et isolement des workers Talos

## Why

Préflight W16 codé ; IOMMU/passthrough, capacité GPU et reprise non reçues.

## What Changes

Migrer les résidus W16/H11/SF-05 de la roadmap en exigences et tâches traçables. Conserver les preuves datées et l'ordre du propriétaire, sans refaire les acquis.

## Capabilities

### New Capabilities

- `receive-factory-capacity-w16` : Capacité et isolement des workers Talos.

### Modified Capabilities

Aucune modification de service par cette proposition.

## Impact

Ubuntu/libvirt côté Workstation, Helm/VM côté Compose, OpenClaw admission ; W15 distinct, aucun scheduler autonome.

## PT-01/R2 — architecture des passes (25/12/2026)

Recevoir la déclinaison propre au dépôt du [contrat canonique OpenClaw](https://github.com/AlbanAndrieu/nabla-openclaw/blob/master/openspec/changes/complete-factory-pass-triage/design.md) : triage unique, FORMAT CPU, DOC GPT-4.1, CODE Astra sous OpenHands, preuve exacte et absence de double writer. Ne pas recopier la politique ni réouvrir les acquis. Aucun déploiement implicite.
