# Conception

## Context

Ordre global inchangé : H17 → H05 → H13 → H10 → H16 → H04 → H19 → H18. Préparation hors ligne possible; aucune activation sans autorisation et preuve d'isolation. ZAP/Nuclei restent les références. Cibles synthétiques explicitement autorisées uniquement. Aucun secret réel, accès aux données privées ou exposition WAN. Statuts CODED/TESTED/DEPLOYED/ACCEPTED distincts.

## Goals / Non-Goals

Inventorier GPU/VRAM réellement disponibles; qualifier le worker W15, limiter CPU/RAM/GPU et durée; isolation réseau et système, aucun socket Docker principal, aucun montage privé; arrêt et nettoyage vérifiés.

## Decisions

Contrat FastAPI commun; infrastructure Compose; worker workstation; projection privée Site. Réutiliser les contrôles AISEC et H13 existants. Échec fermé, limites de ressources et arrêt opérateur. Les preuves portent SHA, date UTC, environnement, scope, résultat et rollback.

## Risks / Trade-offs

Coût, faux positifs, capacité GPU et disponibilité des modèles à mesurer. Aucun résultat supposé.
