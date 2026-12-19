## ADDED Requirements

### Requirement: Scans bornés

Le scanner SHALL limiter son analyse aux sources autorisées et conserver la provenance.

#### Scenario: Périmètre ou schéma invalide
- **WHEN** un chemin hors scope ou rapport non conforme est fourni
- **THEN** le lot est refusé et aucun fix automatique n'est appliqué.
