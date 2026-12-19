## ADDED Requirements

### Requirement: Démarrage sûr

Le pilote SHALL prouver chaîne de confiance, GPU et récupération avant changement irréversible.

#### Scenario: Secours absent
- **WHEN** la console ou la récupération LUKS n'est pas vérifiée
- **THEN** l'enrôlement reste bloqué.
