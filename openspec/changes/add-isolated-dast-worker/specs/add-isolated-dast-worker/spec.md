## ADDED Requirements

### Requirement: Worker Strix isolé

Le système SHALL respecter le contrat DAST-02 : Inventorier GPU/VRAM réellement disponibles; qualifier le worker W15, limiter CPU/RAM/GPU et durée; isolation réseau et système, aucun socket Docker principal, aucun montage privé; arrêt et nettoyage vérifiés.

#### Scenario: Préparation et réception contrôlées

- **WHEN** une exécution est demandée
- **THEN** les prérequis, le périmètre autorisé et les limites sont vérifiés avant activation
- **AND** les preuves sont conservées sans données sensibles

#### Scenario: Prérequis absent

- **WHEN** une autorisation ou une preuve d'isolation manque
- **THEN** l'exécution est refusée et le statut reste NOT_RUN ou DENIED sans résultat inventé.
