# Worker Strix isolé

## Why

Étendre CTEM par un DAST agentique sans dupliquer les capacités existantes.

## What Changes

Inventorier GPU/VRAM réellement disponibles; qualifier le worker W15, limiter CPU/RAM/GPU et durée; isolation réseau et système, aucun socket Docker principal, aucun montage privé; arrêt et nettoyage vérifiés.

Ordre global inchangé : H17 → H05 → H13 → H10 → H16 → H04 → H19 → H18. Préparation hors ligne possible; aucune activation sans autorisation et preuve d'isolation. ZAP/Nuclei restent les références. Cibles synthétiques explicitement autorisées uniquement. Aucun secret réel, accès aux données privées ou exposition WAN. Statuts CODED/TESTED/DEPLOYED/ACCEPTED distincts.

## Capabilities

### New Capabilities

- `add-isolated-dast-worker` : Worker Strix isolé.

### Modified Capabilities

Aucune dans ce lot documentaire.

## Impact

DAST-02. Dépendances coordonnées :
- [fastapi-sample / add-agentic-dast-orchestration](https://github.com/AlbanAndrieu/fastapi-sample/tree/docs/agentic-dast-openspec/openspec/changes/add-agentic-dast-orchestration)
- [nabla-compose / add-agentic-dast-infrastructure](https://github.com/AlbanAndrieu/nabla-compose/tree/docs/agentic-dast-openspec/openspec/changes/add-agentic-dast-infrastructure)
- [ansible-workstation / add-isolated-dast-worker](https://github.com/AlbanAndrieu/ansible-workstation/tree/docs/agentic-dast-openspec/openspec/changes/add-isolated-dast-worker)
- [nabla-site-alban / add-agentic-dast-dashboard](https://github.com/AlbanAndrieu/nabla-site-alban/tree/docs/agentic-dast-openspec/openspec/changes/add-agentic-dast-dashboard)
