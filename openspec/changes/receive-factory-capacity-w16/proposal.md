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
